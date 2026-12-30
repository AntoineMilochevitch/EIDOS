"""Adaptation vectorielle LeWM pour EIDOS. Une ligne représente une vie, jamais un identifiant."""
import torch
from torch import nn
import torch.nn.functional as F

from ppo import LIFE_WIDTH

HORIZON = 5
LATENT = 32
TARGETS = dict(energy=0, water=1, health=2, rest=3, safety=5, stress=6, pain=56,
               seeking=120, alarm=121, anger=122, care=123, separation=124, play=125,
               desire=126, valence=127, activation=128)
NAMES = tuple(TARGETS)
INDICES = list(TARGETS.values())
WIDTH = LIFE_WIDTH + 64


def windows(trace, awake=False):
    """Deux transitions JEPA et un horizon à 5 s. Aucune cible après un décès ou un reset."""
    live, done = trace["live"], trace["done"]
    valid = live.unfold(0, HORIZON + 1, 1).all(-1)
    valid = valid & ~done[:-1].unfold(0, HORIZON, 1).any(-1)
    if awake:
        valid &= (trace['obs'][:, :, 13] < .5).unfold(0, HORIZON + 1, 1).all(-1)
    t, i = valid.nonzero(as_tuple=True)
    x = torch.cat((trace["obs"], trace["hidden"]), -1)
    obs = torch.stack([x[t+j, i] for j in range(3)], dim=1)
    actions = torch.stack([trace["action"][t+j, i] for j in range(2)], dim=1)
    delta = x[t+HORIZON, i][:, INDICES] - obs[:, 0, INDICES]
    return obs, actions, delta


def sigreg(z, projections=64):
    """Epps–Pulley par projections gaussiennes, intégration symétrique sur [-3, 3]."""
    directions = F.normalize(torch.randn(z.shape[-1], projections, device=z.device), dim=0)
    t = torch.linspace(0, 3, 9, device=z.device)
    phase = (z @ directions).unsqueeze(-1) * t
    ref = (-.5 * t.square()).exp()
    error = (phase.cos().mean(0) - ref).square() + phase.sin().mean(0).square()
    return 2 * len(z) * torch.trapezoid(error * ref, t).mean()


class LeWM(nn.Module):
    def __init__(self):
        super().__init__()
        self.register_buffer("center", torch.zeros(WIDTH))
        self.register_buffer("scale", torch.ones(WIDTH))
        self.register_buffer("magnitude", torch.ones(len(TARGETS)))
        self.encoder = nn.Sequential(nn.Linear(WIDTH, 128), nn.SiLU(), nn.Linear(128, LATENT))
        self.dynamics = nn.Sequential(nn.Linear(LATENT+26, 96), nn.SiLU(), nn.Linear(96, LATENT))
        self.readout = nn.Sequential(nn.Linear(2*LATENT, 96), nn.SiLU(), nn.Linear(96, len(TARGETS)))

    @torch.no_grad()
    def calibrate(self, data):
        x, _, delta = data
        self.center.copy_(x[:, 0].mean(0))
        self.scale.copy_(x[:, 0].std(0, unbiased=False).clamp_min(.08))
        self.magnitude.copy_(delta.square().mean(0).sqrt().clamp_min(.05))

    def encode(self, x):
        return self.encoder(((x-self.center)/self.scale).clamp(-6, 6))

    def advance(self, z, action):
        return z + self.dynamics(torch.cat((z, action), -1))

    def forecast(self, z, step):
        # The 5 s head uses the proposed first action only, never the later decisions.
        return self.readout(torch.cat((z, step-z), -1)) * self.magnitude

    def forward(self, x, action):
        z = self.encode(x)
        delta = self.forecast(z, self.advance(z, action))
        current = x[:, INDICES]
        future = (current + delta).clamp(max=1)
        low = torch.zeros_like(current)
        low[:, NAMES.index("valence")] = -1
        return torch.maximum(future, low) - current

    def loss(self, x, actions, delta):
        z = self.encode(x)
        one = self.advance(z[:, 0], actions[:, 0])
        two = self.advance(one, actions[:, 1])
        latent = .5 * (F.mse_loss(one, z[:, 1]) + F.mse_loss(two, z[:, 2]))
        reg = sigreg(z[:, 0])
        err = ((self.forecast(z[:, 0], one) - delta) / self.magnitude).square().mean(0)
        affect = err[7:].mean()
        body = err[:7].mean()
        return latent + .05*reg + affect + .35*body, torch.stack((latent, reg, affect, body)).detach()


def train_epoch(model, optimizer, data, batch=512):
    model.train()
    rows = []
    for ids in torch.randperm(len(data[0]), device=data[0].device).split(batch):
        if len(ids) < 32:
            continue
        loss, row = model.loss(*(x[ids] for x in data))
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
        optimizer.step()
        rows.append(row)
    model.eval()
    return torch.stack(rows).mean(0).tolist()


def scores(pred, delta):
    mse = (pred - delta).square().mean(0)
    baseline = delta.square().mean(0)
    mae = (pred-delta).abs().mean(0)
    result = {}
    for name, a, b, e in zip(NAMES, mse.tolist(), baseline.tolist(), mae.tolist()):
        result[name] = dict(mse=a, persistence=b, mae=e, skill=1-a/b if b > 1e-7 else None)
    return result


@torch.no_grad()
def evaluate(model, data):
    x, actions, delta = data
    model.eval()
    z = model.encode(x)
    one = model.advance(z[:, 0], actions[:, 0])
    two = model.advance(one, actions[:, 1])
    pred = model(x[:, 0], actions[:, 0])
    report = scores(pred, delta)
    # Exclude an already active fear response from the warning counts.
    alarm = NAMES.index("alarm")
    calm = x[:, 0, TARGETS["alarm"]] < .10
    onset = calm & (delta[:, alarm] >= .15)
    alert = calm & (pred[:, alarm] >= .10)
    warnings = dict(calm=int(calm.sum()), rises=int(onset.sum()), alerts=int(alert.sum()),
                    hits=int((onset & alert).sum()))
    # Spectrum of the centered held-out embeddings.
    eigen = torch.linalg.eigvalsh(torch.cov(z[:, 0].T)).clamp_min(0)
    p = eigen / eigen.sum().clamp_min(1e-10)
    rank = (-(p * p.clamp_min(1e-10).log()).sum()).exp()
    loss = ((pred-delta)/model.magnitude).square().mean(0)
    return dict(count=len(delta), rank=rank.item(), warnings=warnings,
                latent1=F.mse_loss(one, z[:, 1]).item(),
                latent2=F.mse_loss(two, z[:, 2]).item(), score=(loss[7:].mean()+.35*loss[:7].mean()).item(),
                targets=report)
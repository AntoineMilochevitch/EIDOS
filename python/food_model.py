"""Short-horizon imagination using local observations and the frozen LeWM transition."""
import argparse
import json
from pathlib import Path

import torch
from torch import nn
import torch.nn.functional as F

from lewm import LeWM, HORIZON, LATENT
from train import atomic

ROOT = Path(__file__).resolve().parents[1]
OUTCOMES = ("proximity", "reach", "stock_gain", "meal", "contact")
LOCAL = (0, 1, 2, 3, 4, 5, 6, 9, 10, 27, 37, 55, 56, 64, 68, 89, 111, 112, 116, 117, 121, 127)


def load(path):
    return torch.load(path, weights_only=True, map_location="cpu")


def stock(obs):
    return obs[...,10] + obs[...,64]


def targets(future):
    """First second proximity and three observed outcomes over the next five seconds."""
    distance = future[:,1,18:20].norm(dim=-1) * (14*future[:,1,27])
    proximity = future[:,1,37] * (1-distance/10).clamp(0,1)
    reach = future[:,1:,89].amax(1)
    gain = stock(future).diff(dim=1).amax(1) > .05
    meal = (future[:,:,0] + future[:,:,111]).diff(dim=1).amax(1) > .05
    return torch.stack((proximity, reach, gain, meal, future[:,1,55]), -1)


def examples(trace, require_sleep, attempts=None):
    obs, live, done = (trace[k] for k in ("obs","live","done"))
    n = len(obs)-HORIZON
    valid = live.unfold(0,HORIZON+1,1).all(-1)
    valid &= ~done[:-1].unfold(0,HORIZON,1).any(-1)
    valid &= (obs[:n,:,[13,57,113]] < .5).all(-1)
    if require_sleep:
        # Offline replay of completed waking experience only. A death cannot close a window.
        deep = (obs[:,:,115] > .5) & live & ~done
        # A slot can be reused. A later life must not unlock an earlier life's replay.
        later = torch.zeros_like(deep)
        for t in range(len(deep)-1,-1,-1):
            later[t] = deep[t]
            if t+1 < len(deep):
                later[t] |= live[t] & ~done[t] & later[t+1]
        valid &= later[HORIZON:]
        valid &= (obs[:,:,115] < .5).unfold(0,HORIZON,1)[:n].all(-1)
    t,i = valid.nonzero(as_tuple=True)
    future = torch.stack([obs[t+j,i] for j in range(HORIZON+1)],1)
    x = torch.cat((obs[t,i],trace["hidden"][t,i]),1)
    action = trace["action"][t,i]
    if attempts is not None:
        # Gather and eat both take longer than one decision in this rule set. An
        # immediate start is distinct from a later successful meal in the same window.
        code = 4*action[:,:24].argmax(1) + 2*(stock(x)>0).long() + (future[:,1,57]>.5).long()
        attempts += torch.bincount(code,minlength=96).reshape(24,2,2)
    return x, action, targets(future)


def encode_action(verb, raw):
    return torch.cat((F.one_hot(verb,24).float(), raw.tanh()*(verb < 2)[...,None]),-1)


def features(net, x, action):
    # Signed projections share evidence across rotations. Both signs can be learned.
    z = net.encode(x)
    step = net.advance(z, action)
    fruit = x[:,18:20] * (14*x[:,27:28])
    move = action[:,24:]
    bearing = F.normalize(fruit, dim=-1)
    dot = (bearing*move).sum(-1)
    geometry = torch.stack((fruit.norm(dim=-1)/10, move.norm(dim=-1), dot,
                            (x[:,45:47]*move).sum(-1), (x[:,51:53]*move).sum(-1)), -1)
    # Short-range solid cells and the nearest available visual ray for this motion.
    # A missing ray outside the visual cone carries no clearance information.
    cardinal = torch.cat((move,-move),-1).clamp_min(0)
    heading = x[:,51:53]
    side = torch.stack((-heading[:,1],heading[:,0]),1)
    angles = torch.linspace(-80,80,8,device=x.device).deg2rad()
    rays = heading[:,None]*angles.cos()[None,:,None] + side[:,None]*angles.sin()[None,:,None]
    alignment, ray = (rays*F.normalize(move,dim=1)[:,None]).sum(-1).max(1)
    ranges = x[:,79:87].gather(1,ray[:,None])[:,0] * (14*x[:,27])
    geometry = torch.cat((geometry,torch.stack(((x[:,32:36]*cardinal).sum(-1),
                          (alignment>.96).float(), (alignment>.96)*torch.exp(-ranges/2)),1)),1)
    # Each verb can learn a different dependency on carried resources and current need.
    conditions = torch.stack((stock(x)>0, x[:,0]+x[:,111], x[:,37], x[:,89]),1)
    interactions = (conditions[:,:,None]*action[:,None,:24]).flatten(1)
    return torch.cat((z, step-z, x[:,LOCAL], x[:,79:87], geometry, action[:,:24], interactions),-1)


class FoodHead(nn.Module):
    def __init__(self):
        super().__init__()
        size = 2*LATENT + len(LOCAL) + 8 + 8 + 24*5
        self.register_buffer("rejection", torch.zeros(24,2))
        self.register_buffer("center", torch.zeros(size))
        self.register_buffer("scale", torch.ones(size))
        self.net = nn.Sequential(nn.Linear(size,96), nn.SiLU(), nn.Linear(96,64), nn.SiLU(), nn.Linear(64,len(OUTCOMES)))

    def forward(self, inputs):
        return self.net(((inputs-self.center)/self.scale).clamp(-6,6))


def dataset(paths, net, sleeping, attempts=None):
    parts = []
    for path in paths:
        x, a, y = examples(load(path), sleeping, attempts)
        parts.append((features(net,x,a),y))
    return tuple(torch.cat(group) for group in zip(*parts))


@torch.no_grad()
def evaluate(head, data, reference):
    x,y = data
    p = head(x).sigmoid()
    mse = (p-y).square().mean(0)
    base = (reference-y).square().mean(0)
    return dict(count=len(y), frequency=y.mean(0).tolist(),
                mse=mse.tolist(), skill=dict(zip(OUTCOMES, (1-mse/base.clamp_min(1e-8)).tolist())))


def train(folder, destination, epochs=20, extra=None):
    paths = sorted(folder.glob("map-*.pt"))
    if len(paths) < 9 or epochs < 1:
        raise ValueError("Il faut au moins neuf cartes et une époque")
    source = load(folder / "lewm-alert.pt")
    if any(not torch.equal(p,source["actor"][k]) for k,p in load(folder/"actor.pt").items()):
        raise ValueError("Les observations et le modèle doivent avoir la même GRU")
    net = LeWM().eval().requires_grad_(False)
    net.load_state_dict(source["model"])
    # Match the 12/3/3 split of affects02. No updates on validation or test trajectories.
    train_paths = paths[:-6]
    if extra:
        more = sorted(extra.glob("map-*.pt"))
        other = load(extra/"actor.pt")
        if not more or {p.stem for p in paths} & {p.stem for p in more} or any(
                not torch.equal(other[k],v) for k,v in source["actor"].items()):
            raise ValueError("Graines superposées ou autre GRU")
        train_paths = more + train_paths
    attempts = torch.zeros(24,2,2,dtype=torch.long)
    x,y = dataset(train_paths, net, True, attempts)
    validation = dataset(paths[-6:-3], net, False)
    if len(x) < 256 or not (y.sum(0)>0).all():
        raise ValueError("Expérience insuffisante avant le sommeil")
    head = FoodHead()
    head.rejection[2:4] = attempts[2:4,:,0] / (attempts[2:4].sum(-1)+8)
    head.center.copy_(x.mean(0))
    head.scale.copy_(x.std(0).clamp_min(.08))
    optimizer = torch.optim.AdamW(head.parameters(), lr=.002)
    best = float("inf")
    reference = y.mean(0)
    for epoch in range(epochs):
        for ids in torch.randperm(len(x)).split(512):
            loss = F.binary_cross_entropy_with_logits(head(x[ids]),y[ids])
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(head.parameters(),1.,error_if_nonfinite=True)
            optimizer.step()
        report = evaluate(head, validation, reference)
        score = sum(report["skill"].values())
        if -score < best:
            best = -score
            chosen = dict(epoch=epoch+1, validation=report, model={k:v.clone() for k,v in head.state_dict().items()})
    head.load_state_dict(chosen["model"])
    result = dict(format="EidosFood3", attempts=attempts[2:4].tolist(), training=len(y), train_maps=[p.stem for p in train_paths],
                  validation_maps=[p.stem for p in paths[-6:-3]], test_maps=[p.stem for p in paths[-3:]],
                  epoch=chosen["epoch"], validation=chosen["validation"],
                  test=evaluate(head,dataset(paths[-3:],net,False),reference))
    # The readout may adapt at night but the latent coordinates must stay fixed.
    frozen = {k:v for k,v in source["model"].items() if not k.startswith("readout.")}
    destination.parent.mkdir(exist_ok=True,parents=True)
    atomic(destination,lambda p:torch.save(dict(**result, model=chosen["model"], frozen=frozen),p))
    destination.with_suffix(".json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n", encoding="utf-8")
    print(len(y), chosen["epoch"], result["test"])


def restore(net, saved):
    if saved.get("format") in ("EidosSequence1","EidosSequence2"):
        from sequence_planner import Planner
        return Planner(net,saved)
    if saved["format"] not in ("EidosFood2","EidosFood3") or any(not torch.equal(net.state_dict()[k],v)
                                              for k,v in saved["frozen"].items()):
        raise ValueError("Coordonnées LeWM incompatibles")
    with torch.random.fork_rng(devices=[]):
        head = FoodHead().eval()
        model = dict(saved["model"])
        if saved["format"]=="EidosFood2":
            model["rejection"] = torch.zeros_like(head.rejection)
        head.load_state_dict(model)
    return head


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=ROOT/"runs/lewm/affects02")
    parser.add_argument("--output", type=Path, default=ROOT/"runs/imagination/food-v4.pt")
    parser.add_argument("--extra", type=Path)
    parser.add_argument("--epochs", type=int, default=20)
    args = parser.parse_args()
    torch.manual_seed(91)
    torch.set_num_threads(2)
    train(args.folder, args.output, args.epochs, args.extra)
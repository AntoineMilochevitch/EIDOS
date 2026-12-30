"""Learn a bounded sensorimotor adjustment from local experiences during deep sleep."""
import torch
from torch.nn.functional import normalize

CAPACITY = 600


def cues(obs):
    # The retinal offset and the quantised sound bearing are body-local observations.
    # No world coordinates, attacker identity or access to Unity's attack counters.
    seen = obs[:, 39] > .5
    visual, sound = obs[:, 22:24], obs[:, 41:43]
    bearing = normalize(torch.where(seen[:, None], visual, sound), dim=1)
    heard = sound.square().sum(-1) > .1
    distance = visual.norm(dim=1) * (14 * obs[:, 27])
    proximity = (1 - distance / 10).clamp(0, 1)
    risk = torch.where(seen, proximity, .42 * heard)
    # Sleeping agents do not see. An injury can still increase the salience of a sound.
    risk = torch.where(obs[:,13] > .5, .42 * heard, risk)
    bearing = torch.where((obs[:,13] > .5)[:,None], sound, bearing)
    intensity = (risk + .35 * obs[:,56]).clamp(0, 1) * (bearing.square().sum(-1) > .1)
    return bearing, intensity, risk


class ThreatLearning:
    """Shared linear estimates fitted to random variations around the sampled policy.

    The first three regressors measure unexpected motion along the perceived bearing,
    locomotion vs other actions, and sprint vs other actions. The remaining columns
    control for the starting conditions. All three corrections start at zero.
    """
    def __init__(self, state=None):
        self.gram = torch.eye(7) * 4
        self.rhs = torch.zeros(7)
        self.pending = {}
        if state is not None:
            self.gram, self.rhs, self.pending = state["gram"], state["rhs"], state["pending"]
        self.fit()

    def save(self):
        return dict(gram=self.gram, rhs=self.rhs, pending=self.pending)

    def fit(self):
        estimate = torch.linalg.solve(self.gram, self.rhs)[:3]
        if not torch.isfinite(estimate).all():
            raise FloatingPointError("Estimation motrice non finie")
        self.coefficients = torch.tanh(estimate * 9) * torch.tensor([2., 1.4, 1.8])

    def begin(self, steps, people):
        self.people = list(people)
        self.start = [0] * len(people)
        self.rows = torch.zeros(steps, len(people), 9)
        self.updates = self.samples = self.exposed = 0
        self.shift = 0.

    def trace(self, t, i):
        rows = self.rows[self.start[i]:t, i]
        old = self.pending.get(self.people[i])
        if old is not None:
            rows = torch.cat((old, rows))
        return rows[-CAPACITY:]

    @torch.no_grad()
    def consolidate(self, t, i):
        # Consume only completed transitions. Hold the final row for the next window.
        rows = self.trace(t, i)
        if len(rows) < 2:
            return
        self.pending[self.people[i]] = rows[-1:].clone()
        self.start[i] = t
        valid = rows[:-1, 3] > 0
        if not valid.any():
            return
        x = rows[:-1, :7][valid]
        # Relief, pain and lost health, measured *after* the sampled action.
        # Neither an action nor a direction has a predetermined sign.
        cost = rows[:,7] + 4*(1-rows[:,8])
        y = (cost[:-1] - cost[1:])[valid].clamp(-1, 1)
        self.gram = .99 * self.gram + x.T @ x + .04 * torch.eye(7)
        self.rhs = .99 * self.rhs + x.T @ y
        self.fit()
        self.samples += len(x)
        self.updates += 1

    def adjust(self, obs, base):
        bearing, intensity, risk = cues(obs)
        shift = bearing * (intensity * self.coefficients[0])[:, None]
        adjusted = base.clone()
        adjusted[:, :2] += (intensity * self.coefficients[1])[:, None]
        adjusted[:, 1] += intensity * self.coefficients[2]
        return adjusted, shift, bearing, intensity, risk

    def choose(self, actor, h, value, obs, base, emotion, t, slots):
        adjusted, shift, bearing, intensity, risk = self.adjust(obs, base)
        logits = adjusted + emotion
        output = actor.sample(logits, h, value, motion_shift=shift)
        verb, raw = output[:2]
        active = (intensity > 0) & (obs[:,13] < .5) & (obs[:,113] < .5)
        moving = (verb < 2).float()
        innovation = (raw - actor.direction(h) - shift) / actor.log_std.clamp(-2.5, .5).exp()
        radial = (innovation * bearing).sum(-1) * moving
        probs = logits.softmax(-1)
        inputs = torch.stack((radial, moving-probs[:,:2].sum(-1), (verb==1).float()-probs[:,1],
                              active.float(), risk, obs[:,56], obs[:,39],
                              risk + .65*obs[:,56], obs[:,2]), -1)
        self.rows[t,slots] = inputs
        self.exposed += int(active.sum())
        self.shift += float(shift.norm(dim=1)[active].sum())
        return output, adjusted, logits

    def finish(self, survivors):
        self.pending = {p:self.trace(len(self.rows),i).clone() for p,i in survivors.items()}
        return dict(threat_updates=self.updates, threat_samples=self.samples,
                    threat_seconds=self.exposed, threat_shift=self.shift/self.exposed if self.exposed else None,
                    threat_direction=float(self.coefficients[0]), threat_move=float(self.coefficients[1]),
                    threat_run=float(self.coefficients[2]))
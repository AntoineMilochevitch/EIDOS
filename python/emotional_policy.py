"""Adaptation des verbes pendant le sommeil. La politique de survie reste gelée."""
import torch
from torch.nn import functional as F

from sleep_memory import SleepMemory, advance_preferences
from threat_learning import ThreatLearning


HORIZON = 6
FEATURES = 19 + 4
LIMIT = .55  # maximum absolute correction, in logit units
CAPACITY = 600


def features(obs, stable=False):
    """Only self and visible neighbour signals. No identity, position or global state."""
    affect = obs[:, 120:139]
    # Signed interaction terms distinguish e.g. the same frustration at different impulsivities.
    intensity = torch.stack((obs[:, 121], obs[:, 120], obs[:, 123] + obs[:, 135], obs[:, 122]), -1)
    traits = 2 * obs[:, [28, 29, 31, 140]] - 1
    x = torch.cat((affect, intensity * traits), -1)
    # Fall back to the original policy during tasks, sleep and acute physiological crises.
    free = (obs[:, [13, 57, 113, 114, 115]] < .5).all(-1)
    reserve = torch.minimum(obs[:, [0, 1, 3]].amin(-1), obs[:, 2] - .10)
    gate = free * ((reserve - .15) / .20).clamp(0, 1)
    if stable:
        # Relinquish control before depletion. No global access, masking or forced verb.
        gate *= ((obs[:, 1] - .40) / .30).clamp(0, 1)
        gate *= ((obs[:, 0] - .25) / .25).clamp(0, 1)
    return F.normalize(x, dim=-1, eps=1.) * gate[:, None]


def correction(x, weights):
    if weights.ndim == 2:
        out = x @ weights
    else:
        out = torch.bmm(x[:, None], weights).squeeze(1)
    return LIMIT * torch.tanh(out / LIMIT)


def distance(a, b):
    return .5 * (a.softmax(-1) - b.softmax(-1)).abs().sum(-1)


def examples(trace):
    # The validation boundary is applied to raw time steps before constructing targets.
    n = len(trace["value"]) - HORIZON
    if n <= 0:
        return None
    valid = trace["awake"].unfold(0, HORIZON + 1, 1).all(-1)
    valid = valid & trace["x"][:n].abs().sum(-1).gt(0)
    if not valid.any():
        return None
    gamma = .994459848
    returns = sum((gamma**k) * trace["reward"][k:k+n] for k in range(HORIZON))
    advantage = returns + gamma**HORIZON * trace["value"][HORIZON:] - trace["value"][:n]
    body = advantage
    # Reward a bounded improvement over the experienced starting state, not permanent high arousal.
    change = trace["tone"][HORIZON:] - trace["tone"][:n]
    advantage = advantage + .10 * change.clamp(-.5, .5)
    result = {k: trace[k][:n][valid] for k in ("x", "base", "verb", "old")}
    result["adv"] = advantage[valid].clamp(-1, 1)
    if "surprise" in trace:
        result["body"] = body[valid].clamp(-1, 1)
        result["priority"] = (change.abs() + trace["surprise"][HORIZON:] +
                              .5 * trace["distress"][:n] + body.abs())[valid].clamp_max(3)
    return result


def objective(data, weights, key="adv"):
    """Clipped surrogate on sampled verbs. Movement is unchanged so its density cancels."""
    shift = correction(data["x"], weights)
    logp = (data["base"] + shift).log_softmax(-1)
    logp = logp.gather(1, data["verb"][:, None]).squeeze(1)
    ratio = (logp - data["old"]).exp()
    adv = data[key]
    return torch.minimum(ratio * adv, ratio.clamp(.85, 1.15) * adv).mean()


class EmotionalPolicy:
    def __init__(self, mode, state=None):
        if mode not in ("shared", "personal", "stable", "balanced", "adaptive"):
            raise ValueError("Mode de politique émotionnelle inconnu")
        self.balanced = mode in ("balanced", "adaptive")
        self.stable = mode == "stable" or self.balanced
        self.mode = mode
        self.motor = None
        self.personal = mode != "shared"
        self.shared = torch.zeros(FEATURES, 24)
        self.private = {}
        self.history = {}
        self.asleep = {}
        if state is not None:
            if state.get("balance") != (mode if self.balanced else None):
                raise ValueError("Mode de consolidation incompatible")
            if state["format"] != ("EidosEmotion2" if self.stable else "EidosEmotion1") or state["personal"] != self.personal:
                raise ValueError("Politique émotionnelle incompatible")
            self.shared = state["shared"]
            self.private = state["private"]
            self.history = state["history"]
            self.asleep = state["asleep"]
        if mode == "adaptive":
            self.motor = ThreatLearning(state["motor"] if state is not None else None)
        if self.stable:
            self.sleep = SleepMemory(state["sleep"] if state is not None else None)

    def save(self):
        result = dict(format="EidosEmotion1", personal=self.personal, shared=self.shared,
                      private=self.private, history=self.history, asleep=self.asleep)
        if self.stable:
            result.update(format="EidosEmotion2", sleep=self.sleep.people)
        if self.balanced:
            result.update(balance=self.mode)
        if self.motor:
            result.update(motor=self.motor.save())
        return result

    def begin(self, steps, people):
        self.people = list(people)
        if self.motor:
            self.motor.begin(steps, people)
        self.start = [0] * len(people)
        size = (steps, len(people))
        self.buffer = dict(x=torch.zeros(*size, FEATURES), base=torch.zeros(*size, 24),
                           old=torch.zeros(size), verb=torch.zeros(size, dtype=torch.long),
                           value=torch.zeros(size), reward=torch.zeros(size), tone=torch.zeros(size),
                           awake=torch.zeros(size, dtype=torch.bool))
        if self.stable:
            self.sleep.reset_metrics()
            self.buffer.update(surprise=torch.zeros(size), distress=torch.zeros(size))
            self.stability = []
        if self.personal:
            for person in people:
                if person not in self.private:
                    self.private[person] = torch.zeros_like(self.shared)
        self.attempts = self.accepted = self.eligible = self.changed = 0
        self.effect = self.individual = 0.

    def weights(self, people):
        if self.personal:
            return self.shared + torch.stack([self.private[p] for p in people])
        return self.shared

    @torch.no_grad()
    def step(self, actor, obs, prior, t, slots):
        people = [self.people[i] for i in slots]
        # Stable update order even if Unity reorders its batch.
        for person, slot, deep in sorted(zip(people, slots, (obs[:, 115] > .5).tolist())):
            if deep and not self.asleep.get(person, False):
                if self.motor:
                    self.motor.consolidate(t, slot)
                self.consolidate(t, slot)
            self.asleep[person] = deep
        h, value, following = actor.encode(obs[:, None], prior)
        h, value = h[:, 0], value[:, 0]
        base = actor.verb_logits(obs, h)
        x = features(obs, self.stable)
        if self.stable:
            self.buffer["surprise"][t,slots] = obs[:,138].abs()
            self.buffer["distress"][t,slots] = obs[:,[121,122,124]].amax(-1)
        emotion = correction(x, self.weights(people))
        if self.motor:
            output, base, logits = self.motor.choose(actor, h, value, obs, base, emotion, t, slots)
        else:
            logits = base + emotion
            output = actor.sample(logits, h, value)
        verb = output[0]
        old = logits.log_softmax(-1).gather(1, verb[:, None]).squeeze(1)
        eligible = x.abs().sum(-1) > 0
        self.eligible += int(eligible.sum())
        self.effect += distance(base, logits).sum().item()
        self.changed += int((base.argmax(-1) != logits.argmax(-1)).sum())
        if self.personal:
            self.individual += distance(base + correction(x, self.shared), logits).sum().item()
        tone = obs[:, 127] - .25 * obs[:, 6]
        awake = (obs[:, 13] < .5) & (obs[:, 113] < .5)
        for k, v in dict(x=x, base=base, old=old, verb=verb, value=value,
                         tone=tone, awake=awake).items():
            self.buffer[k][t, slots] = v
        return output, following

    def trace(self, t, i):
        previous = self.history.get(self.people[i])
        result = {}
        for k, values in self.buffer.items():
            current = values[self.start[i]:t, i]
            if previous is not None:
                current = torch.cat((previous[k], current))
            result[k] = current[-CAPACITY:].clone()
        return result

    @torch.enable_grad()
    def consolidate(self, t, i):
        person = self.people[i]
        trace = self.trace(t, i)
        awake = trace["awake"].nonzero().flatten()
        if len(awake) < 80:
            return
        split = int(awake[3*len(awake)//4])
        train = examples({k:v[:split] for k,v in trace.items()})
        test = examples({k:v[split:] for k,v in trace.items()})
        if train is None or test is None or len(train["adv"]) < 32 or len(test["adv"]) < 10:
            return
        self.history.pop(person, None)
        self.start[i] = t
        self.attempts += 1
        # Apply the same centering and scale to both sets. No gradients on held-out actions.
        mean = train["adv"].mean()
        std = train["adv"].std(unbiased=False).clamp_min(.01)
        for batch in (train, test):
            batch["adv"] = ((batch["adv"] - mean) / std).clamp(-3, 3)
        if self.stable:
            priority = train.pop("priority")
            test.pop("priority")
            train, anchor = self.sleep.prepare(person, train, test, priority)
        current = self.shared + self.private[person] if self.personal else self.shared
        candidate = current.clone().requires_grad_()
        for _ in range(3):
            grad, = torch.autograd.grad(objective(train, candidate), candidate)
            with torch.no_grad():
                candidate.add_(.045 * grad / grad.norm().clamp_min(.02))
        with torch.no_grad():
            delta = candidate - current
            shared = (.999 * self.shared + delta).clamp(-.4, .4)
            updated = shared
            if self.stable:
                record = self.sleep.people[person]
                habit = record.get("habit", self.private[person])
                durable = record.get("durable", self.private[person])
                # Preserve the slow component while giving the individual's own experience
                # more influence. Neither identity nor a desired level of diversity enters the loss.
                fast, slow = advance_preferences(record, habit, durable, delta * (1.65 if self.balanced else 1))
                private = .45 * fast + .55 * slow
                shared = (.998 * self.shared + (.10 if self.balanced else .20) * delta).clamp(-.2,.2)
                updated = shared + private
            elif self.personal:
                private = (.99 * self.private[person] + 1.5 * delta).clamp(-.4, .4)
                updated = shared + private
            if objective(test, updated) <= objective(test, current) + 1e-6:
                return
            if self.stable:
                self.sleep.checks += 1
                safe = objective(test, updated, "body") >= objective(test, current, "body") - .0001
                if anchor is not None:
                    safe &= objective(anchor, updated) >= objective(anchor, current) - .002
                    safe &= objective(anchor, updated, "body") >= objective(anchor, current, "body") - .0002
                if not safe:
                    self.sleep.rejected += 1
                    return
                record.update(habit=fast, durable=slow, accepted=record.get("accepted",0)+1)
                # Same observations and reference logits before/after this accepted sleep update.
                previous = test["base"] + correction(test["x"], current)
                following = test["base"] + correction(test["x"], updated)
                self.stability.append(distance(previous, following).mean().item())
            if not torch.isfinite(updated).all():
                raise FloatingPointError("Mise à jour émotionnelle non finie")
            self.shared = shared
            if self.personal:
                self.private[person] = private
            self.accepted += 1

    def finish(self, done):
        survivors = {p:i for i,p in enumerate(self.people) if not done[:, i].any()}
        self.history = {p:self.trace(len(done), i) for p,i in survivors.items()}
        self.private = {p:w for p,w in self.private.items() if p in survivors}
        self.asleep = {p:v for p,v in self.asleep.items() if p in survivors}
        out = self.motor.finish(survivors) if self.motor else {}
        if self.stable:
            self.sleep.prune(survivors)
            out.update(self.sleep.metrics("policy"))
            out["sleep_change"] = sum(self.stability)/len(self.stability) if self.stability else None
        return dict(**out, emotion_trials=self.attempts, emotion_updates=self.accepted,
                    emotion_choices=self.eligible,
                    emotion_tv=self.effect/self.eligible if self.eligible else None,
                    emotion_changes=self.changed/self.eligible if self.eligible else None,
                    private_tv=self.individual/self.eligible if self.eligible and self.personal else None)
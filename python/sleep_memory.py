"""Bounded rehearsal and independent historical checks for each living individual."""
import torch


def restrict(data, indices):
    return {k:v[indices].clone() for k,v in data.items()}


def join(left, right):
    return {k:torch.cat((left[k], right[k])) for k in left}


class SleepMemory:
    """Training examples never enter the historical check. Only detached CPU tensors persist."""
    def __init__(self, state=None):
        self.people = state if state is not None else {}
        self.reset_metrics()

    def reset_metrics(self):
        self.replayed = self.rejected = self.checks = 0

    def prune(self, living):
        self.people = {p:v for p,v in self.people.items() if p in living}

    @torch.no_grad()
    def prepare(self, person, train, validation, priority):
        record = self.people.setdefault(person, {"cycles":0})
        record["cycles"] += 1
        # A local generator keeps sleep sampling independent of motor decisions.
        rng = torch.Generator().manual_seed(3891 + record["cycles"])
        previous = record.get("archive")
        mixed = train
        if previous is not None:
            n = min(len(priority)//2, len(record["priority"]))
            ids = torch.randperm(len(record["priority"]), generator=rng)[:n]
            mixed = join(train, restrict(previous, ids))
            self.replayed += n
            train = join(train, previous)
            priority = torch.cat((priority, .94 * record["priority"]))
        # Keep both salient experiences and a diverse sample of ordinary events.
        important = priority.argsort(descending=True, stable=True)
        other = important[48:]
        ids = torch.cat((important[:48], other[torch.randperm(len(other), generator=rng)[:48]]))
        record["archive"] = restrict(train, ids)
        record["priority"] = priority[ids].clone()
        if "anchor" not in record:
            n = len(next(iter(validation.values())))
            record["anchor"] = restrict(validation, torch.randperm(n, generator=rng)[:48])
            return mixed, None
        return mixed, record["anchor"]

    def metrics(self, prefix):
        return {prefix+"_replayed":self.replayed, prefix+"_checks":self.checks,
                prefix+"_rejected":self.rejected}


def advance_preferences(record, habit, durable, gradient):
    """Fast per-life habits decay towards slower, repeatedly reinforced preferences."""
    proposals = (habit.lerp(durable, .12) + gradient).clamp(-.4,.4)
    rate = max(.02, 1/(record.get("accepted", 0) + 3))
    slow = durable.lerp(proposals, rate)
    return proposals, slow


@torch.no_grad()
def prediction_errors(net, data):
    error = (net(data["x"][:,0], data["actions"][:,0]) - data["delta"])/net.magnitude
    square = error.square()
    return torch.stack((square[:,7:].mean()+.35*square[:,:7].mean(),
                        square[:,[0,1,2]].mean(), square[:,1].mean()))


def predictive_guard(memory, person, incumbent, candidate, anchor):
    # Compare against both the previous and the initial score to prevent cumulative drift.
    record = memory.people[person]
    if anchor is None:
        record["reference"] = prediction_errors(incumbent, record["anchor"])
        return True
    memory.checks += 1
    before = prediction_errors(incumbent, anchor)
    after = prediction_errors(candidate, anchor)
    ceiling = torch.minimum(before * 1.005, record["reference"] * 1.02) + 1e-5
    ok = bool((after <= ceiling).all())
    memory.rejected += int(not ok)
    return ok
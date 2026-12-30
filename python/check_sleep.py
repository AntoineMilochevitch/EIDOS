"""Contrôles rapides des archives, des préférences et de la protection physiologique."""
import copy

import torch

from emotional_policy import EmotionalPolicy, features
from lewm import LeWM, TARGETS, WIDTH
from sleep_memory import SleepMemory, advance_preferences, predictive_guard


def check_archive():
    memory = SleepMemory()
    train = dict(id=torch.arange(200))
    validation = dict(id=torch.arange(300, 400))
    priority = torch.arange(200).float()
    rng = torch.get_rng_state()
    _, anchor = memory.prepare(1, train, validation, priority)
    assert anchor is None
    record = memory.people[1]
    ids = record["archive"]["id"]
    assert len(set(ids.tolist())) == 96
    assert set(range(152, 200)) <= set(ids.tolist())
    resumed = SleepMemory(copy.deepcopy(memory.people))
    recent = dict(id=torch.arange(400, 480))
    mixed, control = memory.prepare(1, recent, validation, torch.zeros(80))
    again, check = resumed.prepare(1, recent, validation, torch.zeros(80))
    assert torch.equal(rng, torch.get_rng_state())
    assert torch.equal(mixed["id"], again["id"]) and torch.equal(control["id"], check["id"])
    assert memory.replayed == 40 and len(mixed["id"]) == 120
    assert len(control["id"]) == 48 and control["id"].min() >= 300
    assert not set(control["id"].tolist()).intersection(mixed["id"].tolist())
    assert torch.isclose(record["priority"][0], .94*priority.max())
    memory.prepare(2, train, validation, priority)
    memory.prune({2})
    assert set(memory.people) == {2}


@torch.no_grad()
def check_protection():
    net = LeWM().eval()
    for p in net.parameters():
        p.zero_()
    candidate = copy.deepcopy(net)
    data = dict(x=torch.zeros(64, 3, WIDTH), actions=torch.zeros(64, 2, 26),
                delta=torch.zeros(64, len(TARGETS)))
    memory = SleepMemory()
    _, anchor = memory.prepare(1, data, data, torch.zeros(64))
    assert predictive_guard(memory, 1, net, net, anchor)
    anchor = memory.people[1]["anchor"]
    assert predictive_guard(memory, 1, net, candidate, anchor)
    candidate.readout[-1].bias[1] = 1
    assert not predictive_guard(memory, 1, net, candidate, anchor)
    assert memory.rejected == 1 and memory.checks == 2

    obs = torch.zeros(3, 144)
    obs[:, :4] = obs[:, 121] = 1
    obs[1, 1] = .40
    obs[2, 0] = .25
    assert features(obs, True)[0].any() and not features(obs, True)[1:].any()
    assert features(obs)[1:].any()
    fast, slow = advance_preferences({}, torch.zeros(1), torch.zeros(1), torch.ones(1))
    assert 0 < slow.item() < fast.item() <= .401
    fast2, slow2 = advance_preferences({"accepted":60}, fast, slow, torch.zeros(1))
    assert slow < slow2 < fast2 < fast
    try:
        EmotionalPolicy("stable", EmotionalPolicy("personal").save())
    except ValueError:
        pass
    else:
        raise AssertionError("Une mémoire ancienne a été chargée dans le nouveau mode")


if __name__ == "__main__":
    check_archive()
    check_protection()
    print("Sleep checks OK")
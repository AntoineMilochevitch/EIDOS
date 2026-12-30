"""Contrôles déterministes de la politique émotionnelle et des identités de vie."""
from copy import deepcopy

import torch

from emotional_policy import EmotionalPolicy, LIMIT, correction, features
from ppo import LIFE_WIDTH, RecurrentPolicy


def observations(n):
    obs = torch.zeros(n, LIFE_WIDTH)
    obs[:, :6] = .8
    obs[:, 87:89] = 1
    obs[:, 122] = .7
    obs[:, 127] = -.45
    obs[:, 135] = .2
    obs[:, 143] = .35
    return obs


def test_baseline():
    actor = RecurrentPolicy(width=LIFE_WIDTH).eval()
    adapter = EmotionalPolicy("personal")
    adapter.begin(6, [4,9])
    obs = observations(2)
    prior = actor.initial_state(2)
    torch.manual_seed(7)
    a, ha = actor.step(obs, prior)
    torch.manual_seed(7)
    b, hb = adapter.step(actor, obs, prior, 0, [1,0])
    for u,v in zip(a,b):
        assert torch.equal(u,v)
    assert torch.equal(ha,hb)
    assert not adapter.attempts and not adapter.shared.any()
    neutral = obs.clone()
    neutral[:, 120:139] = 0
    assert not features(neutral).any()
    for col in (0, 1, 2, 3, 13, 57, 113, 114, 115):
        crisis = obs.clone()
        crisis[:, col] = .1 if col < 4 else 1
        assert not features(crisis).any()
    adapter.private[4][2, 0] = 100
    adapter.private[4][2, 7] = 100
    shift = correction(features(obs), adapter.weights([9,4]))
    assert shift.abs().max() <= LIMIT and not shift[0].any() and shift[1, 0] > 0
    adapter.step(actor, obs, prior, 1, [1,0])
    assert adapter.buffer["base"][1,:,7].isneginf().all()
    assert (adapter.buffer["verb"][1] < 2).all()


def test_sleep(mode, contradictory=False):
    actor = RecurrentPolicy(width=LIFE_WIDTH).eval()
    frozen = deepcopy(actor.state_dict())
    adapter = EmotionalPolicy(mode)
    adapter.begin(128, [7,11])
    # Artificial history with a positive outcome every twelfth step after choosing verb 1.
    # The critic is held constant and the final quarter may reverse the relationship.
    data = adapter.buffer
    data["x"][:120,0,0] = 1
    data["awake"][:120,0] = True
    data["base"][:120,0,2:] = -torch.inf
    data["old"][:120,0] = -torch.log(torch.tensor(2.))
    for t in range(120):
        data["verb"][t,0] = (t%12 < 6) ^ (contradictory and t >= 90)
        data["reward"][t,0] = .2 if t%12 == 5 else 0
    asleep = observations(2)
    asleep[:,13] = 1
    actor_state = actor.initial_state(2)
    adapter.step(actor, asleep, actor_state, 120, [1,0])
    assert adapter.attempts == 0
    asleep[1,115] = 1
    with torch.no_grad():
        adapter.step(actor, asleep, actor_state, 121, [1,0])
        adapter.step(actor, asleep, actor_state, 122, [1,0])
    assert adapter.attempts == 1 and adapter.accepted == int(not contradictory)
    if not contradictory:
        assert adapter.shared[0,1] > adapter.shared[0,0]
    else:
        assert not adapter.shared.any()
    if adapter.personal:
        assert not adapter.private[11].any()
        assert bool(adapter.private[7].any()) == (not contradictory)
    else:
        assert not adapter.private
    assert all(torch.equal(frozen[k],v) for k,v in actor.state_dict().items())
    done = torch.zeros(128,2,dtype=torch.bool)
    done[122,1] = True
    adapter.finish(done)
    assert 11 not in adapter.history and 11 not in adapter.private
    saved = deepcopy(adapter.save())
    restored = EmotionalPolicy(mode, saved)
    restored.begin(20,[33,7])
    if adapter.personal:
        assert not restored.private[33].any()
        assert torch.equal(restored.private[7],adapter.private[7])
    assert restored.asleep[7] and 33 not in restored.history


def test_no_training_at_death():
    adapter = EmotionalPolicy("personal")
    adapter.begin(120,[7])
    adapter.buffer["awake"].fill_(True)
    adapter.buffer["x"].fill_(1)
    done = torch.zeros(120,1,dtype=torch.bool)
    done[-1] = True
    assert adapter.finish(done)["emotion_trials"] == 0
    assert not adapter.history and not adapter.private


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.manual_seed(42)
    test_baseline()
    for mode in ("shared","personal","stable","balanced","adaptive"):
        test_sleep(mode)
        test_sleep(mode, True)
    test_no_training_at_death()
    print("Emotional policy checks OK")
"""No initial escape rule, no updates on death, strict control of the sleep boundary."""
from copy import deepcopy

import torch

from check_emotions import observations
from emotional_policy import EmotionalPolicy
from ppo import LIFE_WIDTH, RecurrentPolicy
from threat_learning import ThreatLearning


def experience(motor, sign):
    # Identical local cues and alternating random deviations. Reverse the outcomes
    # in the second condition. No direction should be preferred a priori.
    for t in range(0, 40, 2):
        direction = 1 if t % 4 == 0 else -1
        motor.rows[t, 0, 0] = direction
        motor.rows[t, 0, 3] = 1
        motor.rows[t, 0, 7] = .5
        motor.rows[t+1, 0, 7] = .5 - sign * direction * .3
    motor.rows[:,:,8] = 1


def check_response():
    obs = observations(4)
    obs[:,27] = 1
    obs[:2,39] = 1
    obs[0,22], obs[1,22], obs[2,42] = .1, -.1, 1
    logits = torch.zeros(4,24)
    logits[:,1] = -torch.inf
    for sign in (-1, 1):
        m = ThreatLearning()
        m.begin(40, [9])
        experience(m, sign)
        assert not m.adjust(obs, logits)[1].any()
        m.consolidate(40, 0)
        new, shift, *_ = m.adjust(obs, logits)
        assert (new[:,1] == -torch.inf).all()
        assert sign*shift[0,0] > 0 and torch.equal(shift[1], -shift[0])
        assert sign*shift[2,1] > 0 and not shift[3].any()
        assert m.updates == 1 and m.samples == 20
        m.consolidate(40, 0)
        assert m.updates == 1


def check_sleep():
    actor = RecurrentPolicy(width=LIFE_WIDTH).eval()
    adapter = EmotionalPolicy("adaptive")
    adapter.begin(42, [42, 3])
    experience(adapter.motor, -1)
    # Swap the order in the decision batch. Only slot zero enters deep sleep.
    obs = observations(2)
    obs[1,13] = obs[1,115] = 1
    for t in [40,41]:
        adapter.step(actor, obs, actor.initial_state(2), t, [1,0])
    done = torch.zeros(42,2,dtype=torch.bool)
    done[-1,1] = True
    stats = adapter.finish(done)
    assert stats["threat_updates"] == 1 and stats["threat_direction"] < 0
    restored = EmotionalPolicy("adaptive", deepcopy(adapter.save()))
    assert set(restored.motor.pending) == {42}
    assert torch.equal(restored.motor.coefficients, adapter.motor.coefficients)
    restored.begin(1,[42])
    restored.step(actor, obs[1:], actor.initial_state(1), 0, [0])
    assert restored.motor.updates == 0
    dead = EmotionalPolicy("adaptive")
    dead.begin(40, [2])
    experience(dead.motor, -1)
    dead.finish(torch.ones(40,1,dtype=torch.bool))
    assert not dead.motor.pending and not dead.motor.coefficients.any()


if __name__ == "__main__":
    torch.set_num_threads(1)
    check_response()
    check_sleep()
    print("Threat checks OK")
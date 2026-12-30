"""Tests déterministes LeWM sans Unity. Les données synthétiques ne sont pas un test de performance."""
import torch

from anticipation import Anticipation
from experience import Trace
from lewm import LeWM, HORIZON, NAMES, sigreg, windows
from ppo import LIFE_WIDTH


def inputs(n):
    return torch.zeros(n, LIFE_WIDTH), torch.zeros(n, 64), torch.arange(n), torch.ones(n, 2)


def test_lives():
    t = Trace()
    t.begin(12, [12, 45, 99])
    for step in range(12):
        obs, hist, act, raw = inputs(3)
        obs[:, 0] = torch.tensor([1, 2, 3]) * step
        t.record(step, [1, 2, 0], obs, hist, act, raw)
    live = torch.ones(12, 3, dtype=torch.bool)
    done = torch.zeros_like(live)
    live[5:, 1] = False
    done[4, 1] = True
    done[6, 2] = True  # même en cas de réutilisation immédiate, aucune fenêtre ne doit traverser ce décès
    t.finish(live, done)
    x, action, delta = windows(t.tensors())
    assert len(x) == 9
    assert (delta[:, 0] == 15).sum() == 7 and (delta[:, 0] == 10).sum() == 2
    assert not action[action[:, 0, 2] > 0, :, 24:].any()
    assert x.shape[-1] == LIFE_WIDTH + 64
    net = LeWM()
    loss, parts = net.loss(x, action, delta)
    loss.backward()
    assert parts.isfinite().all()
    for module in (net.encoder, net.dynamics, net.readout):
        assert all(w.grad is not None and w.grad.isfinite().all() for w in module.parameters())
    assert sigreg(torch.randn(512, 32)) < sigreg(torch.zeros(512, 32))


def test_feedback():
    model = LeWM()
    for weight in model.parameters():
        weight.data.zero_()
    model.readout[-1].bias.data[NAMES.index("valence")] = .25
    model.readout[-1].bias.data[NAMES.index("alarm")] = .8
    calibration = {key:dict(skill=.8, mae=0.) for key in NAMES}
    calibration["alarm"]["skill"] = -.1
    source = dict(format="EidosLeWM1", model=model.state_dict(), validation=dict(targets=calibration))
    rng = torch.get_rng_state()
    m = Anticipation(source)
    m.begin(10, [2, 7])
    for t in range(10):
        signal = m.record(t, [0, 1], *inputs(2))
        assert not signal[:, 0].any()
        assert (signal[:, 1] == .25).all()
        assert (signal[:, 3] == (0. if t < HORIZON else -.25)).all()
    live = torch.ones(10, 2, dtype=torch.bool)
    done = torch.zeros_like(live)
    done[-1, 0] = True
    m.finish(live, done)
    assert m.metrics()["forecasts"] == 10
    assert set(m.pending) == {7}
    restored = Anticipation(m.save())
    restored.begin(10, [7, 9])
    signal = restored.record(0, [0, 1], *inputs(2))
    assert signal[0, 3] == -.25 and signal[1, 3] == 0
    shadow = Anticipation(source, shadow=True)
    shadow.begin(10, [1, 2])
    assert not shadow.record(0, [0, 1], *inputs(2)).any()
    assert shadow.signals[0, 0, 1] == .25
    assert torch.equal(rng, torch.get_rng_state())


def test_sleep(stable=False):
    source = dict(format="EidosLeWM1", model=LeWM().state_dict(),
                  validation=dict(targets={key: dict(skill=0., mae=0.) for key in NAMES}))
    m = Anticipation(source, adapt=True, stable=stable)
    m.begin(80, [4, 8])
    for t in range(80):
        m.record(t, [0, 1], *inputs(2))
    dead = torch.zeros(80, 2, dtype=torch.bool)
    dead[-1, 0] = True
    m.finish(torch.ones_like(dead), dead)
    assert set(m.replay) == {8} and m.attempts == 0
    restored = Anticipation(m.save(), adapt=True, stable=stable)
    restored.begin(65, [8, 9])
    rng = torch.get_rng_state()
    for t in range(65):
        obs, *rest = inputs(2)
        obs[:, 0] = t/65
        if t >= 50:
            obs[:, 13] = 1
            obs[:, 115 if t >= 55 else 114] = 1
        restored.record(t, [0, 1], obs, *rest)
        assert restored.trials == int(t >= 55)
    assert torch.equal(rng, torch.get_rng_state())
    assert restored.start == [55, 0]
    assert all(torch.equal(a, b) for a,b in zip(m.net.encoder.parameters(), restored.net.encoder.parameters()))


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.manual_seed(42)
    test_lives()
    test_feedback()
    test_sleep()
    test_sleep(stable=True)
    print("LeWM checks OK")
"""Tests de la politique et du pont réel avec --unity."""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
import os
import json
from train import dashboard
from memory import NightMemory
import numpy as np
from types import SimpleNamespace
import torch

from ppo import Policy, gae, WIDTH
from rollout import ROOT, Simulator, collect, align


def test_math():
    rewards = torch.tensor([[1., 1.], [2., 0.]])
    done = torch.tensor([[False, True], [False, False]])
    live = torch.tensor([[True, True], [True, False]])
    _, returns = gae(rewards, torch.ones_like(rewards), done, live, torch.tensor([4., 9.]), .5, 1)
    torch.testing.assert_close(returns[live], torch.tensor([3., 1., 4.]))
    class Steps:
        def __init__(self, ids, rewards):
            self.agent_id, self.reward = torch.tensor(ids), rewards

        def __len__(self):
            return len(self.reward)
    reward, ended = align([11, 6, 8], Steps([8, 11], [3., 4.]), Steps([6], [-2.]))
    assert reward.tolist() == [4., -2., 3.] and ended.tolist() == [False, True, False]
    reward, ended = align([6], Steps([15], [0.]), Steps([6], [-2.]))
    assert ended.all() and reward.item() == -2
    reward, ended = align([6], Steps([6, 8], [0., 0.]), Steps([6], [-3.]))
    assert ended.all() and reward.item() == -3
    for new, end in [(Steps([6, 8], [0., 0.]), Steps([6], [-2.])),
                     (Steps([8], [0.]), Steps([], []))]:
        try:
            align([6, 8], new, end)
        except RuntimeError:
            continue
        raise AssertionError("Une transition ambiguë aurait dû être refusée")
    model = Policy()
    obs = torch.zeros(64, WIDTH)
    obs[:32, 87] = 1
    obs[32:, 87 + 3] = 1
    verb, raw, lp, _, _ = model(obs)
    assert (verb[:32] == 0).all() and (verb[32:] == 3).all()
    raw[32:] = 20.
    torch.testing.assert_close(model(obs, verb, raw)[2], lp)


def test_files():
    cfg = SimpleNamespace(run="test", scenario="Eden", learners=16, population=16, device="cpu",
                          updates=1, train_days=2, eval_days=2, eval_maps=1)
    with tempfile.TemporaryDirectory(dir=ROOT / "tmp" if (ROOT / "tmp").exists() else None) as path:
        root = Path(path)
        original = os.replace
        fails = [2]

        def locked(src, dst):
            if dst.name == "metrics.js" and fails[0]:
                fails[0] -= 1
                raise PermissionError("test de verrouillage")
            original(src, dst)

        with patch("train.os.replace", locked), patch("train.time.sleep"):
            dashboard(root, cfg, [], "1")
            assert fails[0] == 0
            fails[0] = 7
            dashboard(root, cfg, [], "2")
            assert json.loads((root / "metrics.json").read_text())["status"] == "2"
            dashboard(root, cfg, [], "3")
        assert not list(root.glob("*.tmp"))
        assert json.loads((root / "metrics.js").read_text()[7:-1])["status"] == "3"
        mem = NightMemory(root / "test")
        class Step:
            def __init__(self, val):
                self.agent_id = np.array([3])
                self.obs = [np.zeros((1, 126))]
                self.reward = np.array([val])

            def __len__(self):
                return 1
        action = SimpleNamespace(continuous=np.zeros((1, 2)), discrete=np.zeros((1, 1)))
        mem.append(Step(1), action, Step(0), Step(-2))
        assert len(mem.chunks) == 1 and mem.tick == 0 and mem.chunks[0]["done"].all()
        mem.append(Step(0), action, Step(1), [])
        assert mem.chunks[1]["life"][0] != mem.chunks[0]["life"][0]


def test_unity():
    cfg = SimpleNamespace(learners=16, population=16, seed=88, worker=14, show=False,
                          scenario="Eden", gamma=.99446, lam=.97)
    (ROOT / "runs").mkdir(exist_ok=True)
    torch.manual_seed(42)
    sim = Simulator(cfg, ROOT / "runs")
    try:
        model = Policy()
        a = sim.reset(34).obs[0].copy()
        b = sim.reset(35).obs[0].copy()
        c = sim.reset(34).obs[0].copy()
        assert a.shape == (16, 126) and a[:, [90, 91]].all()
        assert (a[:, 10] == 0).all() and (a[:, 120:] == 0).all()
        assert not (a == b).all() and (a == c).all()
        batch, metrics = collect(sim, model, 34, 1200, cfg)
        print(metrics)
        assert torch.isfinite(batch["adv"]).all() and batch["obs"].shape[1] == WIDTH
        assert 0 <= metrics["deep"] <= metrics["sleep"] <= 1

        class Immobile:
            def __call__(self, x):
                zeros = torch.zeros(len(x))
                return zeros.long(), torch.zeros(len(x), 2), zeros, zeros, zeros

            def value(self, x):
                return torch.zeros(len(x))

        idle, result = collect(sim, Immobile(), 34, 1200, cfg)
        assert result["survival"] == 0 and result["life"] < 600
        assert result["meals"] == result["drinks"] == result["waste"] == 0
        assert (idle["target"] < -1).sum() >= 16
        print("Extinction contrôlée", result)
        assert (sim.reset(34).obs[0] == a).all()
    finally:
        sim.close()


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.manual_seed(42)
    test_math()
    test_files()
    if "--unity" in sys.argv:
        test_unity()
    print("PPO checks OK")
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

from ppo import Policy, gae, WIDTH, make_policy, optimize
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


def test_gru():
    # Deux identités, réordonnées en cours de vie. La seconde meurt au troisième pas.
    class Steps:
        def __init__(self, ids):
            self.agent_id = np.asarray(ids, dtype=np.int64)
            self.reward = np.zeros(len(ids))
            x = np.zeros((len(ids), WIDTH + 6), dtype=np.float32)
            x[:, 0] = self.agent_id / 10
            x[:, 87:92] = 1
            self.obs = [x]

        def __len__(self):
            return len(self.agent_id)

    class World:
        legacy = False

        def reset(self, seed):
            self.t = 0
            return Steps([3, 8])

        def step(self, verb, raw):
            self.t += 1
            ids = [8, 3] if self.t < 3 else [3]
            return Steps(ids), Steps([8] if self.t == 3 else [])

    mlp = Policy()
    model = make_policy("gru", weights=mlp.state_dict())
    x = torch.from_numpy(Steps([3, 8]).obs[0][:, :WIDTH])
    out, _ = model.step(x, model.initial_state(2))
    original = mlp(x, out[0], out[1])
    for a, b in zip(out, original):
        torch.testing.assert_close(a, b)
    # Rendre les sorties sensibles à la mémoire avant de tester le rejeu.
    torch.nn.init.normal_(model.actor_delta.weight, std=.1)
    torch.nn.init.normal_(model.critic_delta.weight, std=.1)
    cfg = SimpleNamespace(seq_len=2, gamma=.9, lam=1., batch_size=6, epochs=2,
                          entropy=.005, target_kl=.015, clip=.2)
    batch, metrics = collect(World(), model, 1, 5, cfg)
    valid = batch["valid"]
    assert valid.sum() == metrics["transitions"] == 8
    assert valid.sum(1).tolist() == [2, 2, 2, 1, 1]
    assert not batch["state"][:2].any()
    _, _, state = model.encode(x[:, None].expand(-1, 2, -1), model.initial_state(2))
    torch.testing.assert_close(batch["state"][2:4], state)
    _, value, _ = model.encode(x[:1, None].expand(-1, 6, -1), model.initial_state(1))
    torch.testing.assert_close(batch["target"][-1, 0], .9 * value[0, 5])
    torch.testing.assert_close(batch["target"][3, 0], torch.tensor(0.))
    _, _, logp, _, values = model(batch["obs"], batch["state"], valid, batch["verb"], batch["raw"])
    torch.testing.assert_close(logp, batch["logp"][valid])
    torch.testing.assert_close(values, batch["value"][valid])
    batch["adv"][~valid] = float("nan")
    batch["target"][~valid] = float("nan")
    before = [r.weight_hh_l0.detach().clone() for r in (model.actor_gru, model.critic_gru)]
    result = optimize(model, torch.optim.Adam(model.parameters(), lr=.0003), batch, cfg)
    assert np.isfinite(result["kl"])
    for initial, r in zip(before, (model.actor_gru, model.critic_gru)):
        assert not torch.equal(initial, r.weight_hh_l0)
    # Une nouvelle carte réutilise les mêmes identifiants, jamais les mémoires.
    fresh, _ = collect(World(), model, 2, 1, cfg)
    assert not fresh["state"].any()
    torch.testing.assert_close(make_policy("gru", weights=model.state_dict()).value(x, state),
                               model.value(x, state))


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
    test_gru()
    test_files()
    if "--unity" in sys.argv:
        test_unity()
    print("PPO checks OK")
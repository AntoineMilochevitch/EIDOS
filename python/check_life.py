"""Contrôles des affects, de la transmission des mémoires et du monde persistant."""
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import torch

from life import transfer, validate
from ppo import LIFE_WIDTH, WIDTH, RecurrentPolicy
from rollout import DAY, ROOT, Simulator, collect


def test_transfer():
    base = RecurrentPolicy()
    agent = RecurrentPolicy(width=LIFE_WIDTH)
    transfer(agent, {"version": 3, "model": base.state_dict()})
    x = torch.zeros(4, LIFE_WIDTH)
    x[:, 87:92] = 1
    state = base.initial_state(4)
    torch.manual_seed(3)
    a, ha = base.step(x[:, :WIDTH], state)
    torch.manual_seed(3)
    b, hb = agent.step(x, state)
    torch.testing.assert_close(ha, hb)
    for left, right in zip(a, b):
        torch.testing.assert_close(left, right)
    x[:, 143] = .35
    x[:, 121] = .9
    x[:, 120] = 0
    x[:, 87:92] = 1
    h, v, _ = agent.encode(x[:, None], state)
    tense = agent.actions(x, h[:, 0], v[:, 0], a[0], a[1])
    assert (tense[2] - a[2]).abs().max() > 0
    x[:, 87:92] = 0
    x[:, 90] = 1
    assert (agent.step(x, state)[0][0] == 3).all()


class Still:
    """Contrôleur immobile pour provoquer la fin de vie des seuls individus contrôlés."""
    def initial_state(self, n):
        return torch.zeros(n, 2, 64)

    def step(self, obs, state):
        assert obs.shape[1] == LIFE_WIDTH
        assert not obs[:, WIDTH:].any()
        z = torch.zeros(len(obs))
        return (z.long(), torch.zeros(len(obs), 2), z, z, z), state + 1


def test_profiles():
    from life import profiles
    story = dict(vigilance=.2, exploration=-.2, tolerance=.1, sociability=.03, consolidations=2,
                 episodes=[dict(kind=6, tick=6002, other=3)])
    def person(i, died=0):
        return dict(id=i, alive=died == 0, diedAt=died, fear=.95, curiosity=.12,
                    impulsivity=.3, sociability=.5, story=story)
    world = dict(people=[person(1,6000), person(2,6003), person(3), person(4)])
    data = {3: [.1]*6, 2: [.9]*6}
    result = profiles(world, 2, 2, data)
    assert [r["id"] for r in result] == [2,3]
    assert result[0]["event"] == [6,6002,3] and result[0]["affects"] == data[2]
    assert result[0]["traits"][:2] == [1,0] and not result[0]["alive"] and result[1]["alive"]
    assert abs(result[1]["traits"][2] - .8) < 1e-6
    try:
        profiles(world, 2, 2, {1:data[2], 3:data[3]})
    except ValueError:
        pass
    else:
        raise AssertionError("Une personne décédée la veille a reçu un nouveau profil")


def test_unity():
    cfg = SimpleNamespace(learners=2, population=8, seed=34, worker=29, show=False,
                          scenario="Eden", persistent=True, affect=False)
    with tempfile.TemporaryDirectory(dir=ROOT / "runs" if (ROOT / "runs").exists() else ROOT) as directory:
        path = Path(directory)
        sim = Simulator(cfg, path)
        try:
            memory = {}
            _, metrics = collect(sim, Still(), 34, DAY, cfg, False, memory=memory)
            assert not memory and metrics["survival"] == 0
            end = path / "end.json"
            world = validate(end.read_bytes(), cfg, 1, memory)
            assert world["tick"] == 6000 and world["living"] >= 2
            end.replace(path / "start.json")
            decisions = sim.reset(cfg.seed)
            ids = decisions.obs[0][:, -1].tolist()
            assert ids == [p["id"] for p in world["people"] if p["alive"]][:2]
            assert min(ids) > 2
            # At the next reset force an unfilled slot. No action may reach the retired slot.
            for person in world["people"]:
                if person["id"] != ids[0]:
                    person.update(alive=False, health=0, death=5, diedAt=6000)
            world["living"] = 1
            (path / "start.json").write_text(json.dumps(world), encoding="utf-8")
            decisions = sim.reset(cfg.seed)
            assert len(decisions) == 1
            assert decisions.obs[0][0, -1] == ids[0]
            before = decisions.obs[0][0, 8]
            following, terminal = sim.step(torch.zeros(1, dtype=torch.long), torch.zeros(1, 2))
            assert not len(terminal) and following.obs[0][0, 8] > before
        finally:
            sim.close()


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.manual_seed(42)
    test_transfer()
    test_profiles()
    if "--unity" in sys.argv:
        test_unity()
    print("EidosLife checks OK")
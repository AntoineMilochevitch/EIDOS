"""Trajectoires locales EidosLife1 avec historique GRU antérieur à la décision."""
import argparse
import json
import time
from pathlib import Path
import re
import tempfile

import torch

from ppo import LIFE_WIDTH, RecurrentPolicy
from rollout import DAY, ROOT, Simulator, collect
from train import SCENARIOS, atomic

DATA = ROOT / "runs" / "lewm"


class Trace:
    def begin(self, steps, people):
        shape = (steps, len(people))
        self.obs = torch.zeros(*shape, LIFE_WIDTH)
        self.hidden = torch.zeros(*shape, 64)
        self.action = torch.zeros(*shape, 26)

    def record(self, t, slots, obs, hidden, verb, raw):
        self.obs[t, slots] = obs
        self.hidden[t, slots] = hidden
        self.action[t, slots, verb] = 1.
        self.action[t, slots, 24:] = raw.tanh() * (verb < 2)[:, None]

    def finish(self, live, done):
        self.live, self.done = live, done

    def tensors(self):
        return {key: getattr(self, key) for key in ("obs", "hidden", "action", "live", "done")}


class OutcomeTrace(Trace):
    """Post-action labels including the final observation before death or day end."""
    def begin(self, steps, people):
        super().begin(steps, people)
        self.people = list(people)
        self.outcome = torch.zeros(steps, len(people), 3)

    def record_outcome(self, t, columns, current, terminal, extinct):
        groups = (terminal,) if extinct else (current, terminal)
        for group in groups:
            if len(group):
                slots = [columns[k] for k in group.agent_id.tolist()]
                self.outcome[t, slots] = torch.from_numpy(group.obs[0][:, [69, 1, 2]])

    def tensors(self):
        return dict(super().tensors(), outcome=self.outcome)


def main():
    from life import transfer
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    parser.add_argument("--init", type=Path, required=True)
    parser.add_argument("--worker", type=int, default=27)
    parser.add_argument("--maps", type=int, default=12)
    parser.add_argument("--seed", type=int, default=130000)
    parser.add_argument("--scenarios", choices=SCENARIOS, nargs="+", default=["Normal", "Hunt", "Drought"])
    cfg = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", cfg.run) or not 1 <= cfg.seed <= 16000000 - cfg.maps or cfg.maps < 1:
        parser.error("Nom, nombre de cartes ou graine invalide")
    cfg.learners = cfg.population = 16
    cfg.show, cfg.persistent, cfg.affect = False, True, True
    torch.set_num_threads(1)
    torch.manual_seed(cfg.seed)
    actor = RecurrentPolicy(width=LIFE_WIDTH).eval()
    transfer(actor, torch.load(cfg.init, map_location="cpu", weights_only=True))
    folder = DATA / cfg.run
    folder.mkdir(parents=True, exist_ok=False)
    atomic(folder / "actor.pt", lambda p: torch.save(actor.state_dict(), p))
    # Every reset starts a fresh map. No start.json is imported during collection.
    for offset, scenario in enumerate(cfg.scenarios):
        cfg.scenario = scenario
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            sim = Simulator(cfg, Path(temp))
            try:
                for i in range(offset, cfg.maps, len(cfg.scenarios)):
                    seed = cfg.seed + i
                    torch.manual_seed(seed)
                    trace = OutcomeTrace()
                    _, stats = collect(sim, actor, seed, DAY, cfg, False, memory={}, mind=trace)
                    row = dict(seed=seed, scenario=scenario, **trace.tensors())
                    # Only labels, never made available to the policy.
                    end = Path(temp)/"end.json"
                    deadline = time.monotonic()+5
                    while True:
                        try:
                            world = json.loads(end.read_bytes())
                            break
                        except (OSError, json.JSONDecodeError):
                            if time.monotonic() > deadline:
                                raise
                            time.sleep(.025)
                    if world["seed"] != seed or (world["living"] and world["tick"] != DAY*10):
                        raise ValueError(f"{seed} attendu, reçu {world['seed']} au tick {world['tick']}")
                    end.rename(Path(temp)/f"end-{seed}.json")
                    persons = {p["id"]:p for p in world["people"]}
                    for key in ("death","bites"):
                        row["deaths" if key=="death" else key] = torch.tensor([persons[i][key] for i in trace.people])
                    if not torch.equal(row["deaths"]>0, trace.done.any(0)):
                        raise ValueError("Terminaisons et causes de décès incohérentes")
                    atomic(folder / f"map-{seed}.pt", lambda p: torch.save(row, p))
                    print(scenario, seed, stats["transitions"], flush=True)
            finally:
                sim.close()


if __name__ == "__main__":
    main()
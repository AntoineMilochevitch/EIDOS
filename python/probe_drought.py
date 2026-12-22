"""Mesure appariée de la préparation au premier assèchement, sans entraînement."""
import argparse
import json

import torch

from ppo import Policy
from rollout import DAY, ROOT, Simulator, collect


class Probe:
    def __init__(self, actor, hide):
        self.actor = actor
        self.hide = hide
        self.at_onset = None

    def observe(self, obs):
        if self.hide:
            obs = obs.clone()
            obs[:, 118] = obs[:, 119]  # Seul le préavis disparaît, le climat reste identique.
        return obs

    def __call__(self, obs):
        if self.at_onset is None and obs[0, 119] > .5:
            self.at_onset = dict(alive=len(obs), stocked=int((obs[:, 65] > 0).sum()),
                                 hydration=obs[:, 1].mean().item())
        return self.actor(self.observe(obs))

    def value(self, obs):
        return self.actor.value(self.observe(obs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    parser.add_argument("--maps", type=int, default=4)
    parser.add_argument("--worker", type=int, default=41)
    parser.add_argument("--seed", type=int, default=12000000)
    cfg = parser.parse_args()
    if cfg.maps < 1 or not 1 <= cfg.seed <= 2**24 - cfg.maps:
        parser.error("Nombre de cartes ou graine hors limites")
    folder = ROOT / "runs/ppo" / cfg.run
    saved = torch.load(folder / "best.pt", map_location="cpu", weights_only=True)
    if saved["version"] != 2:
        parser.error("Ce test demande un modèle EidosPPO2")
    cfg.scenario, cfg.learners, cfg.population, cfg.show = "Drought", 16, 16, False
    torch.set_num_threads(1)
    actor = Policy().eval()
    actor.load_state_dict(saved["model"])
    rows = []
    sim = Simulator(cfg, folder)
    try:
        for seed in range(cfg.seed, cfg.seed + cfg.maps):
            for hide in (False, True):
                torch.manual_seed(seed)
                probe = Probe(actor, hide)
                _, stats = collect(sim, probe, seed, DAY, cfg, False)
                rows.append(dict(seed=seed, warning=not hide, onset=probe.at_onset,
                                 survivors=round(cfg.learners * stats["survival"])))
    finally:
        sim.close()
    report = json.dumps(dict(run=cfg.run, update=saved["update"], agents=cfg.learners,
                             scenario=cfg.scenario, days=1, rows=rows), indent=2)
    (folder / "drought.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
"""Comparer plusieurs expériences de cinq jours sur les mêmes situations de référence."""
import argparse
import json
from itertools import combinations
from pathlib import Path

import torch

from emotional_policy import correction, features
from ppo import LIFE_WIDTH, RecurrentPolicy
from probe_emotions import contexts, ROOT
from probe_stability import load, overview


@torch.no_grad()
def report(folders, maps):
    context = contexts(maps)
    obs = context[:, :LIFE_WIDTH]
    x = features(obs, stable=True)
    reference = None
    results = []
    for folder in folders:
        data = load(folder / "day5.pt")
        cfg = data["settings"]
        if len(data["history"]) != 5 or cfg["emotion_policy"] not in ("balanced","adaptive","stable"):
            raise ValueError(f"{folder} ne correspond pas au protocole à J5.")
        if cfg["population"] != cfg["learners"]:
            raise ValueError("Le taux de morsures requiert un groupe entièrement contrôlé.")
        if reference is None:
            reference = data["model"]
            actor = RecurrentPolicy(width=LIFE_WIDTH).eval()
            actor.load_state_dict(reference)
            state = actor.initial_state(len(obs))
            state[:,0] = context[:,LIFE_WIDTH:]
            base = actor.verb_logits(obs, actor.encode(obs[:,None], state)[0][:,0])
        if any(not torch.equal(v, data["model"][k]) for k,v in reference.items()):
            raise ValueError("Politique de départ différente")
        rows = [r["train"] for r in data["history"]]
        summary = overview(data)
        em = data["emotions"]
        # Compare individual preferences, with the shared motor correction switched off.
        verbs = [(base + correction(x, em["shared"] + em["private"][p])).argmax(-1)
                 for p in sorted(data["memory"])]
        pairs = [(a != b).float().mean().item() for a,b in combinations(verbs,2)]
        results.append(dict(run=folder.name, settings=cfg, **summary,
                            pair_disagreement=sum(pairs)/len(pairs) if pairs else None,
                            bites=rows[-1].get("bites"), bites_asleep=rows[-1].get("bites_asleep"),
                            direction=rows[-1].get("threat_direction"),
                            samples=sum(r.get("threat_samples",0) for r in rows),
                            mood=[r["mood"] for r in rows]))
    return dict(contexts=len(context), sessions=results, by_mode=aggregate(results))


def aggregate(rows):
    groups = {}
    for row in rows:
        mode = row["settings"]["emotion_policy"]
        groups.setdefault(mode, []).append(row)
    result = {}
    for mode, group in groups.items():
        seconds = sum(r["totals"]["transitions"] for r in group)
        bites = None if any(r["bites"] is None for r in group) else sum(r["bites"] for r in group)
        pairs = [r["pair_disagreement"] for r in group if r["pair_disagreement"] is not None]
        mood = [v for r in group for v in r["mood"] if v is not None]
        result[mode] = dict(
            worlds=len(group), seconds=seconds, bites=bites,
            bites_per_1000=None if bites is None else 1000*bites/seconds,
            population={k:sum(r["population"][k] for r in group) for k in group[0]["population"]},
            mean_pair_disagreement=sum(pairs)/len(pairs) if pairs else None,
            mean_evening_mood=sum(mood)/len(mood) if mood else None,
            **{k:sum(r[k]*r["totals"]["transitions"] for r in group)/seconds
               for k in ("critical", "stress", "valence")})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--maps", type=Path, default=ROOT / "runs/lewm/test_affects")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(2)
    result = report(args.folders, args.maps)
    if args.output:
        args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print("session | vivants | morsures | morts attaque/soif/faim | critique | valence | désaccord")
    for row in result["sessions"]:
        p = row["population"]
        print(row["run"], p["alive"], row["bites"], (p["attack"],p["thirst"],p["hunger"]),
              round(row["critical"],4), round(row["valence"],4), row["pair_disagreement"])
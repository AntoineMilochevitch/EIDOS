"""Comparer les préférences des mêmes individus à deux âges, à situation identique."""
import argparse
import json
from itertools import combinations
from pathlib import Path

import torch
from torch.nn.functional import normalize

from emotional_policy import correction, features
from lewm import LeWM, windows, evaluate
from ppo import LIFE_WIDTH, RecurrentPolicy
from probe_emotions import contexts, ROOT


def load(path):
    return torch.load(path, map_location="cpu", weights_only=True)


def history(saved):
    return [{k:v for k,v in row.items() if k != "speed"} for row in saved["history"]]


def overview(saved):
    rows = [day["train"] for day in saved["history"]]
    world = json.loads(saved["world"])
    def mean(key, weight):
        pairs = [(r[key], r[weight]) for r in rows if r.get(key) is not None and r[weight]]
        if pairs:
            return sum(x*w for x,w in pairs)/sum(w for _,w in pairs)
    causes = ["alive", "thirst", "hunger", "attack", "disease", "age"]
    counts = {name:sum(p["death"] == i for p in world["people"]) for i,name in enumerate(causes)}
    totals = {k:sum(r[k] for r in rows) for k in (
        "transitions", "emotion_updates", "emotion_trials", "adapted", "consolidations",
        "policy_replayed", "policy_checks", "policy_rejected", "world_replayed",
        "world_checks", "world_rejected") if k in rows[0]}
    return dict(days=len(rows), population=counts, totals=totals,
                decision_change=mean("emotion_changes", "emotion_choices"),
                sleep_change=mean("sleep_change", "emotion_updates"),
                **{k:mean(k, "transitions") for k in (
                    "critical", "stress", "valence", "thirst_critical", "hunger_critical")})


@torch.no_grad()
def compare(early, late, maps):
    n = len(early["history"])
    if n >= len(late["history"]) or history(early) != history(late)[:n]:
        raise ValueError("Il faut deux dates distinctes de la même trajectoire.")
    mode = late["settings"]["emotion_policy"]
    if mode not in ("personal", "stable", "balanced", "adaptive") or early["settings"] != late["settings"]:
        raise ValueError("Utiliser une même politique personnelle pour les deux dates.")
    if any(not torch.equal(v, late["model"][k]) for k,v in early["model"].items()):
        raise ValueError("La politique de référence a changé.")
    people = sorted(set(early["memory"]) & set(late["memory"]))
    if len(people) < 2:
        raise ValueError("Il faut au moins deux survivants communs pour comparer les préférences.")
    context = contexts(maps)
    actor = RecurrentPolicy(width=LIFE_WIDTH).eval()
    actor.load_state_dict(late["model"])
    obs = context[:, :LIFE_WIDTH]
    state = actor.initial_state(len(obs))
    state[:, 0] = context[:, LIFE_WIDTH:]
    base = actor.verb_logits(obs, actor.encode(obs[:, None], state)[0][:, 0])
    # Keep the sensory-motor adjustment disabled on both dates. This probe isolates
    # personal verb preferences from shared changes in the response to danger.
    x = features(obs, mode != "personal")
    data = None
    if "mind" in late:
        data = tuple(torch.cat(g) for g in zip(*(windows(load(p)) for p in sorted(maps.glob("map-*.pt")))))

    def analyse(saved):
        em = saved["emotions"]
        probs = torch.stack([(base + correction(x, em["shared"] + em["private"][i])).softmax(-1)
                             for i in people])
        a,b = torch.tensor(list(combinations(range(len(people)), 2))).T
        verbs = probs.argmax(-1)
        result = overview(saved)
        result["pair_disagreement"] = (verbs[a] != verbs[b]).float().mean().item()
        result["pair_tv"] = .5*(probs[a] - probs[b]).abs().sum(-1).mean().item()
        if data is not None:
            net = LeWM().eval()
            net.load_state_dict(saved["mind"]["model"])
            r = evaluate(net, data)
            result["lewm"] = dict(count=r["count"], score=r["score"],
                                  skill={k:r["targets"][k]["skill"] for k in ("water","valence","alarm")})
        centered = (probs - probs.mean(0)).flatten(1)
        return result, normalize(centered)

    first, u = analyse(early)
    last, v = analyse(late)
    similarity = u @ v.T
    other = ~torch.eye(len(people), dtype=torch.bool)
    unique = similarity.diag() > similarity.masked_fill(~other, -torch.inf).amax(1) + 1e-6
    return dict(mode=mode, people=people, contexts=len(obs), early=first, late=last,
                self_similarity=similarity.diag().mean().item(),
                others_similarity=similarity[other].mean().item(),
                unique_matches=[p for p,ok in zip(people,unique) if ok],
                chance_fraction=1/len(people), similarity=similarity.tolist())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--early", type=Path, help="Par défaut, day5.pt dans le même dossier")
    parser.add_argument("--maps", type=Path, default=ROOT / "runs/lewm/test_affects")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.manual_seed(123)
    report = compare(load(args.early or args.checkpoint.with_name("day5.pt")), load(args.checkpoint), args.maps)
    result = json.dumps(report, indent=2, allow_nan=False)
    if args.output:
        args.output.write_text(result+"\n", encoding="utf-8")
    print(result)
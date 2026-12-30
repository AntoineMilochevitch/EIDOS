"""Comparer les distributions d'actions sur des observations et des états GRU identiques."""
import argparse
import json
from pathlib import Path

import torch

from emotional_policy import EmotionalPolicy, correction, distance, features
from lewm import windows
from ppo import LIFE_WIDTH, RecurrentPolicy

ROOT = Path(__file__).resolve().parents[1]


def measure(a, b):
    return dict(tv=distance(a, b).mean().item(),
                changed=(a.argmax(-1) != b.argmax(-1)).float().mean().item())


def contexts(folder, count=1000):
    generator = torch.Generator().manual_seed(123)
    chunks = []
    for path in sorted(folder.glob("map-*.pt")):
        x = windows(torch.load(path, map_location="cpu", weights_only=True))[0][:, 0]
        pool = x[(x[:, [13, 57, 113]] < .5).all(-1)]
        chunks.append(pool[torch.randperm(len(pool), generator=generator)[:count]])
    if not chunks or not sum(map(len, chunks)):
        raise ValueError("Aucune situation de veille dans les cartes de référence")
    return torch.cat(chunks)


@torch.no_grad()
def probe(saved, context):
    actor = RecurrentPolicy(width=LIFE_WIDTH).eval()
    actor.load_state_dict(saved["model"])
    adapter = EmotionalPolicy(saved["settings"]["emotion_policy"], saved["emotions"])
    obs = context[:, :LIFE_WIDTH]
    state = actor.initial_state(len(obs))
    state[:, 0] = context[:, LIFE_WIDTH:]
    h = actor.encode(obs[:, None], state)[0][:, 0]
    base = actor.verb_logits(obs, h)
    if adapter.motor:
        base = adapter.motor.adjust(obs, base)[0]
    x = features(obs, adapter.stable)
    shared = base + correction(x, adapter.shared)
    # Keep body, traits, history and reference policy fixed. Only the emotional inputs
    # to the residual are swapped, not the pre-existing temperature adjustment.
    shuffled = obs.clone()
    shuffled[:, 120:139] = obs[torch.randperm(len(obs), generator=torch.Generator().manual_seed(42)), 120:139]
    alternatives = {"shuffled":features(shuffled, adapter.stable)}
    for name, col in (("trust", 135), ("anger", 122), ("valence", 127), ("care", 123)):
        without = obs.clone()
        without[:, col] = 0
        alternatives["without_"+name] = features(without, adapter.stable)
    people = sorted(saved["memory"])
    if not people:
        raise ValueError("Aucun agent contrôlé survivant dans la sauvegarde")
    rows = []
    for person in people:
        weights = adapter.shared + adapter.private[person] if adapter.personal else adapter.shared
        current = base + correction(x, weights)
        row = dict(total=measure(base, current), private=measure(shared, current))
        for key, alternative in alternatives.items():
            row[key] = measure(current, base + correction(alternative, weights))
        rows.append(row)
    averages = {key: {metric:sum(row[key][metric] for row in rows)/len(rows)
                      for metric in ("tv", "changed")} for key in rows[0]}
    return dict(agents=people, contexts=len(obs), days=len(saved["history"]),
                comparisons=len(people)*len(obs), results=averages)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--maps", type=Path, default=ROOT / "runs/lewm/test_affects")
    args = parser.parse_args()
    torch.set_num_threads(2)
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    if "emotions" not in checkpoint:
        parser.error("Une sauvegarde avec --emotion-policy est nécessaire")
    print(json.dumps(probe(checkpoint, contexts(args.maps)), indent=2, allow_nan=False))
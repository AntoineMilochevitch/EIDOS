"""Entraîner LeWM sur des cartes distinctes de la validation et du test."""
import argparse
import json
from pathlib import Path

import torch

from lewm import LeWM, windows, train_epoch, evaluate
from train import atomic


def load_maps(paths, device):
    parts = [windows(torch.load(p, map_location="cpu", weights_only=True)) for p in paths]
    return tuple(torch.cat(group).to(device) for group in zip(*parts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--extra", type=Path, help="Autres cartes réservées à l'entraînement")
    parser.add_argument("--holdout", type=int, default=3, help="Nombre de cartes par groupe réservé")
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--device", default="cpu", choices=("cpu", "cuda"))
    cfg = parser.parse_args()
    paths = sorted(cfg.folder.glob("map-*.pt"), key=lambda p: int(p.stem.split("-")[1]))
    k = cfg.holdout
    if k < 1 or len(paths) <= 2*k or cfg.epochs < 1:
        parser.error("Il faut au moins une carte par groupe et une époque")
    torch.manual_seed(42)
    torch.set_num_threads(2)
    train_paths = paths[:-2*k]
    if cfg.extra:
        extra = sorted(cfg.extra.glob("map-*.pt"))
        if not extra or {p.stem for p in paths} & {p.stem for p in extra}:
            parser.error("Cartes supplémentaires absentes ou graines dupliquées")
        teacher = torch.load(cfg.folder / "actor.pt", map_location="cpu", weights_only=True)
        other = torch.load(cfg.extra / "actor.pt", map_location="cpu", weights_only=True)
        if not all(torch.equal(value, other[key]) for key, value in teacher.items()):
            parser.error("Les deux collectes doivent utiliser la même GRU")
        train_paths = extra + train_paths
    train = load_maps(train_paths, cfg.device)
    val = load_maps(paths[-2*k:-k], cfg.device)
    model = LeWM().to(cfg.device)
    model.calibrate(train)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001)
    best = float("inf")
    history = []
    dest = cfg.folder / "lewm.pt"
    if dest.exists():
        parser.error("Un modèle existe déjà dans cette expérience")
    actor = torch.load(cfg.folder / "actor.pt", map_location="cpu", weights_only=True)
    for epoch in range(1, cfg.epochs+1):
        losses = train_epoch(model, optimizer, train)
        report = evaluate(model, val)
        history.append(dict(epoch=epoch, losses=losses, validation=report["score"], rank=report["rank"]))
        print(f"Époque {epoch} | score validation {report['score']:.3f} | rang {report['rank']:.1f}", flush=True)
        if report["score"] < best:
            best = report["score"]
            atomic(dest, lambda p: torch.save(dict(format="EidosLeWM1", epoch=epoch, model=model.state_dict(),
                                                    actor=actor, validation=report), p))
    saved = torch.load(dest, map_location=cfg.device, weights_only=True)
    model.load_state_dict(saved["model"])
    test = evaluate(model, load_maps(paths[-k:], cfg.device))
    by_map = {p.stem: evaluate(model, load_maps([p], cfg.device)) for p in paths[-k:]}
    output = dict(train=[p.stem for p in train_paths], train_count=len(train[0]), test_by_map=by_map,
                  validation_maps=[p.stem for p in paths[-2*k:-k]], test_maps=[p.stem for p in paths[-k:]],
                  epoch=saved["epoch"], history=history, validation=saved["validation"], test=test)
    atomic(cfg.folder / "scores.json", lambda p: p.write_text(json.dumps(output, indent=2, allow_nan=False)))
    print("Test", {name: round(row["skill"], 3) if row["skill"] is not None else None
                   for name, row in test["targets"].items()})


if __name__ == "__main__":
    main()
"""Détecter les montées rapides de peur observées cinq secondes après un instant calme."""
import argparse
import json
from pathlib import Path

import torch
from torch import nn
import torch.nn.functional as F

from lewm import LATENT, NAMES, LeWM, evaluate
from train import atomic
from train_lewm import load_maps


class AlarmHead(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(2*LATENT+10, 48), nn.SiLU(), nn.Linear(48, 1))

    @staticmethod
    def features(model, x, action):
        z = model.encode(x)
        # Only the previous GRU context, local cues at t and the chosen action.
        local = x[:, [5, 6, 22, 23, 28, 39, 41, 42, 56, 121]]
        return torch.cat((z, model.advance(z, action)-z, local), -1)

    def forward(self, features):
        return self.net(features).squeeze(-1)


@torch.no_grad()
def examples(model, data):
    x, actions, delta = data
    x = x[:, 0]
    calm = x[:, 121] < .10
    rise = delta[:, NAMES.index("alarm")] >= .15
    detectable = (x[:, 39] > .5) | (x[:, 41:43].abs().sum(1) > 0) | (x[:, 5] < .99)
    return AlarmHead.features(model, x[calm], actions[calm, 0]), rise[calm], detectable[calm]


def counts(alerts, labels):
    hits = int((alerts & labels).sum())
    n, positives = int(alerts.sum()), int(labels.sum())
    return dict(calm=len(labels), rises=positives, alerts=n, hits=hits,
                precision=hits/max(1, n), recall=hits/max(1, positives),
                f1=2*hits/max(1, n+positives))


def select(logits, labels):
    # All choices made on validation. Ignore thresholds based on a handful of alarms.
    values, order = logits.sort(descending=True)
    total = torch.arange(1, len(labels)+1)
    hits = labels[order].long().cumsum(0)
    score = 2*hits / (total + labels.sum()).clamp_min(1)
    score[total < 20] = 0.
    threshold = values[score.argmax()].item()
    return threshold, counts(logits >= threshold, labels)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--extra", type=Path)
    parser.add_argument("--test", type=Path, required=True, help="Nouvelles cartes réservées")
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.manual_seed(42)
    folder = args.folder
    source = torch.load(folder / "lewm.pt", map_location="cpu", weights_only=True)
    spec = json.loads((folder/"scores.json").read_text())
    paths = {p.stem:p for root in (folder, args.extra) if root for p in root.glob("map-*.pt")}
    test_paths = sorted(args.test.glob("map-*.pt"))
    if not test_paths or any(p.stem in paths for p in test_paths):
        parser.error("Fournir des graines de test inédites")
    actor = torch.load(args.test/"actor.pt", map_location="cpu", weights_only=True)
    if not all(torch.equal(v, actor[k]) for k, v in source["actor"].items()):
        parser.error("Le test doit utiliser la même GRU")
    model = LeWM().eval()
    model.load_state_dict(source["model"])
    x, y, _ = examples(model, load_maps([paths[k] for k in spec["train"]], "cpu"))
    val, labels, _ = examples(model, load_maps([paths[k] for k in spec["validation_maps"]], "cpu"))
    if not y.any() or not labels.any():
        parser.error("Aucune montée de peur dans l'un des deux groupes")
    head = AlarmHead()
    opt = torch.optim.AdamW(head.parameters(), lr=.002)
    weight = torch.tensor(min(60., float((~y).sum()/y.sum())))
    best = None
    for epoch in range(1, 13):
        for i in torch.randperm(len(x)).split(1024):
            loss = F.binary_cross_entropy_with_logits(head(x[i]), y[i].float(), pos_weight=weight)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        threshold, metrics = select(head(val).detach(), labels)
        if best is None or metrics["f1"] > best["validation"]["f1"]:
            best = dict(epoch=epoch, threshold=threshold, validation=metrics,
                        model={k:v.detach().clone() for k,v in head.state_dict().items()})
    head.load_state_dict(best["model"])
    # Diagnostic only, never feedback into the agent.
    best["gain"] = 0.
    test = load_maps(test_paths, "cpu")
    xt, yt, cue = examples(model, test)
    alerts = head(xt).detach() >= best["threshold"]
    result = dict(test_maps=[p.stem for p in test_paths], validation=best["validation"], epoch=best["epoch"],
                  gain=best["gain"], test=counts(alerts, yt), no_cue=counts(alerts[~cue], yt[~cue]),
                  current_cue=counts(cue, yt), predictions=evaluate(model, test))
    atomic(folder/"lewm-alert.pt", lambda p: torch.save(dict(source, warning=best), p))
    atomic(folder/"warning.json", lambda p: p.write_text(json.dumps(result, indent=2, allow_nan=False)))
    print({k:v for k,v in result.items() if k != "predictions"})


if __name__ == "__main__":
    main()
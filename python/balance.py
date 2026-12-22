"""Contrôler et résumer les rapports produits par le banc Unity."""
import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean

CAUSES = ("thirst", "hunger", "attack", "disease", "age")


def load_report(path):
    plan = json.loads(path.with_suffix(".json").read_text(encoding="utf-8-sig"))
    seeds = set(range(plan["firstSeed"], plan["firstSeed"] + plan["seeds"]))
    days = set(range(1, plan["days"] + 1))
    by_run = defaultdict(dict)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for i, row in enumerate(csv.DictReader(stream), 2):
            name = row.pop("scenario")
            key = name, int(row["seed"])
            day = int(row["day"])
            values = {k: float(v) for k, v in row.items()}
            if day in by_run[key] or not all(math.isfinite(v) for v in values.values()):
                raise ValueError(f"{path} ligne {i} invalide ou dupliquée")
            if sum(values[k] for k in CAUSES) + values["alive"] != values["initial"]:
                raise ValueError(f"{path} ligne {i}, incohérence entre population et décès")
            if not all(0 <= values[k] <= 100 for k in ("sleep_pct", "critical_pct")):
                raise ValueError(f"{path} ligne {i}, pourcentage hors limites")
            by_run[key][day] = values
    scenarios = sorted({key[0] for key in by_run})
    if len(scenarios) != len(plan["profiles"]) or set(by_run) != {(s, k) for s in scenarios for k in seeds}:
        raise ValueError(f"{path}, scénario ou graine manquante")
    for key, series in by_run.items():
        if set(series) != days:
            raise ValueError(f"{key}, série incomplète")
        for d in range(2, len(days) + 1):
            prev, cur = series[d - 1], series[d]
            if prev["initial"] != cur["initial"] or any(cur[k] < prev[k] for k in CAUSES):
                raise ValueError(f"{key}, incohérence de mortalité au jour {d}")
    return by_run, scenarios, sorted(days)


def summarize(path):
    runs, scenarios, days = load_report(path)
    print(path)
    print("Scénario    Jour   Vivants  Survie   Soif Faim Att. Mal. Âge   Sommeil Critique  Boire Repas")
    for name in scenarios:
        for day in sorted({1, days[-1]}):
            rows = [series[day] for (s, _), series in runs.items() if s == name]

            def total(key):
                return int(sum(r[key] for r in rows))

            def avg(key):
                return mean(r[key] for r in rows)

            alive, initial = total("alive"), total("initial")
            counts = "".join(f"{total(c):5}" for c in CAUSES)
            print(f"{name:<11} {day:3} {alive:4}/{initial:<4} {alive/initial:6.1%}  {counts}  "
                  f"{avg('sleep_pct'):6.2f}%  {avg('critical_pct'):6.2f}%  "
                  f"{avg('drinks_per_day'):5.2f} {avg('meals_per_day'):5.2f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="*", type=Path, default=[Path("runs/balance.csv")])
    for report in parser.parse_args().reports:
        summarize(report)
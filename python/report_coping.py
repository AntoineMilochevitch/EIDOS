"""Audit real actions under fear, separately from fixed-state probes."""
import json
import torch

from report_hazards import ROOT,REPORTS,aggregate,archive,life,load


def audit(run):
    result = life(run,5)
    folder = ROOT/"runs/life"/run
    rows = load(folder/"day5.pt")["history"]
    result["coping"] = {k:sum(r["train"][k] for r in rows) for k in rows[-1]["train"]
                        if k.startswith("coping_") and k!="coping_strength"}
    result["coping"]["strength"] = rows[-1]["train"]["coping_strength"]
    result["verbs"] = {}
    for day in range(1,6):
        trace = load(folder/f"risk-{day:04d}.pt")
        high = (trace["fear"]>=.25)&~trace["busy"]&~trace["sleep"]&trace["live"]
        valid = high[:-1] & trace["live"][1:] & ~trace["done"][:-1]
        for verb in (2,3,4,15):
            counts = result["verbs"].setdefault(verb,dict(attempts=0,started=0,interruptions=0))
            trial = valid & (trace["verb"][:-1]==verb)
            started = trial & trace["busy"][1:]
            interrupted = started & ((trace["verb"][1:]==1)|(trace["verb"][1:]==23))
            counts["attempts"] += int(trial.sum())
            counts["started"] += int(started.sum())
            counts["interruptions"] += int(interrupted.sum())
    return result


def compare():
    report = {}
    reference = None
    for name in ("hydratation","regulation"):
        rows = []
        for d in (6,11):
            rows.extend(json.loads((REPORTS/f"{name}-transfert-j{d}.json").read_bytes()))
        control = [(r["session"],r["day"],r["initial"],r["baseline"]) for r in rows]
        if reference is not None and reference!=control:
            raise ValueError("Témoins différents")
        reference = control
        trials = [r["planned"] for r in rows]
        values = aggregate(trials)
        values.update({k:sum(r[k] for r in trials) for k in ("bites_count","living","meals_count","drinks_count")})
        values["deaths"] = [d for r in trials for d in r["deaths"]]
        report[name] = values
    return report


if __name__=="__main__":
    torch.set_num_threads(1)
    report = dict(day5={run:audit(run) for run in ("plan94a","plan94b")},paired_days=compare())
    (REPORTS/"regulation-bilan.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    for run in report["day5"]:
        archive(run,5,"food")
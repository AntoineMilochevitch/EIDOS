"""Report phase 9.3 matched days and continuous lives without mixing horizons."""
import json
from pathlib import Path
import torch

from food_model import ROOT,load
from hazards import drink_attempts

REPORTS = ROOT/"docs/mesures"
MEANS = ("critical","hunger_critical","thirst_critical","stress","valence")


def aggregate(rows):
    n = sum(r["transitions"] for r in rows)
    return dict(transitions=n,**{key:sum(r[key]*r["transitions"] for r in rows)/n for key in MEANS})


def drinking(folder,days):
    attempts = starts = 0
    for day in range(1,days+1):
        trace = load(folder/f"risk-{day:04d}.pt")
        if "busy" not in trace:
            return None  # Older archives predate per-job tracking.
        result = drink_attempts(trace["live"],trace["done"],trace["verb"],trace["busy"])
        attempts += sum(result.values())
        starts += result["drink_started"]
    return dict(trials=attempts,started=starts,rejected=attempts-starts)


def life(run,days):
    folder = ROOT/"runs/life"/run
    path = folder/f"day{days}.pt"
    data = load(path if path.is_file() else folder/"state.pt")
    rows = [r["train"] for r in data["history"]]
    if len(rows)!=days or data["settings"]["seed"]!=42:
        raise ValueError(f"{run} is not a matched checkpoint for day {days}")
    people = json.loads(data["world"])["people"]
    if len(people)!=16 or data["settings"]["learners"]!=16:
        raise ValueError("Full population tracking required")
    result = aggregate(rows)
    result.update(living=rows[-1]["living"],deaths=[
        dict(person=p["id"],cause=p["death"],day=(p["diedAt"]-1)//6000+1,bites=p["bites"])
        for p in people if not p["alive"]])
    for key in ("meals","drinks","bites","bitesAsleep"):
        result[key] = sum(p[key] for p in people)
    for key in ("emotion_updates","threat_updates","adapted","imagination_cases","imagination_changes",
                "plan_escape","plan_hydration"):
        result[key] = sum(r.get(key,0) for r in rows)
    if (folder/"risk-0001.pt").exists():
        result["drinking"] = drinking(folder,days)
    if days==40:
        result.update(first_half=aggregate(rows[:20]),second_half=aggregate(rows[20:]))
    return result


def compare():
    records = {}
    reference = None
    for label in ("sequence","risques","mobilite","hydratation"):
        pairs = []
        for day in (6,11):
            pairs.extend(json.loads((REPORTS/f"{label}-transfert-j{day}.json").read_bytes()))
        baseline = [(p["session"],p["day"],p["initial"],p["baseline"]) for p in pairs]
        if reference is None:
            reference = baseline
            records["baseline"] = [p["baseline"] for p in pairs]
        if baseline!=reference:
            raise ValueError(f"Different control for {label}")
        records[label] = [p["planned"] for p in pairs]
    results = {}
    for key,rows in records.items():
        data = aggregate(rows)
        for k in ("bites_count","meals_count","harvests","drinks_count","empty","living","changed"):
            data[k] = sum(r[k] for r in rows)
        data["deaths"] = [d for r in rows for d in r["deaths"]]
        results[key] = data
    return results


def archive(run,days,tab):
    folder = ROOT/"runs/life"/run
    data = json.loads((folder/"metrics.json").read_bytes())
    data["history"] = data["history"][:days]
    if len(data["history"])!=days:
        raise ValueError(f"{run} incomplet")
    data["status"],data["goal"] = "Archive",days
    for row in data["history"]:
        path = folder/f"risk-{row['update']:04d}.pt"
        if path.exists():
            trace = load(path)
            row["train"].update(drink_attempts(trace["live"],trace["done"],trace["verb"],trace["busy"]))
    page = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8").split("function load(){")[0]
    page = page.replace("Actualisation locale toutes les 4 s",f"Archive de {days} jours")
    page += "render("+json.dumps(data,allow_nan=False).replace("<",r"\u003c") + ");"
    page += f"document.querySelector('[data-tab={tab}]').click();</script></html>"
    (REPORTS/f"{run}-j{days}.html").write_text(page,encoding="utf-8")


if __name__=="__main__":
    torch.set_num_threads(1)
    groups = ["adaptive40Normal42","plan92a"]
    report = dict(day40={run:life(run,40) for run in groups},
                  day5={run:life(run,5) for run in groups+["plan93a","plan93b","plan93c"]},
                  paired_days=compare())
    (REPORTS/"risques-bilan.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    archive("plan92a",40,"risk")
    archive("plan93c",5,"food")
    print("Bilan de la phase 9.3 enregistré")
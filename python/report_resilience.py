"""J5 comparisons on matched scenarios. Keep deaths and opportunity counts visible."""
import json

import torch

from report_hazards import ROOT,REPORTS,archive,load


RUNS = (("Normal42","plan96a"), ("Normal45","plan96Normal45"), ("Hunt43","plan96Hunt43"))


def profiles(folder):
    daily = []
    for day in range(1,6):
        trace = load(folder/f"risk-{day:04d}.pt")
        for i,person in enumerate(trace["people"].tolist()):
            live = trace["live"][:,i]
            def values(name):
                return trace[name][:,i][live]
            awake = ~values("sleep")
            busy = values("busy")
            free = awake & ~busy
            alert = values("cues")
            recall = values("recall")
            calm = free & ~alert
            place = calm & (recall[:,2]>0)
            approach = (values("move")*recall[:,:2]).sum(-1)>0
            comfortable = calm & (values("water")>.5) & (values("energy")>.5)
            verb = values("verb")
            moving = values("velocity").norm(dim=1)>.05
            row = dict(day=day,person=person,seconds=int(live.sum()),
                       curiosity=float(values("curiosity").mean()),patience=float(values("patience").mean()))
            # Every rate has a denominator. Missing opportunities are not zeros.
            for key,mask,event in (("mobile",comfortable,moving),
                                   ("continue_job",awake & busy,(verb!=23)&(verb!=1)),
                                   ("sprint",free & alert,verb==1),
                                   ("approach",place,approach),
                                   ("approach_after_sleep",place & (recall[:,3]>0),approach),
                                   ("approach_before_sleep",place & (recall[:,3]==0),approach)):
                row[key] = [int((mask & event).sum()),int(mask.sum())]
            daily.append(row)
    return daily


def snapshot(name):
    folder = ROOT/"runs/life"/name
    data = load(folder/"day5.pt")
    rows = [r["train"] for r in data["history"]]
    people = json.loads(data["world"])["people"]
    if len(rows)!=5 or len(people)!=16 or not data["mind"]["execute_plan"] or data["mind"].get("follow_through",False):
        raise ValueError(f"Comparaison incompatible pour {name}")
    bites = [p["bites"] for p in people]
    assert sum(bites)==rows[-1]["bites"]
    seconds = sum(r["transitions"] for r in rows)
    return data["settings"],dict(run=name,seconds=seconds,alive=rows[-1]["living"],
        bites=sum(bites),victims=sum(b>0 for b in bites),bites_after_first=sum(max(b-1,0) for b in bites),
        bites_per_1000=1000*sum(bites)/seconds,attacks=rows[-1]["attack_deaths"],
        thirst=rows[-1]["thirst_deaths"],bites_by_person=bites)


def arena():
    old,new = [json.loads((REPORTS/f"{key}-fuite.json").read_bytes()) for key in ("regulation","resilience")]
    def keys(data):
        return {(r["seed"],r["person"],r["case"]):r["hit"] for r in data["rows"] if r["mode"]=="active"}
    a,b = keys(old),keys(new)
    assert a.keys()==b.keys() and len(a)==256
    assert [r for r in old["rows"] if r["mode"]!="active"]==[r for r in new["rows"] if r["mode"]!="active"]
    return dict(before=sum(a.values()),after=sum(b.values()),avoided=sum(a[k] and not b[k] for k in a),
                new=sum(b[k] and not a[k] for k in a))


def report():
    torch.set_num_threads(1)
    results = dict(arena=arena(),worlds={})
    for label,name in RUNS:
        settings,previous = snapshot("plan95"+label)
        current,trial = snapshot(name)
        assert current.pop("resilience") and current.pop("resilience_mode","both")=="both"
        assert not settings.pop("resilience",False)
        settings.pop("resilience_mode",None)
        assert not current.pop("water_search",False) and not settings.pop("water_search",False)
        assert settings==current
        daily = profiles(ROOT/"runs/life"/name)
        results["worlds"][label] = dict(reference=previous,resilience=trial,daily=daily)
        print(label,trial)
        archive(name,5,"food")
    (REPORTS/"resilience-bilan.json").write_text(json.dumps(results,indent=2,allow_nan=False)+"\n",encoding="utf-8")


if __name__=="__main__":
    report()
"""Audit the two-day Normal 45 factorial experiment and the final seconds of life."""
import json

import torch

from report_hazards import ROOT,REPORTS,load,archive


def read_trace(name,days):
    folder = ROOT/"runs/life"/name
    return [load(folder/f"risk-{day:04d}.pt") for day in range(1,days+1)]


def compare(first,second):
    """Stop when the first observed change occurs, before any identity can be recycled."""
    keys = ("verb","live","done","water","energy","busy","health","water_seen","fear","move")
    for day,(a,b) in enumerate(zip(first,second),1):
        assert torch.equal(a["people"],b["people"])
        changed = {}
        for k in keys:
            if k not in a or k not in b:
                continue
            diff = (a[k]!=b[k]).nonzero()
            if len(diff):
                t,i = diff[0,:2].tolist()
                changed[k] = (t,int(a["people"][i]))
        if changed:
            t = min(entry[0] for entry in changed.values())
            return dict(day=day,t=t,fields={k:v[1] for k,v in changed.items() if v[0]==t})
    return None


def last_seconds(name,days,seconds=180):
    folder = ROOT/"runs/life"/name
    saved = load(folder/("day5.pt" if days==5 else "state.pt"))
    assert len(saved["history"])>=days
    people = json.loads(saved["world"])["people"]
    traces = read_trace(name,days)
    cases = []
    for person in people:
        who = person["id"]
        if person["death"]!=1 or person["diedAt"]>days*6000:
            continue
        chunks = []
        for trace in traces:
            if who not in trace["people"]:
                continue
            i = trace["people"].tolist().index(who)
            mask = trace["live"][:,i]
            chunks.append({k:v[:,i][mask] for k,v in trace.items() if k!="people"})
        full = {k:torch.cat([r[k] for r in chunks]) for k in chunks[0]}
        t = {k:v[-seconds:] for k,v in full.items()}
        free = ~t["busy"] & ~t["sleep"]
        seen = full["water_seen"].nonzero().flatten()
        case = dict(person=who,seconds=len(t["water"]),water_seen=int(t["water_seen"].sum()),
                    since_last_sighting=len(full["water"])-1-int(seen[-1]) if len(seen) else None,
                    cues=int(t["cues"].sum()),recall=int((t["recall"][:,2]>0).sum()),
                    drink_commands=int((t["verb"]==4).sum()),free_drink=int(((t["verb"]==4)&free).sum()),
                    empty=int((t["water"]==0).sum()),water_gains=int((t["water"].diff()>.02).sum()))
        if "stream" in t:
            hint = t["stream"].norm(dim=1)>.3
            case.update(stream=int(hint.sum()),doses=int((t["doses"]>0).sum()),
                        contact=int((t["contact"]>.5).sum()),
                        toward=int((((t["move"]*t["stream"]).sum(1)>.1)&hint).sum()))
        cases.append(case)
    return cases


def run():
    torch.set_num_threads(1)
    runs = dict(reference="plan95Normal45",memory="plan96Memory45",escape="plan96Escape45",
                both="plan96Normal45",search="plan96Water45")
    summary = {}
    traces = {}
    for key,name in runs.items():
        data = load(ROOT/"runs/life"/name/("day5.pt" if key in ("reference","both") else "state.pt"))
        cfg = data["settings"]
        assert cfg["seed"]==45 and cfg["scenario"]=="Normal" and cfg["population"]==cfg["learners"]==16
        mode = cfg.get("resilience_mode","both") if cfg.get("resilience") else "reference"
        assert mode==("both" if key=="search" else key)
        assert cfg.get("water_search",False)==(key=="search")
        rows = [r["train"] for r in data["history"][:2]]
        assert len(rows)==2
        total = sum(r["transitions"] for r in rows)
        summary[key] = {k:rows[-1][k] for k in ("bites","living","attack_deaths","thirst_deaths")}
        summary[key]["critical_water"] = sum(r["transitions"]*r["thirst_critical"] for r in rows)/total
        traces[key] = read_trace(name,2)
        for k in ("drink_started","drink_rejected"):
            summary[key][k] = sum(r[k] for r in rows) if all(k in r for r in rows) else None
    comparisons = {f"{a}-{b}":compare(traces[a],traces[b]) for a,b in (
        ("reference","memory"),("reference","escape"),("escape","both"),("memory","both"),("both","search"))}
    windows = {key:last_seconds(name,2) for key,name in runs.items() if key!="reference"}
    windows["normal5"] = last_seconds("plan96Normal45",5)
    windows["hunt5"] = last_seconds("plan96Hunt43",5)
    result = dict(days=2,summary=summary,first_difference=comparisons,last_seconds=windows)
    if (ROOT/"runs/life"/runs["search"]/"day5.pt").exists():
        from report_resilience import snapshot
        result["day5"] = {}
        for key in ("reference","both","search"):
            name = runs[key]
            cfg,record = snapshot(name)
            assert cfg.get("water_search",False)==(key=="search")
            rows = [r["train"] for r in load(ROOT/"runs/life"/name/"day5.pt")["history"]]
            record["critical_water"] = sum(r["transitions"]*r["thirst_critical"] for r in rows)/record["seconds"]
            result["day5"][key] = record
        archive(runs["search"],5,"food")
        windows["search5"] = last_seconds(runs["search"],5)
    (REPORTS/"resilience-soif.json").write_text(json.dumps(result,allow_nan=False,indent=2)+"\n",encoding="utf-8")
    print(summary,comparisons,windows["escape"])


if __name__=="__main__":
    run()
"""Audit matched maps, paired arenas and the completed longitudinal simulation."""
import json
from pathlib import Path

from report_hazards import ROOT,REPORTS,archive,load


def read(name):
    return json.loads((REPORTS/name).read_bytes())


def arena(a,b):
    old,new = read(a),read(b)
    def keys(data,mode):
        rows = [r for r in data["rows"] if r["mode"]==mode]
        pairs = {(r["seed"],r["person"],r["case"]):r["hit"] for r in rows}
        assert len(pairs)==len(rows)==256
        return pairs
    for mode in ("adaptive","fear"):
        assert keys(old,mode)==keys(new,mode)
    before,after = keys(old,"active"),keys(new,"active")
    assert before.keys()==after.keys()
    rows = {}
    for case in ("open","tired","behind","wall","all"):
        ids = [k for k in before if case=="all" or k[-1]==case]
        rows[case] = dict(n=len(ids),before=sum(before[k] for k in ids),after=sum(after[k] for k in ids),
                          avoided=sum(before[k] and not after[k] for k in ids),
                          new=sum(after[k] and not before[k] for k in ids))
    return rows


def summary(rows):
    n = sum(r["transitions"] for r in rows)
    d = {k:rows[-1][k] for k in ("bites","living","attack_deaths","thirst_deaths")}
    for k in ("critical","thirst_critical","hunger_critical","alarm"):
        d[k] = sum(r[k]*r["transitions"] for r in rows)/n
    for k in ("route_trials","route_found","route_updates","route_recalled","route_toward"):
        if k in rows[0]:
            d[k] = sum(r[k] for r in rows)
    return dict(**d,seconds=n,bite_rate=1000*d["bites"]/n)


def drought(folder):
    """Retrospective only. The policy never receives the calendar or the scenario."""
    import torch
    data = load(folder/"state.pt")
    world = json.loads(data["world"])
    result = []
    for day in (1,2):
        seed = data["settings"]["seed"]
        # Mirror World.DryStart and DryLength only to align recorded trace windows.
        start = 245+((((seed*2654435761+day*2246822519)&0xffffffff)>>16)%91)
        end = start+1.65*world["rules"]["dryDuration"]
        trace = load(folder/f"risk-{day:04d}.pt")
        t = torch.arange(600)
        dry = ((t>=start)&(t<end))[:,None] & trace["live"]
        assert not trace["water_seen"][dry].any()
        alive = trace["live"][start]
        reserve = (trace["doses"][start]>0)&alive
        victims = {p["id"] for p in world["people"] if p["death"]==1 and
                   (day-1)*6000<p["diedAt"]<=day*6000}
        died = torch.tensor([who in victims for who in trace["people"].tolist()])
        moves = trace["move"].norm(dim=-1)>.25
        row = dict(day=day,start=start,end=end,alive=int(alive.sum()),
                   stocked=int(reserve.sum()),loss_stocked=int((reserve&died).sum()),
                   loss_empty=int((alive & ~reserve & died).sum()),seconds=int(dry.sum()),
                   moving=int((moves & dry).sum()),critical=int(((trace["water"]<.15)&dry).sum()))
        if "routes" in trace:
            water = trace["routes"][:,:,0]==1
            row.update(search=int((water&dry).sum()),stale=int((water&dry&(trace["routes"][:,:,4]>0)).sum()))
        result.append(row)
    return result


def run():
    short = {}
    for i,scenario in enumerate(("Normal","Hunt","Drought")):
        short[scenario] = dict(seed=97041+i)
        for variant in ("Base","Water","Auto"):
            folder = ROOT/"runs/life"/("p97"+variant+scenario)
            saved = load(folder/"state.pt")
            cfg = saved["settings"]
            assert cfg["scenario"]==scenario and cfg["seed"]==97041+i
            assert cfg["population"]==cfg["learners"]==16 and cfg["resilience"]
            assert cfg["adapt_lewm"] and not cfg["learn"] and cfg["resilience_mode"]=="both"
            assert cfg["water_search"]==(variant!="Base") and cfg.get("autonomy",False)==(variant=="Auto")
            rows = [r["train"] for r in saved["history"][:2]]
            assert len(rows)==2
            short[scenario][variant] = summary(rows)
    report = dict(short=short,arena=arena("resilience-fuite.json","autonomie-fuite.json"),
                  unseen=arena("autonomie-temoin-inedit.json","autonomie-fuite-inedit.json"))
    report["drought"] = {v:drought(ROOT/"runs/life"/("p97"+v+"Drought")) for v in ("Base","Water","Auto")}
    name = "p97AutoNormal"
    folder = ROOT/"runs/life"/name
    if (folder/"day20.pt").exists():
        data = load(folder/"day20.pt")
        days = [r["train"] for r in data["history"]]
        assert len(days)==20
        report["days"] = [summary(days[:i]) for i in range(1,len(days)+1)]
        report["profiles"] = read("autonomie-individus.json")
        assert report["profiles"]["run"]==name and report["profiles"]["days"]==[5,10,20]
        archive(name,20,"food")
    raw = json.dumps(report,indent=2,allow_nan=False)
    (REPORTS/"autonomie-bilan.json").write_text(raw+"\n",encoding="utf-8")
    page = Path(__file__).with_name("autonomy.html")
    if page.exists() and "days" in report:
        (REPORTS/"autonomie.html").write_text(page.read_text(encoding="utf-8").replace(
            "__DATA__",raw.replace("<",r"\u003c")),encoding="utf-8")


if __name__=="__main__":
    run()
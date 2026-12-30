"""Paired, held-out navigation and escape decisions. Compare only common survivors."""
import argparse
import json
from pathlib import Path

import torch

from anticipation import Anticipation
from autonomy import goals
from coping import regulate
from food_model import ROOT,load
from probe_individuals import decisions,panel,rate,stability
from sequence_planner import needs


def thirsty():
    # Keep body, perceptions, recurrent state and proposed gesture fixed across histories.
    rng = torch.Generator().manual_seed(971)
    batches = []
    for path in sorted((ROOT/"runs/lewm/test93").glob("map-*.pt")):
        data = load(path)
        view = data["obs"][data["live"]]
        valid = (goals(view)[0]==1).nonzero().flatten()
        if len(valid):
            idx = valid[torch.randperm(len(valid),generator=rng)[:128]]
            batches.append((view[idx],data["hidden"][data["live"]][idx],data["action"][data["live"]][idx]))
    return [torch.cat(a) for a in zip(*batches)]


@torch.no_grad()
def water_panel(reference,weights):
    mind = Anticipation(reference["mind"])
    planner = mind.imagination.planner
    planner.water_search = True
    obs,h,action = thirsty()
    n = len(obs)
    direction = torch.arange(n)*(torch.pi/4)
    goal,need = goals(obs)
    nav = obs.new_zeros(n,9)
    nav[:,0],nav[:,1] = goal,need
    # Matched synthetic memory, not privileged test-map coordinates.
    nav[:,2:4] = torch.stack([direction.cos(),direction.sin()],1)*.35
    nav[:,4] = .65
    parts = []
    for i in torch.arange(n).split(48):
        cap = {}
        ref = planner.decide(mind.net,obs[i],h[i],action[i,:24].argmax(1),
            action[i,24:].clamp(-.99999,.99999).atanh(),capture=cap,
            recall=torch.zeros(len(i),4),navigation=nav[i])
        cap.update(moves=ref["moves"],baseline=ref["index"])
        parts.append(cap)
    cache = {k:torch.cat([part[k] for part in parts]) for k in parts[0]}
    def rank(w,remember=True):
        x = nav.clone()
        x[:,5:8] = w
        if not remember:
            x[:,2:5] = 0
        result = dict(verbs=cache["verbs"],valid=cache["valid"],moves=cache["moves"],
                      drink_start=cache["start"],navigation=x,water_search=True,recall=torch.zeros(n,4))
        idx = regulate(obs,result,cache["p"],cache["sd"],cache["base"],cache["future"],
                       cache["uncertainty"],torch.zeros(n,24),*needs(obs))[0]
        rows = torch.arange(n)
        verb = result["verbs"][rows,idx]
        move = result["moves"][rows,idx].tanh()*(verb<2)[:,None]
        return idx,(move*nav[:,2:4]).sum(1)>.035
    zero = torch.zeros(3)
    baseline,toward = rank(zero)
    assert torch.equal(baseline,cache["baseline"])
    absent,control = rank(zero,False)
    own = torch.stack([rank(w)[0] for w in weights])
    return own,dict(n=n,without_site=rate(control),with_site=rate(toward),
                    site_effect=rate(absent!=baseline),individual_effect=rate(own!=baseline))


def compare(actions,ids,days):
    results = {}
    for start in range(len(days)-1):
        a,b = days[start],days[-1]
        first,second = [{person:i for i,(day,person) in enumerate(ids) if day==d} for d in (a,b)]
        shared = sorted(first.keys() & second.keys())
        if len(shared)<2:
            results[f"{a}-{b}"] = dict(n=len(shared))
            continue
        x,y = (actions[[group[p] for p in shared]] for group in (first,second))
        results[f"{a}-{b}"] = stability(x,y,97041)
    return results


def run(folder,days):
    torch.set_num_threads(1)
    ids,private,association,water = [],[],[],[]
    for day in days:
        data = load(folder/f"day{day}.pt")
        assert len(data["history"])==day and data["settings"]["autonomy"]
        mind = data["mind"]
        alive = {p["id"] for p in json.loads(data["world"])["people"] if p["alive"]}
        assert set(mind["navigation"])==set(mind["coping"])==alive
        for person in sorted(alive):
            ids.append((day,person))
            private.append(data["emotions"]["private"][person])
            association.append(mind["coping"][person]["weights"])
            water.append(mind["navigation"][person]["weights"][0])
    reference = load(ROOT/"runs/life/plan94a/day5.pt")
    x,groups,_ = panel(ROOT/"runs/lewm/test93",160,95)
    danger = decisions(reference,x[groups<2],torch.stack(private),torch.stack(association),95,4,
                       resilience=True,autonomy=True)
    search,detail = water_panel(reference,water)
    report = dict(run=folder.name,days=days,
        water=dict(**detail,stability=compare(search,ids,days)),
        danger=dict(n=len(danger["neutral"]),individual_effect=rate(danger["own"]!=danger["neutral"]),
                    stability=compare(danger["own"],ids,days)),
        individuals=[dict(day=day,person=person,water_weights=water[i].tolist(),
                          sprint=rate(danger["own"][i]//32==1),away=rate(danger["approach"][i]<-.1))
                     for i,(day,person) in enumerate(ids)])
    return report


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--days",type=int,nargs="+",default=[5,10,20])
    p.add_argument("--output",type=Path,required=True)
    args = p.parse_args()
    if sorted(set(args.days))!=args.days or len(args.days)<2:
        p.error("Au moins deux jours distincts et croissants")
    report = run(args.folder,args.days)
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(report["water"],report["danger"])
"""Replay a single experienced run into identical learners, then test on separate maps."""
import argparse
import json
from pathlib import Path

import torch

from coping import Coping
from food_model import ROOT,load
from probe_individuals import panel,decisions,rate


def episodes(data):
    obs = data["obs"]
    verbs = data["action"][:,:,:24].argmax(-1)
    start = ((verbs==1) & (obs[:,:,5]<.85) & (obs[:,:,121]>.4)
             & (obs[:,:,57]<.5) & (obs[:,:,13]<.5) & (obs[:,:,113]<.5))
    for t,i in start.nonzero().tolist():
        if t+5>=len(obs) or not data["live"][t:t+6,i].all() or data["done"][t:t+6,i].any():
            continue
        if not (verbs[t:t+5,i]<2).all():
            continue
        later = ((obs[t+6:,i,115]>.5)&data["live"][t+6:,i]).nonzero()
        if not len(later):
            continue
        night = int(later[0,0])+t+6
        if data["done"][t:night+1,i].any() or not data["live"][t:night+1,i].all():
            continue
        memory = Coping()
        memory.begin([1])
        for j in range(t,t+6):
            memory.record([0],obs[j,i:i+1],verbs[j,i:i+1])
            if memory.people[1]["mass"][1]>0:
                break  # Only the first resolved action belongs to this intervention.
        person = memory.people[1]
        person["pending"] = None
        if person["mass"][1]<=0 or person["weights"].any():
            continue
        intensity = float(obs[t,i,121])
        outcome = float(person["evidence"][1])/intensity
        if abs(outcome)<.99:
            continue
        memory.record([0],obs[night,i:i+1],verbs[night,i:i+1])
        assert memory.updates==1 and person["weights"].count_nonzero()==1
        yield dict(seed=data["seed"],slot=i,t=t,night=night,alarm=intensity,
                   weight=float(person["weights"][1]),safe=outcome>0)


def pairs(folder):
    results = []
    for path in sorted(folder.glob("map-*.pt")):
        trials = list(episodes(load(path)))
        # One pair per source map, selected by initial alarm only, no test choices.
        possible = [(a,b) for a in trials if a["safe"] for b in trials if not b["safe"]
                    and (a["slot"]!=b["slot"] or abs(a["t"]-b["t"])>5)]
        if possible:
            a,b = min(possible,key=lambda pair:abs(pair[0]["alarm"]-pair[1]["alarm"]))
            if abs(a["alarm"]-b["alarm"])<=.05:
                results.append(dict(safe=a,hurt=b))
    return results


def run(args):
    torch.set_num_threads(2)
    trials = pairs(ROOT/"runs/lewm/labels93")
    if not trials:
        raise ValueError("Aucune paire de vécus comparable")
    memory = torch.zeros(2*len(trials),24)
    memory[:,1] = torch.tensor([t[k]["weight"] for t in trials for k in ("safe","hurt")])
    source = load(ROOT/"runs/life/plan94a/day5.pt")
    private = torch.zeros(len(memory),*source["emotions"]["shared"].shape)
    x,groups,_ = panel(ROOT/"runs/lewm/test93",160,95)
    danger = groups<2
    actions = decisions(source,x[danger],private,memory,95,4)
    if not torch.equal(actions["policy"],actions["neutral"].expand_as(actions["policy"])):
        raise AssertionError("Décisions différentes avec mémoires nulles")
    base = actions["neutral"]
    for i,trial in enumerate(trials):
        a,b = actions["own"][2*i:2*i+2]
        trial.update(safe_run=rate(a//32==1),hurt_run=rate(b//32==1),changed=rate(a!=b))
    result = dict(conditions=len(base),neutral=rate(base//32==1),pairs=trials)
    for k in ("safe_run","hurt_run","changed"):
        result[k] = sum(t[k] for t in trials)/len(trials)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(len(trials),{k:v for k,v in result.items() if k!="pairs"})


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    run(parser.parse_args())
"""Replay matched outcomes in sequence. Only the individual's sprint association varies."""
import argparse
import json
from pathlib import Path

import torch

from anticipation import Anticipation
from coping import Coping
from ppo import LIFE_WIDTH
from food_model import ROOT,load
from probe_experience import pairs
from probe_individuals import panel,decisions,rate


STAGES = ("hurt3","safe1","safe3","safe6","hurt_again")


def series(pair,folder):
    assert pair["safe"]["seed"]==pair["hurt"]["seed"]
    data = load(folder/f"map-{pair['safe']['seed']}.pt")
    memory = Coping()
    memory.begin([1])
    person = memory.people[1]
    person["weights"][4] = .25  # Independent control, excluded from the test choices.
    samples = []
    for step,key in enumerate(["hurt"]*3+["safe"]*6+["hurt"]):
        event = pair[key]
        i,t,night = event["slot"],event["t"],event["night"]
        obs = data["obs"][:,i:i+1]
        verb = data["action"][:,i:i+1,:24].argmax(-1)
        before = person["weights"].clone()
        for j in range(t,t+6):
            memory.record([0],obs[j],verb[j])
            if person["mass"][1]>0:
                break
        person["pending"] = None
        assert torch.equal(before,person["weights"]) and person["mass"][1]>0
        memory.record([0],obs[night],verb[night])
        assert memory.updates==step+1 and person["weights"][4]==.25
        if step in (2,3,5,8,9):
            samples.append(float(person["weights"][1]))
    assert samples[0]<samples[1]<samples[2]<samples[3] and samples[3]>samples[4]
    return samples


@torch.no_grad()
def place_test(source,context):
    """Fixed walk, goal and body. Intervene only on the recalled safety of the route."""
    mind = Anticipation(source["mind"])
    planner = mind.imagination.planner
    headings = torch.arange(len(context))*(torch.pi/4)
    direction = torch.stack([headings.cos(),headings.sin()],1)
    rates = []
    for proof in (0.,.6,.936):
        toward = 0
        for indices in torch.arange(len(context)).split(48):
            x = context[indices]
            heading = direction[indices]
            memory = torch.cat([.4*heading,torch.full((len(x),1),.8),torch.full((len(x),1),proof)],1)
            r = planner.decide(mind.net,x[:,:LIFE_WIDTH],x[:,LIFE_WIDTH:],torch.zeros(len(x),dtype=torch.long),
                               (.94*heading).atanh(),recall=memory)
            rows = torch.arange(len(x))
            mobile = r["verbs"][rows,r["index"]]<2
            move = r["moves"][rows,r["index"]].tanh()
            toward += int((mobile & ((move*heading).sum(1)>.1)).sum())
        rates.append(toward/len(context))
    return dict(n=len(context),toward=rates)


def run(output):
    torch.set_num_threads(1)
    folder = ROOT/"runs/lewm/labels93"
    trials = pairs(folder)
    if not trials:
        raise ValueError("Aucune paire de vécus comparable")
    samples = torch.tensor([series(pair,folder) for pair in trials])
    associations = torch.zeros(samples.numel(),24)
    associations[:,1] = samples.flatten()
    source = load(ROOT/"runs/life/plan94a/day5.pt")
    private = torch.zeros(len(associations),*source["emotions"]["shared"].shape)
    x,groups,_ = panel(ROOT/"runs/lewm/test93",160,95)
    actions = decisions(source,x[groups<2],private,associations,95,4,resilience=True)
    assert torch.equal(actions["policy"],actions["neutral"].expand_as(actions["policy"]))
    choices = actions["own"].reshape(*samples.shape,-1)
    approach = actions["approach"].reshape_as(choices)
    stages = {}
    for i,stage in enumerate(STAGES):
        a = choices[:,i]
        stages[stage] = dict(weight=float(samples[:,i].mean()),sprint=rate(a//32==1),
                             away=rate(approach[:,i]<-.1),toward=rate(approach[:,i]>.1),
                             same_as_hurt=rate(a==choices[:,0]))
        for j,pair in enumerate(trials):
            pair[stage] = dict(weight=float(samples[j,i]),sprint=rate(a[j]//32==1))
    result = dict(conditions=len(actions["neutral"]),neutral=rate(actions["neutral"]//32==1),
                  stages=stages,pairs=trials)
    result["places"] = dict(quiet=place_test(source,x[groups>=2]),alert=place_test(source,x[groups<2]))
    assert len(set(result["places"]["alert"]["toward"]))==1
    print(result["places"])
    output.write_text(json.dumps(result,allow_nan=False,indent=2)+"\n",encoding="utf-8")
    print(len(trials),result["conditions"],result["neutral"],stages)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    run(parser.parse_args().output)
"""Isolate the planning effect of alarm in fixed local food contexts."""
import argparse
import json
from pathlib import Path

import torch

from anticipation import Anticipation
from coping import Coping,opportunities
from food_model import ROOT,load,restore
from sequence_planner import needs


@torch.no_grad()
def probe(args):
    torch.set_num_threads(1)
    torch.manual_seed(94)
    net = Anticipation(load(ROOT/"runs/lewm/affects02/lewm-alert.pt")).net
    original = load(args.planner)
    models = [restore(net,original) for _ in range(2)]
    models[1].coping = Coping()
    contexts = []
    for path in sorted((ROOT/"runs/lewm/test93").glob("map-*.pt")):
        trace = load(path)
        view = trace["obs"][trace["live"]]
        danger,water = needs(view)
        valid = opportunities(view) & ~danger & ~water & (view[:,1]>.55) & (view[:,2]>.5)
        valid &= (view[:,3]>.3) & (view[:,87]>.5) & (view[:,56]<.10)
        contexts.append(torch.cat((view,trace["hidden"][trace["live"]]),1)[valid])
    context = torch.cat(contexts)
    context = context[torch.randperm(len(context))[:512]]
    if not len(context):
        raise ValueError("Aucun contexte disponible")
    results = {}
    for mode,model in zip(("9.3C","9.4"),models):
        results[mode] = {}
        for level in (0.,.119,.121,.4,.8):
            considered = changed = eating = 0
            for batch in context.split(32):
                obs = batch[:,:-64].clone()
                obs[:,121] = level
                keep = model.eligible(obs)
                n = int(keep.sum())
                if not n:
                    continue
                considered += n
                # A legal stationary action is shared by every branch.
                r = model.decide(net,obs[keep],batch[keep,-64:],torch.zeros(n,dtype=torch.long),torch.zeros(n,2))
                chosen = r["verbs"][torch.arange(n),r["index"]]
                changed += int((r["index"]!=0).sum())
                eating += int(((chosen==2)|(chosen==3)).sum())
            results[mode][str(level)] = dict(n=len(context),considered=considered,changed=changed,food=eating)
    return results


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--planner",type=Path,default=ROOT/"runs/imagination/hazard03/planner.pt")
    parser.add_argument("--output",type=Path,required=True)
    data = parser.parse_args()
    report = probe(data)
    data.output.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(report)
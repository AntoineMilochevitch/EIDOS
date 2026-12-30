"""Short simulations with the same body, cues and random stream under swapped memories."""
import argparse
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace

import torch

from anticipation import Anticipation
from coping import Coping
from emotional_policy import EmotionalPolicy
from food_model import ROOT,load,restore
from ppo import LIFE_WIDTH,RecurrentPolicy
from probe_escape import CASES,N,SECONDS,branch,encounter
from rollout import Simulator


def assignment(cases,world,n):
    # Over n worlds each history encounters each condition exactly four times.
    counters = dict.fromkeys(CASES,0)
    slots = []
    for case in cases:
        slots.append((counters[case]+world)%n)
        counters[case] += 1
    return torch.tensor(slots)


def controlled_template(snapshot):
    world = json.loads(snapshot)
    for p in world["people"]:
        for trait in ("speed","strength","curiosity","impulsivity","fear","patience",
                      "sociability","pain","metabolism","lifespan"):
            p[trait] = world["people"][0][trait]
    return json.dumps(world)


def run(args):
    torch.set_num_threads(1)
    reference = load(ROOT/"runs/life/plan94a/day5.pt")
    source = {k:reference["mind"][k] for k in ("format","model","warning","validation")}
    actor = RecurrentPolicy(width=LIFE_WIDTH).eval()
    actor.load_state_dict(reference["model"])
    adapter = EmotionalPolicy("adaptive",reference["emotions"])
    advisor = restore(Anticipation(source).net,reference["mind"]["food"])
    advisor.coping = Coping()
    template = controlled_template(reference["world"])
    saved = load(args.snapshot)
    if saved["mind"].get("follow_through") or not saved["mind"].get("coping"):
        raise ValueError("Instantané de la variante A requis")
    ids = sorted(saved["mind"]["coping"])
    n = len(ids)
    if n<2:
        raise ValueError("Deux individus au minimum")
    weights = torch.stack([saved["emotions"]["private"][i] for i in ids])
    confidence = torch.stack([saved["mind"]["coping"][i]["weights"] for i in ids])
    zero = torch.zeros_like(weights)
    neutral = torch.zeros_like(confidence)
    modes = dict(own=(weights,confidence),neutral=(zero,neutral),private=(weights,neutral),
                 swap=(weights.roll(-1,0),confidence.roll(-1,0)))
    cfg = SimpleNamespace(affect=True, biography=True, emotion_policy="adaptive", persistent=True,
                          predictive=True, learners=N, population=N, show=False, worker=args.worker,
                          seed=args.seed, scenario="Normal")
    rows = []
    with tempfile.TemporaryDirectory(dir=ROOT/"runs") as tmp:
        folder = Path(tmp)
        sim = Simulator(cfg,folder)
        try:
            for j in range(n):
                seed = args.seed+j
                blob,cases = encounter(template,seed)
                slot = assignment(cases,j,n)
                (folder/"start.json").write_text(blob,encoding="utf-8")
                records = [dict(seed=seed,case=case,person=ids[i],donor=ids[(i+1)%n])
                           for case,i in zip(cases,slot.tolist())]
                for mode,(private,practice) in modes.items():
                    advisor.coping.begin(range(N))
                    for i,w in enumerate(practice[slot]):
                        advisor.coping.people[i]["weights"] = w
                    steps = []
                    first,data = branch(sim,actor,source,seed,advisor,True,adapter,
                                        private=private[slot],actions=steps)
                    trace = torch.stack(steps)
                    if mode=="own":
                        initial,baseline = first,trace
                    if not torch.equal(first,initial):
                        raise RuntimeError("Les états initiaux diffèrent")
                    different = (trace-baseline).abs().amax(-1)>1e-5
                    for i,row in enumerate(records):
                        row[mode] = dict(hit=bool(data["hit"][i]),bites=int(data["bites"][i]),
                            alarm=float(data["alarm"][i]),contact=int(data["contacts"][i]),
                            first=bool(different[0,i]),changed=bool(different[:,i].any()))
                rows.extend(records)
                print(seed,flush=True)
        finally:
            sim.close()
    report = {}
    for case in (*CASES,"all"):
        group = [r for r in rows if case=="all" or r["case"]==case]
        report[case] = dict(n=len(group))
        for mode in modes:
            report[case][mode] = {k:sum(r[mode][k] for r in group) for k in
                                  ("hit","bites","first","changed","contact")}
            report[case][mode]["alarm"] = sum(r[mode]["alarm"] for r in group)/len(group)
    result = dict(session=args.snapshot.parent.name,day=len(saved["history"]),people=ids,
                  seconds=SECONDS,summary=report,rows=rows)
    args.output.write_text(json.dumps(result,allow_nan=False)+"\n",encoding="utf-8")
    print(report["all"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("--seed",type=int,default=196000)
    parser.add_argument("--worker",type=int,default=178)
    parser.add_argument("--output",type=Path,required=True)
    run(parser.parse_args())
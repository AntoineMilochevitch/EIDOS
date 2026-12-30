"""Short paired encounters to separate exposure from the decision to flee."""
import argparse
import json
from pathlib import Path
import random
import tempfile
from types import SimpleNamespace

import torch

from anticipation import Anticipation
from food_model import load,restore
from emotional_policy import EmotionalPolicy,correction,features
from ppo import LIFE_WIDTH,RecurrentPolicy
from probe_imagination import arena,observation,N
from rollout import ROOT,Simulator

CASES = ("open","wall","tired","behind")
SECONDS = 8


def encounter(template,seed):
    blob,_ = arena(template,seed)
    world = json.loads(blob)
    world["berries"] = []
    rng = random.Random(seed+1)
    cases = list(CASES)*4
    rng.shuffle(cases)
    for i,(p,case) in enumerate(zip(world["people"],cases)):
        x,y = 16+(i%4)*32,16+(i//4)*32
        # Clear the food obstacles of the template, keeping the outer walls.
        for u in range(x-3,x+4):
            for v in range(y-3,y+4):
                world["cells"][128*v+u] = 0
        dx,dy = rng.choice([(1,0),(0,1),(-1,0),(0,-1)])
        facing = -1 if case=="behind" else 1
        p.update(heading=dict(x=facing*dx,y=facing*dy),energy=.8,water=.8,food=0,
                 stamina=.04 if case=="tired" else 1.)
        if case=="wall":
            for j in range(-2,3):
                world["cells"][(y-dy+j*dx)*128+x-dx+j*dy] = 2
        distance = rng.uniform(2.5,4.)
        pos = dict(x=x+.5+dx*distance,y=y+.5+dy*distance)
        world["beasts"].append(dict(pos=pos,home=pos,cooldown=0.,hunger=.9,rest=0.))
    return json.dumps(world,allow_nan=False),cases


@torch.no_grad()
def branch(sim,actor,source,seed,advisor,intervene,adapter,*,private=None,actions=None):
    mind = Anticipation(source)
    if advisor is not None:
        mind.external_hazards = advisor.hazards
    mind.begin(SECONDS,list(range(1,N+1)))
    state = actor.initial_state(N)
    current = sim.reset(seed)
    obs = observation(current)
    first = obs.clone()
    if not ((obs[:,39]>.5)|(obs[:,41:43].square().sum(1)>.1)).all():
        raise ValueError("Prédateur non détecté au départ")
    torch.manual_seed(seed)
    injuries,changes,contacts,alarm = torch.zeros(4,N)
    for t in range(SECONDS):
        if adapter is None:
            (verb,raw,*_),following = actor.step(obs,state)
        else:
            h,v,following = actor.encode(obs[:,None],state)
            logits,shift,*_ = adapter.motor.adjust(obs,actor.verb_logits(obs,h[:,0]))
            weights = adapter.shared.expand(N,-1,-1)
            if private is not None:
                weights = weights+private
            logits += correction(features(obs,True),weights)
            verb,raw,*_ = actor.sample(logits,h[:,0],v[:,0],motion_shift=shift)
        if intervene:
            keep = advisor.eligible(obs)
            if keep.any():
                slots = keep.nonzero().flatten().tolist() if private is not None else None
                recall = None
                if getattr(sim,"resilience",False):
                    recall = torch.from_numpy(current.obs[0][:,LIFE_WIDTH+6:LIFE_WIDTH+10])[keep]
                result = advisor.decide(mind.net,obs[keep],state[keep,0],verb[keep],raw[keep],slots,
                                        recall=recall,navigation=obs[keep].new_zeros((int(keep.sum()),9))
                                        if getattr(sim,"autonomy",False) else None)
                choice = result["index"]
                rows = torch.arange(len(choice))
                changes[keep] += (choice!=0).float()
                verb[keep] = result["verbs"][rows,choice]
                raw[keep] = result["moves"][rows,choice]
        if actions is not None:
            actions.append(torch.cat((verb[:,None],raw.tanh()*(verb<2)[:,None]),1))
        signal = mind.record(t,list(range(N)),obs,state[:,0],verb,raw)
        current,terminal = sim.step(verb,raw,signal)
        if len(terminal):
            raise RuntimeError("Décès inattendu en huit secondes")
        after = observation(current)
        injuries += (after[:,69]>(obs[:,69]-.2).clamp_min(0)+.03).float()
        contacts += after[:,55]
        alarm += after[:,121]/SECONDS
        obs,state = after,following
    return first,dict(hit=injuries>0,bites=injuries,changes=changes,contacts=contacts,alarm=alarm)


def run(args):
    torch.set_num_threads(1)
    source = load(ROOT/"runs/lewm/affects02/lewm-alert.pt")
    actor = RecurrentPolicy(width=LIFE_WIDTH).eval()
    actor.load_state_dict(source["actor"])
    saved = load(ROOT/"runs/life/adaptive40Normal42/day5.pt")
    template = saved["world"]
    adapter = EmotionalPolicy("adaptive",saved["emotions"]) if args.adaptive else None
    advisor = restore(Anticipation(source).net,load(args.planner))
    if args.coping:
        from coping import Coping
        advisor.coping = Coping()
    if advisor.hazards is None:
        raise ValueError("Le test nécessite un planificateur 9.3")
    variants = {("adaptive" if adapter else "gru"):(None,False),"fear":(advisor,False),"active":(advisor,True)}
    rows = []
    cfg = SimpleNamespace(autonomy=args.autonomy,resilience=args.resilience, affect=True, biography=True, emotion_policy="adaptive", persistent=True,
                          predictive=True, learners=N, population=N, show=False, worker=args.worker,
                          seed=args.seed, scenario="Normal")
    with tempfile.TemporaryDirectory(dir=ROOT/"runs") as tmp:
        folder = Path(tmp)
        sim = Simulator(cfg,folder)
        try:
            for seed in range(args.seed,args.seed+args.worlds):
                blob,cases = encounter(template,seed)
                (folder/"start.json").write_text(blob,encoding="utf-8")
                initial = None
                for name,(head,active) in variants.items():
                    first,data = branch(sim,actor,source,seed,head,active,adapter)
                    if initial is not None and not torch.equal(first,initial):
                        raise RuntimeError("États initiaux différents")
                    initial = first
                    for i,case in enumerate(cases):
                        rows.append(dict(seed=seed,person=i+1,case=case,mode=name,
                                         **{k:v[i].item() for k,v in data.items()}))
                print(seed,flush=True)
        finally:
            sim.close()
    report = {}
    for case in (*CASES,"all"):
        report[case] = {}
        for mode in variants:
            group = [r for r in rows if r["mode"]==mode and case in (r["case"],"all")]
            report[case][mode] = dict(n=len(group),hits=sum(r["hit"] for r in group),
                                      **{k:sum(r[k] for r in group)/len(group)
                                         for k in ("bites","changes","contacts","alarm")})
    args.output.write_text(json.dumps(dict(summary=report,rows=rows),allow_nan=False)+"\n",encoding="utf-8")
    print(report["all"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--autonomy",action="store_true",help="Tester l’évitement latéral 9.7 en arène sans besoin urgent")
    parser.add_argument("--resilience",action="store_true",help="Tester le lecteur et les décisions 9.6")
    parser.add_argument("--coping",action="store_true",help="Arbitrage 9.4 avec expérience individuelle initialement neutre")
    parser.add_argument("--adaptive",action="store_true",help="Appliquer les ajustements moteurs et affectifs communs de J5")
    parser.add_argument("--planner",type=Path,default=ROOT/"runs/imagination/hazard03/planner.pt")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--seed",type=int,default=195000)
    parser.add_argument("--worlds",type=int,default=16)
    parser.add_argument("--worker",type=int,default=151)
    args = parser.parse_args()
    if args.autonomy and not args.resilience:
        parser.error("--autonomy nécessite --resilience")
    if args.resilience and not args.coping:
        parser.error("--resilience nécessite --coping")
    if args.worlds<1 or args.seed<1 or args.seed+args.worlds>1000000:
        parser.error("Graine ou nombre de cartes incorrect")
    run(args)
"""Counterfactual food trials in temporary copies of a Unity world."""
import argparse
import json
import math
from pathlib import Path
import random
import tempfile
from types import SimpleNamespace

import torch

from anticipation import Anticipation
from food_model import OUTCOMES, load, restore, targets, stock
from imagination import imagine, utility
from lewm import HORIZON, INDICES
from ppo import LIFE_WIDTH, RecurrentPolicy
from rollout import Simulator, ROOT

CASES = ("visible","barrier","hidden","near","carried","empty","sated","thirsty")
N = 16


def arena(template, seed):
    """Use only the saved rules and initial traits. No memories or experiment labels as inputs."""
    w = json.loads(template)
    rng = random.Random(seed)
    w.update(seed=seed, state=seed, living=N, tick=0, weather=0, interventions=[],
             berries=[], shores=[], stumps=[], beasts=[], grazers=[], camps=[],
             cells=[0]*16384, biomes=[0]*16384, shallow=[False]*16384)
    w["profile"].update(heat=0, rain=0)
    w["rules"].update(infectionRisk=0)
    for x in range(128):
        for y in range(128):
            if x%32 in (0,31) or y%32 in (0,31):
                w["cells"][x+y*128] = 2
    cases = list(CASES)*2
    rng.shuffle(cases)
    people = []
    for i,case in enumerate(cases):
        x,y = 16+32*(i%4),16+32*(i//4)
        angle = rng.randrange(4)*math.pi/2
        if case not in ("barrier","hidden"):
            angle += rng.uniform(-.7,.7)
        dx,dy = math.cos(angle),math.sin(angle)
        pos = dict(x=x+.5,y=y+.5)
        traits = {k:w["people"][i][k] for k in ("speed","strength","curiosity","impulsivity","fear",
                   "pain","patience","sociability","metabolism","lifespan")}
        p = dict(**traits, id=i+1, pos=pos, heading=dict(x=dx,y=dy), age=21,
                 story=dict(episodes=[]), mood={}, alive=True, jobTarget=-1,
                 health=1,rest=.91,stamina=1,safety=1,food=int(case=="carried"),
                 water=.18 if case=="thirsty" else .85,
                 energy=.88 if case=="sated" else rng.uniform(.22,.42))
        people.append(p)
        if case not in ("empty","carried"):
            distance = rng.uniform(.7,1.35) if case=="near" else rng.uniform(3.2,4.4)
            w["berries"].append(dict(pos=dict(x=pos["x"]+distance*dx,y=pos["y"]+distance*dy),fruit=4))
        if case in ("barrier","hidden"):
            # A water tile blocks movement but transmits sight. Rock also blocks sight.
            w["cells"][x+round(2*dx)+128*(y+round(2*dy))] = 3 if case=="barrier" else 2
    w["people"] = people
    return json.dumps(w,allow_nan=False), cases


def observation(decisions):
    packet = torch.from_numpy(decisions.obs[0])
    if not torch.equal(packet[:,-1], torch.arange(1,N+1)):
        raise RuntimeError("Ordre des personnes inattendu dans l'arène")
    return packet[:,:LIFE_WIDTH].clone()


def check_cases(obs, cases):
    for x,c in zip(obs,cases):
        if (bool(x[37]) != (c not in ("empty","carried","hidden")) or
                bool(x[89]) != (c=="near") or bool(stock(x)) != (c=="carried") or x[40] > .5):
            raise RuntimeError(f"Arène incorrecte pour {c}, signaux {x[[10,37,40,89]].tolist()}")


@torch.no_grad()
def branch(sim, actor, mind, head, seed, first=None, steps=HORIZON, replan=False):
    obs = observation(sim.reset(seed))
    state = actor.initial_state(N)
    rows = [obs]
    mind.begin(steps,list(range(1,N+1)))
    torch.manual_seed(seed)
    for t in range(steps):
        (verb, raw, *_), following = actor.step(obs,state)
        if not t:
            initial = imagine(mind.net,head,obs,state[:,0],verb,raw)
        if replan or (not t and first is not None):
            result = initial if not t else imagine(mind.net,head,obs,state[:,0],verb,raw)
            ix = result["index"] if replan else torch.full_like(verb,first)
            # Never execute a masked action, even for an experiment.
            batch = torch.arange(N)
            ix = torch.where(result["valid"][batch,ix],ix,0)
            verb,raw = result["verbs"][batch,ix], result["moves"][batch,ix]
        signal = mind.record(t, list(range(N)), obs, state[:,0], verb, raw)
        current, ended = sim.step(verb,raw,signal)
        if len(ended):
            raise RuntimeError("Décès inattendu dans une expérience courte")
        obs = observation(current)
        rows.append(obs)
        state = following
    return torch.stack(rows,1), initial


def tally(trace):
    food = trace[:,:,0] + trace[:,:,111]
    return dict(contacts=trace[:,1:,55].sum(1), reach=trace[:,:,89].amax(1), stock_gain=(stock(trace).diff(dim=1)>.05).any(1),
                meal=(food.diff(dim=1)>.05).any(1), food_change=food[:,-1]-food[:,0],
                valence=trace[:,-1,127]-trace[:,0,127])


def trial(sim, directory, template, seed, actor, mind, head):
    blob,cases = arena(template,seed)
    (directory/"start.json").write_text(blob,encoding="utf-8")
    factual, result = branch(sim,actor,mind,head,seed,steps=15)
    check_cases(factual[:,0],cases)
    alternatives = [factual[:,:HORIZON+1]]
    for j in range(1,result["verbs"].shape[1]):
        if not result["valid"][:,j].any():
            alternatives.append(alternatives[0])
            continue
        path, same = branch(sim,actor,mind,head,seed,first=j)
        if (not torch.equal(path[:,0],factual[:,0]) or not torch.equal(same["moves"],result["moves"])
                or not torch.equal(same["verbs"],result["verbs"])):
            raise RuntimeError("Les branches ne partagent pas le même état initial")
        alternatives.append(path)
    planned, _ = branch(sim,actor,mind,head,seed,steps=15,replan=True)
    t = torch.stack(alternatives,1)
    actual = targets(t.flatten(0,1)).reshape(N,-1,len(OUTCOMES))
    effect = (t[:,:,-1]-t[:,:,0])[:,:,INDICES]
    value = utility(factual[:,0],actual,effect)
    before, after = tally(factual), tally(planned)
    rows = []
    for i,c in enumerate(cases):
        chosen = int(result["index"][i])
        mask = result["valid"][i]
        observed, predicted = value[i,mask],result["scores"][i,mask]
        a,b = torch.triu_indices(len(observed),len(observed),offset=1)
        gap = observed[a]-observed[b]
        clear = gap.abs() > .025
        wins = (predicted[a]-predicted[b])*gap > 0
        rows.append(dict(case=c,seed=seed,person=i+1, valid=int(mask.sum()), branch=chosen,
                         preferred=int(result["verbs"][i,chosen]), initial=int(result["verbs"][i,0]),
                         predicted_advantage=float(result["scores"][i,chosen]-result["scores"][i,0]),
                         realized_advantage=float(value[i,chosen]-value[i,0]),
                         comparisons=int(clear.sum()), correct=int((clear & wins).sum()),
                         baseline={k:float(v[i]) for k,v in before.items()},
                         planned={k:float(v[i]) for k,v in after.items()}))
    return rows


def summary(rows):
    groups = {}
    for c in CASES:
        items = [r for r in rows if r["case"]==c]
        n = len(items)
        comparisons = sum(r["comparisons"] for r in items)
        groups[c] = dict(n=n, changed=sum(r["branch"]!=0 for r in items),
                         rank=sum(r["correct"] for r in items)/comparisons if comparisons else None,
                         comparisons=comparisons,
                         advantage=sum(r["realized_advantage"] for r in items)/n)
        for key in ("baseline","planned"):
            groups[c][key] = {k:sum(r[key][k] for r in items)/n for k in items[0][key]}
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init",type=Path,default=ROOT/"runs/lewm/affects02/lewm-alert.pt")
    parser.add_argument("--head",type=Path,default=ROOT/"runs/imagination/food-v4.pt")
    parser.add_argument("--template",type=Path,default=ROOT/"runs/life/adaptive40Normal42/day5.pt")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--worker",type=int,default=34)
    parser.add_argument("--worlds",type=int,default=16)
    parser.add_argument("--seed",type=int,default=91000)
    args = parser.parse_args()
    if args.worlds<1 or args.seed<1 or args.seed+args.worlds>1000000:
        parser.error("Nombre de mondes ou graine incorrecte")
    torch.set_num_threads(1)
    source = load(args.init)
    actor = RecurrentPolicy(width=LIFE_WIDTH).eval()
    actor.load_state_dict(source["actor"])
    mind = Anticipation(source)
    head = restore(mind.net,load(args.head))
    template = load(args.template)["world"]
    cfg = SimpleNamespace(affect=True, biography=True, emotion_policy="adaptive", persistent=True,
                          predictive=True, learners=N, population=N, show=False, worker=args.worker,
                          seed=args.seed, scenario="Normal")
    rows = []
    with tempfile.TemporaryDirectory(dir=ROOT/"runs") as tmp:
        folder = Path(tmp)
        sim = Simulator(cfg,folder)
        try:
            for i in range(args.worlds):
                rows.extend(trial(sim,folder,template,args.seed+i,actor,mind,head))
                print(f"{i+1}/{args.worlds}",flush=True)
        finally:
            sim.close()
    groups = summary(rows)
    for c,g in groups.items():
        print(c,g["changed"],g["rank"],g["advantage"],g["baseline"]["meal"],g["planned"]["meal"])
    args.output.parent.mkdir(exist_ok=True,parents=True)
    args.output.write_text(json.dumps(dict(groups=groups,rows=rows),indent=2,allow_nan=False)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
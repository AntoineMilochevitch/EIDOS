"""Paired, frozen-policy assay. Change only private weights, never a live checkpoint."""
import argparse
import json
from pathlib import Path

import torch

from anticipation import Anticipation
from coping import opportunities,regulate
from emotional_policy import EmotionalPolicy,correction,features
from food_model import ROOT,load
from ppo import LIFE_WIDTH,RecurrentPolicy
from sequence_planner import needs

GROUPS = ("threat","conflict","after_alarm","calm")
DAYS = (5,10)


def panel(folder,per_group,seed):
    """Two independent panels of maps, each including Normal, Hunt and Drought."""
    files = sorted(folder.glob("map-*.pt"))
    if len(files)!=6:
        raise ValueError("Six cartes de test attendues")
    rng = torch.Generator().manual_seed(seed)
    contexts,groups,halves = [],[],[]
    for half in range(2):
        pools = [[] for _ in GROUPS]
        for path in files[3*half:3*half+3]:
            data = load(path)
            valid = data["live"]
            obs = data["obs"][valid]
            danger,water = needs(obs)
            goal = opportunities(obs) | water
            alarm = obs[:,121]>=.25
            masks = (danger & ~goal,danger & goal,~danger & goal & alarm,~danger & goal & ~alarm)
            for group,mask in enumerate(masks):
                pools[group].append(torch.cat((obs[mask],data["hidden"][valid][mask]),1))
        for group,records in enumerate(pools):
            pool = torch.cat(records)
            if not len(pool):
                raise ValueError(f"Groupe absent {GROUPS[group]}")
            chosen = pool[torch.randperm(len(pool),generator=rng)[:per_group]]
            contexts.append(chosen)
            groups.extend([group]*len(chosen))
            halves.extend([half]*len(chosen))
    return torch.cat(contexts),torch.tensor(groups),torch.tensor(halves)


def histories(folders):
    rows = []
    private,associations = [],[]
    for folder in folders:
        for day in DAYS:
            saved = load(folder/f"day{day}.pt")
            if len(saved["history"])!=day or saved["settings"]["emotion_policy"]!="adaptive":
                raise ValueError(f"Instantané incompatible {folder}, J{day}")
            mem = saved["mind"]
            if not mem["execute_plan"] or "coping" not in mem or mem.get("follow_through"):
                raise ValueError("Utiliser la variante 9.4 A active")
            agents = {p["id"]:p for p in json.loads(saved["world"])["people"] if p["alive"]}
            if set(agents)!=set(mem["coping"]) or not agents:
                raise ValueError("Cohorte incomplète ou insuffisante")
            for pid in sorted(agents):
                assoc = mem["coping"][pid]["weights"]
                weights = saved["emotions"]["private"][pid]
                rows.append(dict(run=folder.name,day=day,person=pid,bites=agents[pid]["bites"],
                                 walk=float(assoc[0]),run_weight=float(assoc[1]),
                                 private_norm=float(weights.norm())))
                private.append(weights)
                associations.append(assoc)
    return rows,torch.stack(private),torch.stack(associations)


def replay(cache,indices,weights):
    """Score the same simulated consequences for different private histories."""
    get = lambda k:cache[k][indices]
    obs = get("obs")
    result = dict(verbs=get("verbs"),valid=get("valid"),drink_start=get("start"))
    if "navigation" in cache:
        result["navigation"] = get("navigation")
    if "recall" in cache:
        result.update(moves=get("moves"),recall=get("recall"))
    index,_,_,_ = regulate(obs,result,get("p"),get("sd"),get("base"),get("future"),
                           get("uncertainty"),weights,*needs(obs))
    verb = result["verbs"][torch.arange(len(index)),index]
    # The sampled heading is common to every identity. Other headings have fixed indices.
    return verb*32 + torch.where(verb<2,index,0)


@torch.no_grad()
def decisions(source,context,private,associations,seed,draws,*,resilience=False,autonomy=False):
    torch.manual_seed(seed)
    actor = RecurrentPolicy(width=LIFE_WIDTH).eval()
    actor.load_state_dict(source["model"])
    adapter = EmotionalPolicy("adaptive",source["emotions"])
    mind = Anticipation(source["mind"])
    planner = mind.imagination.planner
    obs,hidden = context[:,:LIFE_WIDTH],context[:,LIFE_WIDTH:]
    if not planner.eligible(obs).all():
        raise ValueError("Un contexte ne relève pas de la planification")
    state = actor.initial_state(len(obs))
    state[:,0] = hidden
    h = actor.encode(obs[:,None],state)[0][:,0]
    logits,shift,*_ = adapter.motor.adjust(obs,actor.verb_logits(obs,h))
    f = features(obs,True)
    # Row zero carries the common policy only. The same noise is used in each comparison.
    residual = torch.cat((torch.zeros_like(private[:1]),private))
    proposals = logits[None]+torch.stack([correction(f,adapter.shared+w) for w in residual])
    tv = (proposals[1:].softmax(-1)-proposals[0].softmax(-1)).abs().sum(-1)*.5
    noise = -torch.empty(draws,len(obs),24).exponential_().log()
    verbs = (proposals[:,None]+noise[None]).argmax(-1).flatten(1)
    raw = actor.direction(h)+shift
    raw = (raw[None]+torch.randn(draws,*raw.shape)*actor.log_std.clamp(-2.5,.5).exp()).flatten(0,1)
    obs,hidden = obs.repeat(draws,1),hidden.repeat(draws,1)
    # Only the initial verb depends on the private policy. Simulate each unique
    # (context, proposal) once. All subsequent rankings call the production arbiter.
    keys,mapping = torch.unique(verbs+24*torch.arange(len(obs)),return_inverse=True)
    mapping = mapping.reshape_as(verbs)
    parts = []
    for batch in keys.split(48):
        i = batch//24
        captured = {}
        recall = obs.new_zeros(len(i),4) if resilience else None
        navigation = obs.new_zeros(len(i),9) if autonomy else None
        ref = planner.decide(mind.net,obs[i],hidden[i],batch%24,raw[i],capture=captured,
                             recall=recall,navigation=navigation)
        if autonomy:
            if not resilience or not needs(obs[i])[0].all():
                raise ValueError("Le test de fuite 9.7 requiert une alerte actuelle")
            captured["navigation"] = navigation
        if resilience:
            captured.update(moves=ref["moves"],recall=recall)
        idx = ref["index"]
        v = ref["verbs"][torch.arange(len(i)),idx]
        code = v*32+torch.where(v<2,idx,0)
        if not torch.equal(code,replay(captured,torch.arange(len(i)),torch.zeros(len(i),24))):
            raise AssertionError("Rejeu différent du calcul direct")
        parts.append(captured)
    cache = {k:torch.cat([p[k] for p in parts]) for k in parts[0]}
    def rank(ids,w):
        return torch.cat([replay(cache,b,w.expand(len(b),-1)) for b in ids.split(512)])
    zero = torch.zeros(24)
    neutral = rank(mapping[0],zero)
    own,policy,practice = [],[],[]
    for ids,w in zip(mapping[1:],associations):
        own.append(rank(ids,w))
        policy.append(rank(ids,zero))
        practice.append(rank(mapping[0],w))
    details = {}
    if resilience:
        from threat_learning import cues
        bearing = cues(obs)[0]
        approach = []
        for ids,codes in zip(mapping[1:],own):
            movement = cache["moves"][ids,codes%32].tanh()
            approach.append((movement*bearing).sum(1)*(codes//32<2))
        details["approach"] = torch.stack(approach)
    return dict(**details,own=torch.stack(own),policy=torch.stack(policy),practice=torch.stack(practice),
                neutral=neutral,initial=verbs[1:],tv=tv.repeat(1,draws))


def rate(values):
    return float(values.double().mean())


def pairs(x,y):
    return (x[:,None]!=y[None]).double().mean(-1)


def offdiag(matrix):
    return rate(matrix[~torch.eye(len(matrix),dtype=torch.bool)])


def stability(before,after,seed):
    # Same contexts and shared weights across days. Each null permutation exchanges
    # complete histories between people, never independent observation rows.
    d = pairs(before,after)
    n = len(d)
    if n<2:
        raise ValueError("Deux survivants communs sont nécessaires")
    same = rate(d.diag())
    other = offdiag(d)
    rng = torch.Generator().manual_seed(seed)
    perm = torch.rand(4999,n,generator=rng).argsort(1)
    null = d[torch.arange(n),perm].mean(1)
    return dict(n=n,same=same,other=other,advantage=other-same,
                permutation_p=(1+int((null<=same+1e-12).sum()))/(1+len(null)))


def summarize(rows,actions,groups,halves,seed):
    a = actions
    neutral = a["neutral"]
    masks = {name:groups==k for k,name in enumerate(GROUPS)}
    masks.update(all=groups>=0,danger=groups<2)
    for i,row in enumerate(rows):
        own = a["own"][i]
        row.update(impact=rate(own!=neutral),coping_effect=rate(own!=a["policy"][i]),
                   private_effect=rate(own!=a["practice"][i]),tv=rate(a["tv"][i]),
                   running=rate(own[masks["danger"]]//32==1),
                   sprint_effect=rate(own[masks["danger"]]//32==1)-rate(neutral[masks["danger"]]//32==1),
                   danger_impact=rate(own[masks["danger"]]!=neutral[masks["danger"]]),
                   food=rate(torch.isin(own[masks["conflict"]]//32,torch.tensor([2,3,4,15]))))
        for half in range(2):
            mask = masks["danger"] & (halves==half)
            row[f"run_delta_{half}"] = rate(own[mask]//32==1)-rate(neutral[mask]//32==1)
    report = {}
    for run in sorted({r["run"] for r in rows}):
        day = {d:{r["person"]:i for i,r in enumerate(rows) if r["day"]==d and r["run"]==run} for d in DAYS}
        common = sorted(day[5].keys() & day[10].keys())
        ix,iy = ([day[d][pid] for pid in common] for d in DAYS)
        data = dict(n5=len(day[5]),n10=len(day[10]),groups={},stability={})
        if len(common)<2:
            data["excluded"] = "Moins de deux survivants communs"
            report[run] = data
            continue
        for name,mask in masks.items():
            own = a["own"][iy][:,mask]
            data["groups"][name] = dict(conditions=int(mask.sum()),neutral=rate(own!=neutral[mask]),
                private=rate(own!=a["practice"][iy][:,mask]),coping=rate(own!=a["policy"][iy][:,mask]),
                exchanged=offdiag(pairs(own,own)),verbs=offdiag(pairs(own//32,own//32)),
                initial=offdiag(pairs(a["initial"][iy][:,mask],a["initial"][iy][:,mask])))
        for kind in ("own","policy","practice"):
            data["stability"][kind] = stability(a[kind][ix],a[kind][iy],seed)
        # Compare change in sprint rates on independent sets of maps across days.
        x = torch.tensor([rows[i]["run_delta_0"] for i in ix])
        y = torch.tensor([rows[i]["run_delta_1"] for i in iy])
        data["sprint_correlation"] = float(torch.corrcoef(torch.stack((x,y)))[0,1]) if x.std()>0 and y.std()>0 else None
        report[run] = data
    return report


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders",nargs="+",type=Path)
    parser.add_argument("--reference",type=Path,default=ROOT/"runs/life/plan94a/day5.pt")
    parser.add_argument("--maps",type=Path,default=ROOT/"runs/lewm/test93")
    parser.add_argument("--seed",type=int,default=95)
    parser.add_argument("--draws",type=int,default=4)
    parser.add_argument("--per-group",type=int,default=160)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    if args.per_group<1 or args.draws<1 or len({p.name for p in args.folders})!=len(args.folders):
        parser.error("Taille ou populations invalides")
    torch.set_num_threads(2)
    profiles,weights,memory = histories(args.folders)
    x,g,h = panel(args.maps,args.per_group,args.seed)
    print("Profiles",len(profiles),"contexts",len(x),flush=True)
    a = decisions(load(args.reference),x,weights,memory,args.seed,args.draws)
    report = summarize(profiles,a,g.repeat(args.draws),h.repeat(args.draws),args.seed)
    result = dict(reference=args.reference.parent.name,seed=args.seed,draws=args.draws,
                  contexts=len(x),groups={name:int((g==i).sum()) for i,name in enumerate(GROUPS)},
                  sessions=report,profiles=profiles)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    for run,data in report.items():
        print(run,data["groups"].get("all"),data["stability"].get("own"),flush=True)
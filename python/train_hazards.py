"""Fit population priors for actual bite and hydration events on independent maps."""
import argparse
import json
from pathlib import Path

import torch
import torch.nn.functional as F

from food_model import ROOT,load
from hazards import HazardHead,TARGETS,examples,features,drink_counts
from lewm import LeWM
from train import atomic
from train_sequence import calibration


@torch.no_grad()
def dataset(paths,net,device):
    parts = []
    for path in paths:
        trace = load(path)
        x,a,y,fatal = examples(trace)
        parts.append((features(net,x,a),y,fatal,x[:,39]>.5))
    return tuple(torch.cat(group).to(device) for group in zip(*parts))


@torch.no_grad()
def evaluate(models,data):
    x,y,fatal,seen = data
    p = torch.stack([head(x).sigmoid() for head in models]).mean(0)
    report = dict(count=len(y),fatal=int(fatal.sum()),visible=int(seen.sum()))
    for i,name in enumerate(TARGETS):
        target = y[:,i]
        prob = p[:,i]
        base = target.var(unbiased=False)
        row = calibration(prob[:,None],target[:,None])[0]
        row.update(positives=int(target.sum()),skill=1-row["brier"]/float(base) if base>0 else None)
        if i==1:
            alarm = prob>=.20
            hit = int((alarm & target.bool()).sum())
            row.update(alerts=int(alarm.sum()),hits=hit,precision=hit/max(1,int(alarm.sum())),
                       recall=hit/max(1,int(target.sum())),fatal_alerts=int((alarm & fatal).sum()),
                       seen_precision=float(target[seen].mean()) if seen.any() else None,
                       seen_recall=float(target[seen].sum()/target.sum()) if target.sum()>0 else None)
        report[name] = row
    return report


def fit_drinking(planner,metadata,partitions):
    counts = {name:sum(drink_counts(load(p)) for p in paths) for name,paths in partitions.items()}
    train = counts["train"]
    prob = (train[:,1]+1)/(train.sum(1)+2)
    planner["hazards"]["drink_start"] = prob
    metadata["drink_start"] = {"probabilities":prob.tolist()}
    for name,table in counts.items():
        accepted = prob>.60
        metadata["drink_start"][name] = dict(count=int(table.sum()),starts=int(table[:,1].sum()),
            predicted=int(table[accepted].sum()),correct=int(table[accepted,1].sum()))


def run(cfg):
    torch.manual_seed(93)
    torch.set_num_threads(2)
    net = LeWM().eval().requires_grad_(False)
    source = load(cfg.lewm)
    net.load_state_dict(source["model"])
    planner = load(cfg.planner)
    frozen = {k:v for k,v in net.state_dict().items() if not k.startswith("readout.")}
    if planner["format"]!="EidosSequence1" or any(not torch.equal(v,planner["frozen"][k]) for k,v in frozen.items()):
        raise ValueError("Planificateur 9.2 incompatible")
    for folder in (cfg.maps,cfg.test):
        actor = load(folder/"actor.pt")
        if any(not torch.equal(v,actor[k]) for k,v in source["actor"].items()):
            raise ValueError("GRU de collecte incompatible")
    paths = sorted(cfg.maps.glob("map-*.pt"))
    external = sorted(cfg.test.glob("map-*.pt"))
    if len(paths)<9 or not external or len(set(p.stem for p in paths+external))!=len(paths+external):
        raise ValueError("Cartes absentes ou dupliquées")
    split = len(paths)*2//3
    partitions = dict(train=paths[:split],validation=paths[split:],test=external)
    folder = cfg.output
    folder.mkdir(exist_ok=False,parents=True)
    metadata = dict(maps={k:[p.stem for p in v] for k,v in partitions.items()},
                    device=cfg.device,epochs=cfg.epochs,history=[],selected=[])
    if cfg.device=="cuda":
        metadata["gpu"] = torch.cuda.get_device_name()
    x,y,fatal,_ = dataset(paths[:split],net,cfg.device)
    val = dataset(paths[split:],net,cfg.device)
    metadata.update(windows=len(x),terminal_attacks=int(fatal.sum()),positives=y.sum(0).tolist())
    print(cfg.device,len(x),metadata["positives"],"fatal",int(fatal.sum()),flush=True)
    ensemble = []
    for member in range(3):
        model = HazardHead().to(cfg.device)
        model.center.copy_(x.mean(0))
        model.scale.copy_(x.std(0).clamp_min(.08))
        opt = torch.optim.AdamW(model.parameters(),lr=.002)
        best = float("inf")
        chosen = None
        for epoch in range(1,cfg.epochs+1):
            total = torch.zeros((),device=cfg.device)
            model.train()
            for ids in torch.randperm(len(x),device=cfg.device).split(1024):
                loss = F.binary_cross_entropy_with_logits(model(x[ids]),y[ids])
                opt.zero_grad(set_to_none=True)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
                opt.step()
                total += loss.detach()*len(ids)
            model.eval()
            with torch.no_grad():
                score = float(F.binary_cross_entropy_with_logits(model(val[0]),val[1]))
            if score < best:
                best = score
                chosen = {k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
                selected = epoch
            metadata["history"].append(dict(member=member+1,epoch=epoch,train=float(total/len(x)),validation=score))
        if chosen is None:
            raise FloatingPointError("Aucune validation finie")
        model.load_state_dict(chosen)
        ensemble.append(model.eval())
        metadata["selected"].append(selected)
        print("member",member+1,selected,best,flush=True)
    metadata["validation"] = evaluate(ensemble,val)
    metadata["test"] = evaluate(ensemble,dataset(external,net,cfg.device))
    planner["hazards"] = dict(targets=list(TARGETS),models=[
        {k:v.cpu() for k,v in m.state_dict().items()} for m in ensemble])
    planner["format"] = "EidosSequence2"
    if not cfg.no_drink_start:
        fit_drinking(planner,metadata,partitions)
    planner["mobility"] = cfg.mobility
    metadata["mobility"] = planner["mobility"]
    atomic(folder/"metrics.json",lambda p:p.write_text(json.dumps(metadata,indent=2,allow_nan=False)+"\n",encoding="utf-8"))
    atomic(folder/"planner.pt",lambda p:torch.save(planner,p))
    print(folder,metadata["test"]["bite_5s"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--maps",type=Path,default=ROOT/"runs/lewm/labels93")
    parser.add_argument("--test",type=Path,default=ROOT/"runs/lewm/test93")
    parser.add_argument("--lewm",type=Path,default=ROOT/"runs/lewm/affects02/lewm-alert.pt")
    parser.add_argument("--planner",type=Path,default=ROOT/"runs/imagination/sequence01/planner.pt")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--mobility",action="store_true",help="Tester le coût expérimental des obstacles")
    parser.add_argument("--no-drink-start",action="store_true",help="Désactiver l’estimation de démarrage du geste")
    parser.add_argument("--epochs",type=int,default=20)
    parser.add_argument("--device",choices=("cpu","cuda"),default="cuda" if torch.cuda.is_available() else "cpu")
    run(parser.parse_args())
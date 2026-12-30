"""Train an ensemble on the waking experience available at deep sleep."""
import argparse
import json
from pathlib import Path

import torch

from food_model import ROOT,load
from lewm import LeWM,HORIZON,LATENT
from sequence_model import SequenceHead, CUES, LABELS, CONTACT, initial, rollout, windows
from train import atomic


@torch.no_grad()
def dataset(paths,net,sleep,device):
    parts = []
    for path in paths:
        x,a,y,masks = windows(load(path),sleep)
        context = initial(net,x)
        parts.append((context,rollout(net,context,a),y,masks))
    return tuple(torch.cat(group).to(device) for group in zip(*parts))


def calibration(p,y):
    # Equal-width probability bins, one reliability estimate per horizon.
    rows = []
    for prob,truth in zip(p.T,y.T):
        bins = (prob*10).long().clamp(0,9)
        error = torch.zeros(10,device=p.device).scatter_add_(0,bins,prob-truth)
        rows.append(dict(predicted=float(prob.mean()),observed=float(truth.mean()),
                         brier=float((prob-truth).square().mean()),ece=float(error.abs().sum()/len(prob))))
    return rows


@torch.no_grad()
def evaluate(models,data,report_calibration=True):
    x,steps,y,masks = data
    values = []
    for a,b in zip(x.split(2048),steps.split(2048)):
        predictions = [net.decode(net(b,net.begin(a))[0]) for net in models]
        values.append(torch.stack(predictions).mean(0))
    p = torch.cat(values)
    baseline = torch.zeros_like(y)
    baseline[:,:,CONTACT] = x[:,LATENT+CUES.index(55),None]
    baseline[:,:,CONTACT+1] = ((x[:,LATENT+CUES.index(39)]>.5) |
        (x[:,LATENT+CUES.index(41)].square()+x[:,LATENT+CUES.index(42)].square()>.1))[:,None]
    mae = (p-y).abs().mean(0)
    mse = (p-y).square().mean(0)
    persistence = (baseline-y).square().mean(0)
    skill = 1-mse/persistence.clamp_min(1e-8)
    names = (*LABELS,"contact","threat")
    diagnostics = {}
    if report_calibration:
        diagnostics["calibration"] = {name:calibration(p[:,:,i],y[:,:,i])
                                      for i,name in enumerate(("contact","threat"),CONTACT)}
    return dict(**diagnostics,count=len(y), loss=float((mse/persistence.clamp_min(.0001)).mean()),
                skill={name:[round(z,6) for z in v] for name,v in zip(names,skill.T.tolist())},
                mae={name:v for name,v in zip(names,mae.T.tolist())})


def run(cfg):
    device = torch.device(cfg.device)
    torch.manual_seed(cfg.seed)
    torch.set_num_threads(2)
    src = load(cfg.lewm)
    food = load(cfg.food)
    net = LeWM().eval().requires_grad_(False)
    net.load_state_dict(src["model"])
    frozen = {k:v for k,v in net.state_dict().items() if not k.startswith("readout.")}
    if any(not torch.equal(v,food["frozen"][k]) for k,v in frozen.items()):
        raise ValueError("LeWM et la tête alimentaire n'ont pas les mêmes représentations")
    folder = cfg.output
    folder.mkdir(exist_ok=False,parents=True)
    metadata = dict(device=str(device), gpu=torch.cuda.get_device_name(device) if device.type=="cuda" else None,
                    seed=cfg.seed, members=cfg.members, epochs=cfg.epochs, horizon=HORIZON, history=[])
    def report(status):
        metadata["status"] = status
        atomic(folder/"metrics.json",lambda p:p.write_text(json.dumps(metadata,indent=2,allow_nan=False)+"\n",encoding="utf-8"))
    report("Chargement")
    print("Device",device,metadata["gpu"],flush=True)
    sources = {}
    for parent in (cfg.lewm.parent,cfg.extra,cfg.test):
        actor = load(parent/"actor.pt")
        if any(not torch.equal(v,actor[k]) for k,v in src["actor"].items()):
            raise ValueError(f"GRU incompatible dans {parent}")
        for path in parent.glob("map-*.pt"):
            if path.stem in sources:
                raise ValueError("Graine dupliquée")
            sources[path.stem] = path
    tr,va,te = (food[k] for k in ("train_maps","validation_maps","test_maps"))
    external = sorted(path.stem for path in cfg.test.glob("map-*.pt"))
    if not all((tr,va,te,external)) or len(set(tr+va+te+external))!=len(tr+va+te+external):
        raise ValueError("Groupes de cartes invalides")
    metadata.update(train_maps=tr,validation_maps=va,test_maps=te,external_maps=external)
    train = dataset([sources[k] for k in tr],net,True,device)
    val = dataset([sources[k] for k in va],net,False,device)
    x,steps,y,masks = train
    metadata.update(windows=len(x),validation_windows=len(val[0]))
    print(len(x),"windows",len(val[0]),"validation",flush=True)
    ensemble, checkpoints = [], []
    for member in range(cfg.members):
        model = SequenceHead().to(device)
        model.center.copy_(x.mean(0))
        model.scale.copy_(x.std(0).clamp_min(.08))
        model.magnitude.copy_(y[:,:,:CONTACT].square().mean((0,1)).sqrt().clamp_min(.02))
        opt = torch.optim.AdamW(model.parameters(),lr=.002)
        best = float("inf")
        chosen = None
        for epoch in range(cfg.epochs):
            model.train()
            loss_sum = torch.zeros((),device=device)
            for ids in torch.randperm(len(x),device=device).split(1024):
                loss = model.loss(x[ids],steps[ids],y[ids],masks[ids])
                opt.zero_grad(set_to_none=True)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
                opt.step()
                loss_sum += loss.detach()*len(ids)
            model.eval()
            score = evaluate([model],val,report_calibration=False)["loss"]
            if score < best:
                best = score
                chosen = {k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
                selected = epoch+1
                atomic(folder/f"member-{member+1}.pt",lambda p:torch.save(chosen,p))
            metadata["history"].append(dict(member=member+1,epoch=epoch+1,train=float(loss_sum/len(x)),
                                             validation=score,best=best))
            report("Entraînement")
            if epoch % 5 == 0 or epoch+1 == cfg.epochs:
                print(f"member {member+1} epoch {epoch+1} validation {score:.4f}",flush=True)
        if chosen is None:
            raise FloatingPointError("Aucune validation finie")
        model.load_state_dict(chosen)
        checkpoints.append(chosen)
        ensemble.append(model.eval())
        metadata.setdefault("selected_epochs",[]).append(selected)
    metadata["validation"] = evaluate(ensemble,val)
    metadata["test"] = evaluate(ensemble,dataset([sources[k] for k in te],net,False,device))
    metadata["external"] = evaluate(ensemble,dataset([sources[k] for k in external],net,False,device))
    state = dict(format="EidosSequence1",labels=list(LABELS),members=checkpoints,
                 frozen=frozen,validation=metadata["validation"],food=food)
    atomic(folder/"planner.pt",lambda p:torch.save(state,p))
    report("Terminé")
    print(folder/"planner.pt",flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lewm",type=Path,default=ROOT/"runs/lewm/affects02/lewm-alert.pt")
    parser.add_argument("--food",type=Path,default=ROOT/"runs/imagination/food-v4.pt")
    parser.add_argument("--extra",type=Path,default=ROOT/"runs/lewm/affects01")
    parser.add_argument("--test",type=Path,default=ROOT/"runs/lewm/test_affects")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--device",choices=("cpu","cuda"),default="cuda" if torch.cuda.is_available() else "cpu")
    parser.add_argument("--seed",type=int,default=92)
    parser.add_argument("--members",type=int,default=3)
    parser.add_argument("--epochs",type=int,default=24)
    cfg = parser.parse_args()
    if not 2<=cfg.members<=8 or cfg.epochs<1:
        parser.error("Prévoir 2 à 8 modèles et au moins une époque")
    run(cfg)
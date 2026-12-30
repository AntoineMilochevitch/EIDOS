"""Run one paired day on copies of a saved population, without updating neural weights."""
import argparse
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace

import torch

from anticipation import Anticipation
from emotional_policy import EmotionalPolicy, correction, features
from food_model import load, restore, stock
from imagination import imagine, eligible
from life import validate
from ppo import LIFE_WIDTH, RecurrentPolicy
from rollout import DAY, ROOT, Simulator, collect


class FrozenChoices:
    """Inference only. No PPO update and no attribution of a substituted choice to the GRU."""
    stable = True

    def __init__(self, saved, net, head):
        self.adapter = EmotionalPolicy(saved["settings"]["emotion_policy"],saved["emotions"])
        self.net, self.head = net,head

    def begin(self, steps, people):
        self.people = people
        self.buffer = {"reward":torch.zeros(steps,len(people))}
        self.changed = self.opportunities = self.empty = self.gathers = self.proposed_empty = 0

    def step(self, actor, obs, prior, t, slots):
        people = [self.people[i] for i in slots]
        h,v,following = actor.encode(obs[:,None],prior)
        logits = actor.verb_logits(obs,h[:,0])
        shift = None
        if self.adapter.motor:
            logits,shift,*_ = self.adapter.motor.adjust(obs,logits)
        logits = logits + correction(features(obs,self.adapter.stable),self.adapter.weights(people))
        outputs = actor.sample(logits,h[:,0],v[:,0],motion_shift=shift)
        verb, raw = outputs[:2]
        keep = getattr(self.head,"eligible",eligible)(obs)
        self.opportunities += int(keep.sum())
        if self.head is not None and keep.any():
            r = imagine(self.net,self.head,obs[keep],prior[keep,0],verb[keep],raw[keep])
            chosen = r["index"]
            self.changed += int((chosen!=0).sum())
            self.proposed_empty += int(((chosen != 0) & (r["verbs"][torch.arange(len(chosen)),chosen]==3)
                                        & (stock(obs[keep])==0)).sum())
            idx = torch.arange(len(chosen))
            verb[keep] = r["verbs"][idx,chosen]
            raw[keep] = r["moves"][idx,chosen]
        self.empty += int(((verb==3)&(stock(obs)==0)).sum())
        self.gathers += int((verb==2).sum())
        return outputs,following

    def finish(self, done):
        return dict(changed=self.changed, opportunities=self.opportunities,
                    empty=self.empty, proposed_empty=self.proposed_empty, gather_choices=self.gathers)


def run(sim, folder, cfg, saved, head, coping=False):
    world = json.loads(saved["world"])
    actor = RecurrentPolicy(width=LIFE_WIDTH).eval()
    actor.load_state_dict(saved["model"])
    mind = Anticipation(saved["mind"],adapt=False)
    frozen = FrozenChoices(saved,mind.net,restore(mind.net,head) if head else None)
    if coping:
        from coping import Coping
        if getattr(frozen.head,"hazards",None) is None:
            raise ValueError("Le mode 9.4 nécessite les prédicteurs de risque")
        # No private associations are transferred to counterfactual worlds.
        frozen.head.coping = Coping()
    if mind.execute_plan:
        raise ValueError("Utiliser une population de départ sans intervention active")
    mind.external_hazards = getattr(frozen.head,"hazards",None)
    memory = dict(saved["memory"])
    torch.set_rng_state(saved["rng"])
    batch, metrics = collect(sim,actor,cfg.seed,DAY,cfg,training=False,memory=memory,
                             mind=mind,emotions=frozen)
    end = validate((folder/"end.json").read_bytes(),cfg,len(saved["history"])+1,memory)
    row = {k:metrics[k] for k in ("changed","opportunities","empty","proposed_empty","gather_choices","critical",
                 "hunger_critical","thirst_critical","meals","drinks","waste","valence","stress","transitions")}
    row.update(living=end["living"], harvests=end["harvests"]-world["harvests"])
    for key in ("meals","bites","drinks"):
        row[key+"_count"] = sum(p[key] for p in end["people"])-sum(p[key] for p in world["people"])
    row["deaths"] = [p["death"] for p in end["people"] if not p["alive"] and p["diedAt"]>world["tick"]]
    return batch["obs"][:len(saved["memory"])],row


def compare(path, head, worker, coping=False):
    saved = load(path)
    cfg = SimpleNamespace(**saved["settings"], worker=worker, persistent=True, show=False,watch=False)
    if cfg.learn or not cfg.predictive or cfg.shadow or not cfg.emotion_policy or len(saved["memory"]) == 0:
        raise ValueError("Instantané de vie prédictive avec préférences individuelles requis")
    with tempfile.TemporaryDirectory(dir=ROOT/"runs") as tmp:
        folder = Path(tmp)
        (folder/"start.json").write_bytes(saved["world"])
        sim = Simulator(cfg,folder)
        try:
            a,baseline = run(sim,folder,cfg,saved,None)
            # Require Unity to produce a fresh end snapshot for the second branch.
            (folder/"end.json").rename(folder/"baseline.json")
            b,planned = run(sim,folder,cfg,saved,head,coping)
            if not torch.equal(a,b):
                raise ValueError("Conditions initiales différentes")
        finally:
            sim.close()
    return dict(session=path.parent.name, day=len(saved["history"])+1, initial=len(saved["memory"]),
                baseline=baseline, planned=planned)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshots",type=Path,nargs="+")
    parser.add_argument("--coping",action="store_true",help="Tester la régulation avec des associations initialement neutres")
    parser.add_argument("--head",type=Path,default=ROOT/"runs/imagination/food-v4.pt")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--worker",type=int,default=55)
    args = parser.parse_args()
    torch.set_num_threads(1)
    records = []
    for i,path in enumerate(args.snapshots):
        row = compare(path,load(args.head),args.worker+i,args.coping)
        print(row["session"],row["initial"],[(row[k]["living"],row[k]["harvests"],row[k]["meals_count"])
                                            for k in ("baseline","planned")],flush=True)
        records.append(row)
    args.output.parent.mkdir(exist_ok=True,parents=True)
    args.output.write_text(json.dumps(records,indent=2,allow_nan=False)+"\n",encoding="utf-8")
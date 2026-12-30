"""Evaluate alternate first actions in parallel without using a simulator or changing the GRU."""
import math

import torch

from food_model import encode_action, features, stock, targets, OUTCOMES
from lewm import NAMES, HORIZON


def candidates(verb, raw):
    # Index zero is always the exact action sampled by the living agent.
    # Eight absolute bearings per gait, wait and two food interactions. No target heading.
    angles = torch.arange(8,device=raw.device) * (math.pi/4)
    compass = .94*torch.stack((angles.cos(),angles.sin()),-1)
    moves = torch.cat((compass,compass,torch.zeros_like(compass[:3]))).atanh()
    verbs = verb.new_tensor([0]*8+[1]*8+[0,2,3])
    return (torch.cat((verb[:,None],verbs.expand(len(verb),-1)),1),
            torch.cat((raw[:,None],moves.expand(len(raw),-1,-1)),1))


def available(obs, verbs):
    return obs[:,87:111].gather(1,verbs) > .5


def utility(obs, outcomes, change):
    """Food opportunity and physiological consequences, in the same units for all branches."""
    need = ((.68-obs[:,0]-.5*obs[:,111])/.68).clamp(0,1)
    proximity, reach, gain, meal, contact = outcomes.unbind(-1)
    opportunity = .20*proximity + .25*reach + .55*gain
    value = meal + opportunity*(1-stock(obs).clamp(0,1)[:,None])
    def delta(k):
        return change[...,NAMES.index(k)]
    return (need[:,None]*value - .18*contact + .10*delta("valence") + delta("health")
            + .35*delta("water") - .25*(delta("pain")+delta("alarm")))


def eligible(obs):
    free = (obs[:,[13,57,113,114,115]] < .5).all(1)
    calm = (obs[:,39] < .5) & (obs[:,41:43].square().sum(1) < .1) & (obs[:,121] < .25)
    safe = (obs[:,1] > .4) & (obs[:,2] > .35) & (obs[:,3] > .2)
    evidence = (obs[:,37] > .5) | (stock(obs) > 0) | (obs[:,45:47].square().sum(1) > .1)
    return free & calm & safe & evidence & (obs[:,0]+.5*obs[:,111] < .60)


@torch.no_grad()
def imagine(net, head, obs, hidden, verb, raw, hydration=False):
    if hasattr(head,"decide"):
        return head.decide(net,obs,hidden,verb,raw)
    verbs, moves = candidates(verb,raw)
    if hydration:
        verbs = torch.cat((verbs,verb.new_tensor([4,15]).expand(len(obs),-1)),1)
        moves = torch.cat((moves,raw.new_zeros(len(obs),2,2)),1)
    valid = available(obs,verbs)
    if not valid[:,0].all():
        raise ValueError("Le choix de référence est masqué")
    x = torch.cat((obs,hidden),1).repeat_interleave(verbs.size(1),0)
    a = encode_action(verbs,moves).flatten(0,1)
    outcomes = head(features(net,x,a)).sigmoid().reshape(*verbs.shape,-1)
    changes = net(x,a).reshape(*verbs.shape,-1)
    # Estimate the cost of wasting this decision, independently of any later reward.
    rejection = head.rejection[verbs,(stock(obs)>0).long()[:,None]]
    scores = utility(obs,outcomes,changes) - .30*rejection
    if not torch.isfinite(scores).all():
        raise FloatingPointError("Prévisions non finies")
    # Keep the 9.1 reference restricted to its original set of candidates.
    index = scores[:,:20].masked_fill(~valid[:,:20],-torch.inf).argmax(1)
    margin = scores.gather(1,index[:,None]).squeeze(1) - scores[:,0]
    index = torch.where(eligible(obs) & (margin > .025),index,0)
    return dict(verbs=verbs, moves=moves, valid=valid, outcomes=outcomes, changes=changes,
                scores=scores, index=index, margin=margin)


class Shadow:
    """Passive, side-effect free diagnostic on a sampled decision. No action substitution."""
    def __init__(self, head):
        self.head = head
        self.reset()

    def reset(self, steps=0, people=0):
        self.valid = torch.zeros(steps, people, dtype=torch.bool)
        self.reference = torch.zeros(steps,people,len(OUTCOMES))
        self.count = self.different = 0
        self.improvement = 0.

    def observe(self, net, obs, hidden, verb, raw, t, slots):
        keep = eligible(obs)
        if not keep.any():
            return
        result = imagine(net,self.head,obs[keep],hidden[keep],verb[keep],raw[keep])
        columns = torch.as_tensor(slots)[keep]
        self.valid[t,columns] = True
        self.reference[t,columns] = result["outcomes"][:,0]
        changed = result["index"] != 0
        self.count += int(keep.sum())
        self.different += int(changed.sum())
        self.improvement += float(result["margin"][changed].sum())

    def metrics(self, obs, live, done):
        out = dict(imagination_cases=self.count, imagination_changes=self.different,
                   imagination_margin=self.improvement/self.different if self.different else None)
        if len(live) <= HORIZON:
            return out
        valid = self.valid[:-HORIZON] & live.unfold(0,HORIZON+1,1).all(-1)
        valid &= ~done[:-1].unfold(0,HORIZON,1).any(-1)
        t,i = valid.nonzero(as_tuple=True)
        out["imagination_checked"] = len(t)
        if len(t):
            truth = targets(torch.stack([obs[t+j,i] for j in range(HORIZON+1)],1))
            for k,name in enumerate(OUTCOMES):
                out["food_pred_"+name] = self.reference[t,i,k].mean().item()
                out["food_true_"+name] = truth[:,k].mean().item()
        return out
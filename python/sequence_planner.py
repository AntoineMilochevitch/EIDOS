"""Receding-horizon planning. Imagined observations are never presented to the living agent."""
import torch
import torch.nn.functional as F

import food_model
from imagination import imagine, eligible, Shadow
from lewm import HORIZON, LATENT
from sequence_model import initial, features, restore, state, N, CONTACT, THREAT, LABELS


def follow(raw, split):
    """Two likely continuations on the first fork, then the modal continuation."""
    allowed = raw[:,N:N+24].sigmoid()
    support = allowed >= .5
    support.scatter_(1,allowed.argmax(1,keepdim=True),True)
    scores = raw[:,N+24:N+48].masked_fill(~support,-torch.inf)
    top = scores.topk(2 if split else 1,dim=1)
    verbs = torch.where(top.values.isfinite(),top.indices,top.indices[:,:1]).flatten()
    move = raw[:,-2:].tanh().repeat_interleave(2 if split else 1,0)
    return torch.cat((F.one_hot(verbs,24).float(),move*(verbs<2)[:,None]),1)


def preferences(obs):
    # The same imagined consequence has a different cost according to lived traits
    # and current needs. Only local observations are available to the planner.
    hunger = ((.68-obs[:,0]-.5*obs[:,111])/.68).clamp(0,1)
    thirst = ((.8-obs[:,1])/.55).clamp(0,1)
    caution = .65 + obs[:,28] + .5*obs[:,121]
    return torch.stack((1.3*hunger,.3+thirst,2*caution,-.65*caution,
                        -(.8+obs[:,141]),.45+.35*obs[:,6],.55+.25*obs[:,29],
                        .5*caution,-.35*caution,.5*hunger,
                        -.20-.15*obs[:,122],-.65*caution),-1)


def cautious(obs):
    # Preserve the existing learned threat response in exposed states.
    return eligible(obs) & (obs[:,56]<.15) & (obs[:,5]>.7) & (obs[:,121]<.12)


def needs(obs):
    free = (obs[:,[13,57,113,114,115]] < .5).all(1)
    threat = (obs[:,39]>.5) | (obs[:,41:43].square().sum(1)>.1)
    evidence = (obs[:,36]>.5) | (obs[:,65]>0) | (obs[:,47:49].square().sum(1)>.1)
    return free & threat, free & evidence & (obs[:,1]<.53)


def escape_cost(obs,result,future):
    # Local adjacent solids, projected contact and low stamina. No global position.
    move = result["moves"].tanh()
    verbs = result["verbs"]
    mobile = verbs<2
    axes = torch.cat((move,-move),-1).clamp_min(0)
    blocked = (axes*obs[:,None,32:36]).sum(-1).clamp_max(1)*mobile
    exhaustion = ((.18-obs[:,4:5])/.13).clamp(0,1)*(verbs==1)
    cost = .32*blocked + .24*future[:,:,0,CONTACT] + .10*exhaustion
    return cost,blocked


def arbitrate(obs,result,p,sd,base,future,safe,uncertainty,mobility=False):
    """Compare local evidence for a safer move or water to the initial proposal."""
    danger,water = needs(obs)
    food = cautious(obs)
    verbs = result["verbs"]
    mobile = verbs<2
    drinking = (verbs==4) | ((verbs==15) & (obs[:,65:66]>0))
    one,bite,gain = p.unbind(-1)
    # Confidence penalties apply to substitutions only. No mask from Unity for water reach.
    upper = bite + sd[:,:,1]
    near = one + sd[:,:,0]
    if "drink_start" in result:
        confidence = result["drink_start"]
        drinking &= confidence>.60
        gain = gain*confidence
    lower = (gain-sd[:,:,2]).clamp_min(0)
    thirst = ((.60-obs[:,1:2])/.40).clamp(0,1.3)
    urgent = water & (obs[:,1]<.32)
    harm = (.55*near+.8*upper)*(.75+obs[:,28:29]+.4*obs[:,121:122])
    contact = future[...,CONTACT].mean(-1)
    resource = base * (food & ~urgent)[:,None] + 1.6*thirst*lower*water[:,None]
    score = resource - harm - .12*contact
    # In a threat response, score only movement and the original action.
    escape = danger[:,None] & mobile & (bite[:,:1]>=.16)
    escape &= (upper+.04 < bite[:,:1]) & (near <= one[:,:1]+.025)
    escape_score = -harm-.12*contact
    if mobility:
        cost,blocked = escape_cost(obs,result,future)
        # With no clear five-second improvement, permit a less obstructed route
        # only if the upper risk estimates do not exceed the initial prediction.
        stuck = ((blocked[:,:1]>.5) | (obs[:,55:56]>.5)) & (bite[:,:1]>=.16)
        escape |= (stuck & mobile & (cost+.10<cost[:,:1]) & (upper<=bite[:,:1]) & (near<=one[:,:1]))
        escape &= (blocked<.6) & ((verbs!=1) | (obs[:,4:5]>.05))
        escape_score = escape_score-cost
    hydration = water[:,None] & (mobile | drinking) & (lower>gain[:,:1]+.06)
    feeding = (food & ~urgent)[:,None] & (verbs<4)
    allowed = safe & (feeding | hydration) & (upper<.10) & (upper<=bite[:,:1]+.015)
    allowed = torch.where(danger[:,None],escape,allowed)
    score = torch.where(danger[:,None],escape_score,score)
    # The sampled action is always the fallback, even if its predicted risk is high.
    allowed[:,0] = True
    best = score.masked_fill(~(allowed & result["valid"]),-torch.inf).argmax(1)
    rows = torch.arange(len(obs))
    margin = score[rows,best]-score[:,0]
    use = (margin>.025+uncertainty[rows,best]) & (best!=0)
    index = torch.where(use,best,0)
    result.update(bite_forecast=bite[rows,index],water_forecast=gain[rows,index],
                  escape=use & danger, hydration=use & ~danger & hydration[rows,index],
                  protected=urgent & ~danger)
    return index,margin,score,allowed


class Planner:
    def __init__(self, net, saved):
        self.models = restore(net,saved)
        self.coping = None
        self.follow_through = False
        self.hazards = None
        self.mobility = saved.get("mobility",False)
        if saved["format"]=="EidosSequence2":
            from hazards import Hazards
            self.hazards = Hazards(saved["hazards"])
        self.head = food_model.restore(net,saved["food"])
        skill = saved["validation"]["skill"]
        # Poorly predicted channels cannot dominate the ranking.
        self.trust = torch.tensor([skill[k] for k in (*LABELS,"contact","threat")]).T.clamp(0,1).sqrt()
        self.discount = .88**torch.arange(HORIZON)

    def eligible(self,obs):
        if self.hazards is None:
            return eligible(obs)
        danger,water = needs(obs)
        if self.coping is not None:
            from coping import opportunities,ongoing
            free = opportunities(obs) | danger | water
            if getattr(self,"water_search",False):
                from coping import searching
                free |= searching(obs)
            return free | ongoing(obs) if self.follow_through else free
        return eligible(obs) | danger | water

    @torch.no_grad()
    def paths(self,net,x,actions):
        """For each first action unroll five imagined transitions from the same z0."""
        start = initial(net,x)
        hidden = [m.begin(start) for m in self.models]
        z = start[:,:LATENT]
        current = actions
        predictions, sequence = [], []
        for t in range(HORIZON):
            z,inp = features(net,z,current)
            raw = []
            for j,m in enumerate(self.models):
                result,hidden[j] = m(inp[:,None],hidden[j])
                raw.append(result[:,0])
            prediction = torch.stack([m.decode(r) for m,r in zip(self.models,raw)])
            if t==0:
                z = z.repeat_interleave(2,0)
                hidden = [h.repeat_interleave(2,1) for h in hidden]
                current = current.repeat_interleave(2,0)
                prediction = prediction.repeat_interleave(2,1)
            predictions.append(prediction)
            sequence.append(current)
            if t+1 < HORIZON:
                current = follow(torch.stack(raw).mean(0),t==0)
        return torch.stack(predictions,2),torch.stack(sequence,1)

    @torch.no_grad()
    def decide(self,net,obs,hidden,verb,raw,slots=None,*,capture=None,recall=None,navigation=None):
        result = imagine(net,self.head,obs,hidden,verb,raw,hydration=self.hazards is not None)
        n,k = result["verbs"].shape
        x = torch.cat((obs,hidden),1).repeat_interleave(k,0)
        a = food_model.encode_action(result["verbs"],result["moves"]).flatten(0,1)
        p,sequence = self.paths(net,x,a)
        p = p.view(len(self.models),n,k,2,HORIZON,N)
        # Bound each forecast in the physical range before scoring.
        initial_state = state(obs)[:,None,None,None,:]
        low = obs.new_zeros(CONTACT)
        low[6] = -1
        p[...,:CONTACT] = torch.maximum(low,(p[...,:CONTACT]+initial_state).clamp_max(1))-initial_state
        weight = preferences(obs)[:,None,None,None,:] * self.trust
        returns = ((p*weight).sum(-1)*self.discount).sum(-1)/self.discount.sum()
        # Prefer plans whose ensemble agrees. No second action is committed in Unity.
        mean = returns.mean(0)
        sigma = returns.std(0,unbiased=False)
        conservative = mean - 1.25*sigma
        best,fork = conservative.max(-1)
        scores = result["scores"] + best
        if not torch.isfinite(scores).all():
            raise FloatingPointError("Non-finite sequence forecast")
        traj = p.mean(0)
        batch = torch.arange(n)[:,None]
        candidate = torch.arange(k)[None,:]
        future = traj[batch,candidate,fork]
        risk = future[...,THREAT].amax(-1)
        uncertainty = sigma[batch,candidate,fork]
        # Never disable the original policy. Reject unsupported or risky deviations.
        safe = (risk < .12) & (risk <= risk[:,:1]+.025) & (uncertainty < .10)
        safe[:,0] = True
        best_index = scores.masked_fill(~(safe & result["valid"]),-torch.inf).argmax(1)
        margin = scores.gather(1,best_index[:,None]).squeeze(1)-scores[:,0]
        rows = torch.arange(n)
        threshold = .025 + uncertainty[rows,best_index]
        use = cautious(obs) & (margin>threshold)
        index = torch.where(use,best_index,0)
        if self.hazards is not None:
            mean_h,sd_h = self.hazards.predict(net,x,a)
            if self.hazards.drink_start is not None:
                from hazards import drink_context
                verbs = result["verbs"]
                prob = self.hazards.drink_start[drink_context(x,verbs.flatten())].view(n,k)
                result["drink_start"] = torch.where((verbs==4)|(verbs==15),prob,1.)
            if self.coping is not None:
                from coping import regulate
                if navigation is not None:
                    result["navigation"] = navigation
                if recall is not None:
                    result["recall"] = recall
                    result["water_search"] = getattr(self,"water_search",False)
                    result["escape_adjustment"] = getattr(self,"escape_adjustment",True)
                result["follow_through"] = self.follow_through
                confidence = self.coping.weights(slots) if slots is not None else obs.new_zeros(n,24)
                if capture is not None:
                    # Optional audit of alternate memories. Keep hypothetical data out of the agent.
                    capture.update(obs=obs,verbs=result["verbs"],valid=result["valid"],
                                   start=result.get("drink_start",torch.ones_like(scores)),
                                   p=mean_h.view(n,k,3),sd=sd_h.view(n,k,3),base=scores,
                                   future=future,uncertainty=uncertainty)
                index,margin,scores,safe = regulate(obs,result,mean_h.view(n,k,3),sd_h.view(n,k,3),
                                                   scores,future,uncertainty,confidence,*needs(obs))
            else:
                index,margin,scores,safe = arbitrate(obs,result,mean_h.view(n,k,3),sd_h.view(n,k,3),
                                                     scores,future,safe,uncertainty,self.mobility)
        seq = sequence.reshape(n,k,2,HORIZON,26)
        result.update(index=index, margin=margin, scores=scores, safe=safe,
                      plan=seq[rows,index,fork[rows,index]], predicted=future[rows,index],
                      uncertainty=uncertainty[rows,index], risk=risk[rows,index],
                      changed_by_sequence=index!=result["index"])
        return result


class SequenceShadow(Shadow):
    def __init__(self,net,saved):
        self.planner = Planner(net,saved)
        super().__init__(self.planner.head)

    def reset(self,steps=0,people=0):
        super().reset(steps,people)
        self.disagreements = self.blocked = 0
        self.sums = torch.zeros(6)
        self.reconsidered = self.continued = 0
        self.spatial = None
        self.outcomes = dict(escape=0, hydration=0, protected=0, bite_forecast=0., water_forecast=0.)

    def observe(self,net,obs,hidden,verb,raw,t,slots,execute=False,recall=None,navigation=None):
        keep = self.planner.eligible(obs)
        if navigation is not None:
            keep |= navigation[:,0]>0
        if recall is not None:
            free = (obs[:,[13,57,113,114,115]] < .5).all(1)
            keep |= free & (verb<2) & (recall[:,2]>.25)
            if self.spatial is None:
                self.spatial = dict(plan_recall=0,plan_reassured=0,plan_alert=0,plan_return=0)
        if self.planner.follow_through:
            keep &= (obs[:,57]<.5) | (verb==1) | (verb==23)
        if not keep.any():
            return verb,raw,keep
        columns = torch.as_tensor(slots)[keep]
        extras = {} if recall is None else {"recall": recall[keep]}
        if navigation is not None:
            extras["navigation"] = navigation[keep]
        r = self.planner.decide(net,obs[keep],hidden[keep],verb[keep],raw[keep],columns.tolist(),**extras)
        self.valid[t,columns] = True
        rows = torch.arange(len(columns))
        index = r["index"] if execute else torch.zeros_like(r["index"])
        self.reference[t,columns] = r["outcomes"][rows,index]
        changed = r["index"]!=0
        if recall is not None:
            danger,_ = needs(obs[keep])
            calm = (recall[keep,2]>0) & ~danger
            toward = (r["moves"][rows,index].tanh()*recall[keep,:2]).sum(-1)
            self.spatial["plan_alert"] += int(danger.sum())
            self.spatial["plan_recall"] += int(calm.sum())
            self.spatial["plan_reassured"] += int((calm & (recall[keep,3]>0)).sum())
            self.spatial["plan_return"] += int((calm & (toward>0) & (r["verbs"][rows,index]<2)).sum())
        if self.planner.follow_through:
            busy = obs[keep,57]>.5
            self.reconsidered += int(busy.sum())
            self.continued += int((busy & changed).sum())
        self.count += int(keep.sum())
        self.different += int(changed.sum())
        self.improvement += float(r["margin"][changed].sum())
        self.disagreements += int(r["changed_by_sequence"].sum())
        self.blocked += int((~cautious(obs[keep]) & ~changed).sum())
        if self.planner.hazards is not None:
            for name in self.outcomes:
                self.outcomes[name] += r[name].sum().item()
        self.sums[:4] += r["predicted"][:,-1,3:7].sum(0)
        self.sums[4] += r["uncertainty"].sum()
        self.sums[5] += r["risk"].sum()
        if execute:
            verb,raw = verb.clone(),raw.clone()
            verb[keep] = r["verbs"][rows,index]
            raw[keep] = r["moves"][rows,index]
        applied = torch.zeros_like(keep)
        applied[keep] = index!=0
        return verb,raw,applied

    def metrics(self,obs,live,done):
        out = super().metrics(obs,live,done)
        out.update(plan_different=self.disagreements)
        if self.spatial is not None:
            out.update(self.spatial)
        if self.planner.coping is None:
            out["plan_caution"] = self.blocked
        else:
            out.update(self.planner.coping.metrics())
            if self.planner.follow_through:
                out.update(coping_reconsidered=self.reconsidered,coping_continued=self.continued)
        for k,v in zip(("alarm","pain","relief","valence","spread","risk"),self.sums):
            out["plan_"+k] = float(v)/self.count if self.count else None
        if self.planner.hazards is not None:
            for name,value in self.outcomes.items():
                out["plan_"+name] = value if not name.endswith("_forecast") else (value/self.count if self.count else None)
        return out
"""9.4. Emotional cost, separate from the forecast of physical harm."""
import torch

from food_model import stock


def opportunities(obs):
    free = (obs[:,[13,57,113,114,115]] < .5).all(1)
    cue = (obs[:,37]>.5) | (stock(obs)>0) | (obs[:,45:47].square().sum(1)>.1)
    return free & cue & (obs[:,0]+.5*obs[:,111]<.60)


def ongoing(obs):
    action = (obs[:,59]*23).round().long()
    job = (action==2)|(action==3)|(action==4)|(action==15)
    return (obs[:,57]>.5) & (obs[:,13]<.5) & job


def searching(obs):
    free = (obs[:,[13,57,113,114,115]] < .5).all(1)
    quiet = (obs[:,39]<.5) & (obs[:,41:43].square().sum(1)<.1)
    return free & quiet & (obs[:,1]<.28) & (obs[:,36]<.5) & (obs[:,65]<=0)


def search_value(obs,result):
    # A bearing is a weak clue. Without one, favour sustained locomotion in open terrain.
    heading = torch.nn.functional.normalize(obs[:,51:53],dim=1)
    stream = obs[:,47:49]
    hint = stream.norm(dim=1,keepdim=True)>.3
    move = result["moves"].tanh()*(result["verbs"]<2).unsqueeze(-1)
    blocked = (torch.cat((move,-move),-1).clamp_min(0)*obs[:,None,32:36]).sum(-1).clamp_max(1)
    persistence = (move*heading[:,None]).sum(-1)*(1-2*obs[:,55:56])
    value = torch.where(hint,.20*(move*stream[:,None]).sum(-1),.065*persistence)
    value += .105*move.norm(dim=-1).clamp_max(1)-.24*blocked-.045*(result["verbs"]==1)
    return value*((.28-obs[:,1:2])/.18).clamp(0,1)


def spatial_cost(obs,result,danger,urgency):
    """A local memory can influence a route, never countermand a current alert."""
    from threat_learning import cues
    recall = result["recall"]
    bearing,intensity,_ = cues(obs)
    move = result["moves"].tanh()*(result["verbs"]<2).unsqueeze(-1)
    toward = (move*torch.nn.functional.normalize(recall[:,:2],dim=1)[:,None]).sum(-1)
    strength,proof = recall[:,2:3],recall[:,3:4]
    # The association weakens after uneventful visits. Urgency reduces its weight.
    caution = .115*strength*(1-.85*proof)*(1-.75*urgency)
    remembered = caution*toward.clamp_min(0)
    # Only a current sensory cue can trigger the escape adjustment.
    blocked = (torch.cat((move,-move),-1).clamp_min(0)*obs[:,None,32:36]).sum(-1).clamp_max(1)
    approach = (move*bearing[:,None]).sum(-1)
    current = intensity[:,None]*(.12*approach + .15*blocked)
    if not result.get("escape_adjustment",True):
        current = torch.zeros_like(current)
    return torch.where(danger[:,None],current,remembered)


def regulate(obs,result,p,sd,base,future,uncertainty,confidence,danger,water):
    """No proposal is masked by fear, remembered threat, temperament or pain."""
    from sequence_model import CONTACT,THREAT
    verbs = result["verbs"]
    mobile = verbs<2
    food = opportunities(obs)
    eating = (verbs==2)|(verbs==3)
    drinking = (verbs==4)|(verbs==15)
    start = result.get("drink_start",torch.ones_like(base))
    one,bite,gain = p.unbind(-1)
    upper = (bite+sd[:,:,1]).clamp_max(1)
    near = (one+sd[:,:,0]).clamp_max(1)
    gain = (gain*start-sd[:,:,2]).clamp_min(0)
    thirst = ((.6-obs[:,1:2])/.4).clamp(0,1.3)
    hunger = ((.6-obs[:,0:1]-.5*obs[:,111:112])/.45).clamp(0,1)
    urgency = torch.where(drinking,thirst,torch.where(eating,hunger,torch.maximum(hunger,thirst))).clamp_max(1)
    exposure = future[...,THREAT].amax(-1)
    contact = future[...,CONTACT].mean(-1)
    # Confidence attenuates only the subjective cost. Hunger never discounts a bite.
    fear = obs[:,121:122]
    practice = confidence.gather(1,verbs).clamp(-1,1)
    salience = (.23*(eating|drinking|(verbs==5)).float()+.45*exposure+.32*upper)
    hesitation = fear*salience*(1-.75*urgency)*(1-.70*practice)
    injury = (.65*near+1.05*upper)*(.85+obs[:,28:29]+.4*(1-obs[:,2:3]))
    # A distant sound alone cannot force an escape or suspend an urgent meal.
    value = base*food[:,None]*(1-.85*thirst.clamp_max(1)*water[:,None])
    value += 1.6*thirst*gain*water[:,None]
    score = value-injury-hesitation-.12*contact-.15*exposure
    if "recall" in result:
        score -= spatial_cost(obs,result,danger,urgency)
    # Reconsider an interruption only when explicitly enabled. The original cancel
    # or sprint stays available. A credible threat can outweigh finishing the job.
    finishing = torch.zeros_like(mobile)
    if result.get("follow_through",False):
        job = (obs[:,59:60]*23).round().long()
        finishing = ongoing(obs)[:,None] & (verbs==job)
        benefit = obs[:,58:59]*(.10+.32*urgency)+.09*urgency
        score += finishing*(benefit-.5*upper-.25*(1-obs[:,5:6]))
    search = torch.zeros_like(danger)
    if result.get("water_search",False):
        search = searching(obs)
        score += search[:,None]*search_value(obs,result)
    if "navigation" in result:
        from autonomy import route_value
        nav = result["navigation"]
        search |= nav[:,0]>0
        score += route_value(obs,nav,result,danger)
    if not torch.isfinite(score).all():
        raise FloatingPointError("Arbitrage affectif non fini")
    # Keep the sampled action. Other proposals must match a locally perceived need.
    hydration = water[:,None] & (mobile | (drinking & (start>.60)))
    feeding = food[:,None] & (mobile | eating)
    relevant = feeding | hydration | (danger[:,None] & mobile) | finishing
    if "recall" in result:
        relevant |= mobile & (result["recall"][:,2:3]>0) & (verbs[:,:1]<2)
    relevant |= search[:,None] & mobile
    relevant[:,0] = True
    rows = torch.arange(len(obs))
    best = score.masked_fill(~(relevant & result["valid"]),-torch.inf).argmax(1)
    margin = score[rows,best]-score[:,0]
    index = torch.where(margin>.025+uncertainty[rows,best],best,0)
    changed = index!=0
    escape = changed & danger & mobile[rows,index] & (upper[rows,index]<upper[:,0])
    result.update(bite_forecast=bite[rows,index],water_forecast=gain[rows,index],
                  escape=escape,hydration=changed & ~escape & hydration[rows,index] &
                  (gain[rows,index]>gain[:,0]),protected=water & (obs[:,1]<.32) & ~danger,
                  hesitation=hesitation)
    return index,margin,score,relevant


class Coping:
    """One bounded association per person and verb. No reward or fixed bravery trait."""
    def __init__(self,state=None):
        self.people = {} if state is None else state

    def begin(self,people):
        self.ids = list(people)
        self.people = {person:self.people.get(person,dict(weights=torch.zeros(24),
            evidence=torch.zeros(24),mass=torch.zeros(24),pending=None,deep=False)) for person in people}
        self.updates = self.attempts = self.successes = self.failures = 0

    def weights(self,slots):
        return torch.stack([self.people[self.ids[i]]["weights"] for i in slots])

    def record(self,slots,obs,verbs):
        # Resolve only the action actually executed. Never train from an imagined success.
        cols = [0,1,2,5,10,13,57,64,69,111,113,115,121]
        for slot,row,verb in zip(slots,obs[:,cols].tolist(),verbs.tolist()):
            energy,water,hp,safety,food,sleep,busy,fish,wound,digest,resting,deep,fear = row
            person = self.people[self.ids[slot]]
            current = (energy+digest,water,food+fish,safety)
            prior = person["pending"]
            if prior is not None:
                action = prior["verb"]
                prior["age"] += 1
                age = prior["age"]
                injury = wound>max(0,prior["wound"]-.2)+.03 or hp<prior["hp"]-.05
                prior["wound"] = wound
                # Check that a timed job really started and follow it to completion.
                if action in (2,3,4,15) and age==1:
                    prior["started"] = busy>.5
                settled = action in (2,3,4,15) and busy<.5
                if settled or injury or age>=5:
                    goal = {2:2,3:0,4:1,15:1}.get(action)
                    if goal is not None:
                        success = prior.get("started",False) and current[goal]>prior["before"][goal]+.05
                    elif action==5:
                        success = sleep>.5
                    else:
                        success = safety>prior["before"][3]+.15
                    value = -1. if injury else (1. if success else -.20)
                    person["evidence"][action] += prior["fear"]*value
                    person["mass"][action] += prior["fear"]
                    if prior["fear"]>=.25 and goal is not None:
                        self.successes += int(success and not injury)
                        self.failures += int(injury or not success)
                    person["pending"] = None
            if deep>.5 and not person["deep"] and person["mass"].sum()>0:
                mass = person["mass"]
                # Sparse experiences shrink towards zero. Untested verbs do not decay.
                rate = .35*mass/(mass+1)
                person["weights"].lerp_(person["evidence"]/mass.clamp_min(1e-6),rate)
                person["evidence"].zero_()
                mass.zero_()
                self.updates += 1
            person["deep"] = deep>.5
            if sleep>.5 or busy>.5 or resting>.5 or deep>.5:
                continue
            resource = verb in (2,3,4,15)
            if resource and fear>=.25:
                self.attempts += 1
            # A new deliberate task ends attribution to an earlier movement.
            if resource or verb==5 or (verb<2 and safety<.95 and person["pending"] is None):
                person["pending"] = dict(verb=verb,before=current,age=0,wound=wound,hp=hp,fear=fear)

    def finish(self,done):
        self.people = {p:self.people[p] for i,p in enumerate(self.ids) if not done[:,i].any()}

    def metrics(self):
        magnitude = [float(p["weights"].abs().max()) for p in self.people.values()]
        return dict(coping_attempts=self.attempts,coping_successes=self.successes,
                    coping_failures=self.failures,coping_updates=self.updates,
                    coping_strength=sum(magnitude)/len(magnitude) if magnitude else None)
"""Private search preferences from experienced discoveries. No coordinates or map."""
import torch
from torch.nn.functional import normalize

from threat_learning import cues


def goals(obs):
    free = (obs[:,[13,57,113,114,115]]<.5).all(1)
    quiet = (obs[:,39]<.5) & (obs[:,41:43].square().sum(1)<.1)
    thirst = (.34-obs[:,1]).clamp_min(0)*(obs[:,36]<.5)*(obs[:,65]<=0)
    hunger = (.30-obs[:,0]-.5*obs[:,111]).clamp_min(0)*(obs[:,37]<.5)*(
        obs[:,10]+obs[:,64]<=0)
    # Do not abandon an immediately available resource for a less urgent need.
    thirst *= (obs[:,0]+.5*obs[:,111]>obs[:,1]) | (obs[:,10]+obs[:,64]<=0)
    hunger *= (obs[:,1]>obs[:,0]) | ((obs[:,36]<.5)&(obs[:,65]<=0))
    need,goal = torch.stack((thirst,hunger),1).max(1)
    return (goal+1)*(free & quiet & (need>0)), (need/.2).clamp_max(1)


def features(obs,nav,move):
    """Alignment to a remembered place, persistence and turning, per candidate."""
    heading = normalize(obs[:,51:53],dim=-1)
    toward = (move*normalize(nav[:,2:4],dim=-1)[:,None]).sum(-1)
    forward = (move*heading[:,None]).sum(-1)
    side = (move[:,:,0]*heading[:,None,1]-move[:,:,1]*heading[:,None,0]).abs()
    return torch.stack((toward.clamp_min(0)*nav[:,None,4],forward.clamp_min(0),side),-1)


def route_value(obs,nav,result,danger):
    verbs = result["verbs"]
    move = result["moves"].tanh()*(verbs<2).unsqueeze(-1)
    def obstacle(d):
        return (torch.cat((d,-d),-1).clamp_min(0)*obs[:,None,32:36]).sum(-1).clamp_max(1)
    blocked = obstacle(move)
    bearing,intensity,_ = cues(obs)
    trapped = torch.maximum(obstacle(-bearing[:,None]),obs[:,55:56])
    # A wall on the retreat axis favours open lateral routes, never masks a gesture.
    lateral = (move[:,:,0]*bearing[:,None,1]-move[:,:,1]*bearing[:,None,0]).abs()
    escape = trapped*intensity[:,None]*(.32*lateral*(1-blocked)-.30*blocked)
    f = features(obs,nav,move)
    hint = torch.where(nav[:,:1]==1,obs[:,47:49],obs[:,45:47])
    no_hint = hint.norm(dim=1,keepdim=True)<.3
    learned = (f*nav[:,None,5:8]).sum(-1)
    exploration = (.04+.06*obs[:,29:30])*nav[:,8:9]*f[:,:,2]
    memory = no_hint*(.18*f[:,:,0]+exploration)+.10*learned
    # The original 9.6 water search already handles a strong thirst.
    extra = ((nav[:,:1]==2)|(obs[:,1:2]>=.28)).float()
    support = .09*move.norm(dim=-1).clamp_max(1)+.14*(move*hint[:,None]).sum(-1)-.2*blocked
    search = (nav[:,:1]>0)*nav[:,1:2]*(memory+extra*support)
    return torch.where(danger[:,None],escape,search)


class Navigation:
    """One trial per six seconds at most. Only consolidate evidence in deep sleep."""
    def __init__(self,state=None):
        self.people = {} if state is None else state

    def begin(self,people):
        self.ids = list(people)
        self.people = {k:self.people.get(k,dict(weights=torch.zeros(2,3),total=torch.zeros(2,3),
            mass=torch.zeros(2,3),pending=None,deep=False,misses=[0,0])) for k in people}
        self.trials = self.found = self.updates = self.recalled = self.toward = 0

    def prepare(self,obs,slots,sites):
        goal,need = goals(obs)
        nav = obs.new_zeros(len(obs),9)
        nav[:,0],nav[:,1] = goal,need
        for i,(slot,g,row) in enumerate(zip(slots,goal.tolist(),obs[:,[36,37,115,13,39,41,42]].tolist())):
            person = self.people[self.ids[slot]]
            water,fruit,deep,sleep,seen,x,y = row
            trial = person["pending"]
            if trial is not None:
                k = trial["kind"]
                trial["age"] += 1
                found = (water,fruit)[k]>.5
                if sleep or deep or seen or x*x+y*y>.1:
                    person["pending"] = None
                elif found or trial["age"]>=6:
                    f = trial["features"]
                    person["total"][k] += f*(1 if found else -.25)
                    person["mass"][k] += f
                    person["misses"][k] = 0 if found else min(5,person["misses"][k]+1)
                    self.trials += 1
                    self.found += int(found)
                    person["pending"] = None
            if deep and not person["deep"] and person["mass"].sum()>0:
                mass = person["mass"]
                person["weights"].lerp_(person["total"]/mass.clamp_min(1e-6),.4*mass/(mass+2))
                mass.zero_()
                person["total"].zero_()
                self.updates += 1
            person["deep"] = bool(deep)
            if water: person["misses"][0] = 0
            if fruit: person["misses"][1] = 0
            if g:
                k = g-1
                nav[i,2:5] = sites[i,3*k:3*k+3]
                nav[i,5:8] = person["weights"][k]
                nav[i,8] = person["misses"][k]/5
        return nav

    def record(self,obs,slots,nav,verb,raw):
        move = raw.tanh()*(verb<2)[:,None]
        f = features(obs,nav,move[:,None])[:,0]
        self.recalled += int((nav[:,4]>0).sum())
        self.toward += int((f[:,0]>0).sum())
        for i in ((nav[:,0]>0)&(move.norm(dim=1)>.25)).nonzero().flatten().tolist():
            person = self.people[self.ids[slots[i]]]
            if person["pending"] is None:
                person["pending"] = dict(kind=int(nav[i,0])-1,age=0,features=f[i].clone())

    def finish(self,done):
        self.people = {k:self.people[k] for i,k in enumerate(self.ids) if not done[:,i].any()}

    def metrics(self):
        return dict(route_trials=self.trials,route_found=self.found,route_updates=self.updates,
                    route_recalled=self.recalled,route_toward=self.toward)
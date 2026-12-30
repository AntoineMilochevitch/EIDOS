"""Short-horizon outcomes of a first action, including terminal transitions."""
import torch
from torch import nn
import torch.nn.functional as F

from lewm import HORIZON, LATENT

TARGETS = ("bite_1s", "bite_5s", "hydrate_5s")
LOCAL = (0,1,2,3,4,5,6,9,12,13,16,17,22,23,27,28,32,33,34,35,36,39,41,42,47,48,
         53,54,55,56,57,58,59,65,66,69,79,80,81,82,83,84,85,86,113,116,117,118,121,141)


def drink_context(obs,verbs):
    """Bucket a perceived water distance or a flask observation at decision time."""
    distance = obs[:,16:18].norm(dim=1)*14*obs[:,27]
    shore = torch.where(obs[:,36]>.5,(distance*10).long().clamp(0,20),21)
    flask = 22+(obs[:,65]>0).long()
    return torch.where(verbs==15,flask,shore)


def drink_attempts(live,done,verb,busy):
    valid = live[1:] & live[:-1] & ~done[:-1]
    attempted = valid & ~busy[:-1] & ((verb[:-1]==4)|(verb[:-1]==15))
    started = attempted & busy[1:]
    return dict(drink_started=int(started.sum()),drink_rejected=int((attempted & ~started).sum()))


def drink_counts(trace):
    obs = trace["obs"]
    verbs = trace["action"][:-1,:,:24].argmax(-1)
    valid = trace["live"][1:] & trace["live"][:-1] & ~trace["done"][:-1]
    valid &= (obs[:-1,:,57]<.5) & ((verbs==4) | (verbs==15))
    buckets = drink_context(obs[:-1][valid],verbs[valid])
    # Drink and Sip take 1.5 s. A busy agent at t+1 has started this job.
    began = obs[1:,:,57][valid]>.5
    return torch.bincount(buckets*2+began,minlength=48).view(24,2)


def examples(trace):
    """Count events until death, never pad a truncated day with negative labels."""
    live,done,obs = (trace[k] for k in ("live","done","obs"))
    after = trace["outcome"]
    # Only a predator resets the 5 s injury timer. Two hits in one second count once.
    bite = after[:,:,0] > (obs[:,:,69]-.2).clamp_min(0)+.03
    fatal = done & (trace["deaths"]==3)[None]
    bite = (bite | fatal) & live
    drink = (after[:,:,1] > obs[:,:,1]+.05) & live
    # Roll backwards for at most 5 transitions, cutting off at the first terminal.
    full, hit, gain = done.clone(), bite.clone(), drink.clone()
    for _ in range(HORIZON-1):
        more = live[:-1] & ~done[:-1]
        hit[:-1] = bite[:-1] | (more & hit[1:])
        gain[:-1] = drink[:-1] | (more & gain[1:])
        full[:-1] = done[:-1] | (more & full[1:])
    if len(live)>=HORIZON:
        full[:len(live)-HORIZON+1] |= live.unfold(0,HORIZON,1).all(-1)
    t,i = (full & live).nonzero(as_tuple=True)
    y = torch.stack((bite,hit,gain),-1)[t,i].float()
    return torch.cat((obs[t,i],trace["hidden"][t,i]),1),trace["action"][t,i],y,fatal[t,i]


def features(net,x,action):
    z = net.encode(x)
    movement = action[:,-2:]
    # Local bearings, distance and relative motion. No world coordinates or reach flags.
    extra = []
    for j in (16,22,41,47):
        delta = x[:,j:j+2]
        length = delta.norm(dim=1)
        if j in (16,22):
            length = length * 14*x[:,27]
        along = (F.normalize(delta,dim=1)*movement).sum(1)
        extra.extend((length.clamp_max(12)/6,along,along*action[:,1]))
    return torch.cat((z,net.advance(z,action)-z,x[:,LOCAL],action,torch.stack(extra,1)),1)


class HazardHead(nn.Module):
    def __init__(self):
        super().__init__()
        size = 2*LATENT+len(LOCAL)+26+12
        self.register_buffer("center",torch.zeros(size))
        self.register_buffer("scale",torch.ones(size))
        self.model = nn.Sequential(nn.Linear(size,96),nn.SiLU(),nn.Linear(96,48),nn.SiLU(),
                                   nn.Linear(48,len(TARGETS)))

    def forward(self,x):
        return self.model(((x-self.center)/self.scale).clamp(-8,8))


class Hazards:
    def __init__(self,saved):
        if saved["targets"]!=list(TARGETS) or len(saved["models"])<2:
            raise ValueError("Prédicteurs de risque incompatibles")
        self.drink_start = saved.get("drink_start")
        if self.drink_start is not None and (self.drink_start.shape!=(24,) or
                not ((self.drink_start>=0) & (self.drink_start<=1)).all()):
            raise ValueError("Table de démarrage de boisson incompatible")
        self.models = []
        with torch.random.fork_rng(devices=[]):
            for weights in saved["models"]:
                head = HazardHead().eval()
                head.load_state_dict(weights)
                self.models.append(head)

    @torch.no_grad()
    def predict(self,net,x,a):
        f = features(net,x,a)
        p = torch.stack([head(f).sigmoid() for head in self.models])
        if not torch.isfinite(p).all():
            raise FloatingPointError("Prévisions de risque non finies")
        return p.mean(0),p.std(0,unbiased=False)
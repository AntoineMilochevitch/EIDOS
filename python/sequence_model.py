"""Phase 9.2. Predict a trajectory from initial local context and an action sequence."""
import torch
from torch import nn
import torch.nn.functional as F

from lewm import LATENT, HORIZON
from food_model import stock

LABELS = ("satiety","water","health","alarm","pain","relief","valence","safety","stress","stock")
CONTACT, THREAT = len(LABELS), len(LABELS)+1
N = len(LABELS)+2
CUES = (0,1,2,3,4,5,6,7,9,10,12,16,17,18,19,22,23,27,28,29,32,33,34,35,36,37,39,
        41,42,45,46,47,48,51,52,53,54,55,56,57,58,59,64,69,79,80,81,82,83,84,85,86,89,
        111,112,116,117,120,121,122,127,135,136,137,138,140,141)


def state(obs):
    return torch.stack((obs[...,0]+.5*obs[...,111], obs[...,1], obs[...,2], obs[...,121],
                        obs[...,56], obs[...,137], obs[...,127], obs[...,5], obs[...,6], stock(obs)), -1)


def labels(obs):
    future = obs[:,1:]
    exposed = (future[:,:,39]>.5) | (future[:,:,41:43].square().sum(-1)>.1)
    return torch.cat((state(future)-state(obs[:,:1]), future[:,:,55:56], exposed[:,:,None]),-1)


def windows(trace, sleep):
    obs, live, done = (trace[k] for k in ("obs","live","done"))
    n = len(obs)-HORIZON
    valid = live.unfold(0,HORIZON+1,1).all(-1) & ~done[:-1].unfold(0,HORIZON,1).any(-1)
    valid &= (obs[:n,:,[13,57,113]] < .5).all(-1)
    if sleep:
        deep = (obs[:,:,115]>.5) & live & ~done
        later = deep.clone()
        for t in range(len(obs)-2,-1,-1):
            later[t] |= live[t] & ~done[t] & later[t+1]
        valid &= later[HORIZON:]
        valid &= (obs[:,:,115]<.5).unfold(0,HORIZON,1)[:n].all(-1)
    t,i = valid.nonzero(as_tuple=True)
    future = torch.stack([obs[t+j,i] for j in range(HORIZON+1)],1)
    history = torch.cat((obs[t,i],trace["hidden"][t,i]),1)
    actions = torch.stack([trace["action"][t+j,i] for j in range(HORIZON)],1)
    return history, actions, labels(future), future[:,1:,87:111]


def initial(net, x):
    return torch.cat((net.encode(x),x[:,CUES]),1)


def features(net, z, action):
    next_z = net.advance(z,action)
    return next_z, torch.cat((next_z,next_z-z,action),-1)


def rollout(net, start, actions):
    z = start[:,:LATENT]
    steps = []
    for a in actions.unbind(1):
        z, step = features(net,z,a)
        steps.append(step)
    return torch.stack(steps,1)


class SequenceHead(nn.Module):
    def __init__(self):
        super().__init__()
        size = LATENT+len(CUES)
        self.register_buffer("center",torch.zeros(size))
        self.register_buffer("scale",torch.ones(size))
        self.register_buffer("magnitude",torch.ones(len(LABELS)))
        self.init = nn.Sequential(nn.Linear(size,96),nn.Tanh())
        self.gru = nn.GRU(2*LATENT+26,96,batch_first=True)
        self.project = nn.Sequential(nn.Linear(96,96),nn.SiLU(),nn.Linear(96,N+24+24+2))

    def begin(self, x):
        return self.init(((x-self.center)/self.scale).clamp(-6,6))[None].contiguous()

    def forward(self, steps, hidden):
        h,hidden = self.gru(steps,hidden)
        out = self.project(h)
        return out,hidden

    def decode(self, raw):
        return torch.cat((raw[...,:CONTACT]*self.magnitude,raw[...,CONTACT:N].sigmoid()),-1)

    def loss(self, x, steps, y, masks):
        raw,_ = self(steps,self.begin(x))
        err = raw[:,:,:CONTACT]-y[:,:,:CONTACT]/self.magnitude
        body = err.square().mean()
        risk = F.binary_cross_entropy_with_logits(raw[:,:,CONTACT:N],y[:,:,CONTACT:])
        allowed = F.binary_cross_entropy_with_logits(raw[:,:,N:N+24],masks)
        # The next action is a training target only. The GRU cannot read a future observation.
        future = steps[:,1:,-26:]
        verb = future[:,:,:24].argmax(-1)
        behavior = F.cross_entropy(raw[:,:-1,N+24:N+48].transpose(1,2),verb)
        motion = (raw[:,:-1,-2:].tanh()-future[:,:,-2:]).square().sum(-1)
        return body + risk + .3*allowed + .12*behavior + .12*(motion*(verb<2)).mean()


def restore(net, saved):
    if saved.get("format") not in ("EidosSequence1","EidosSequence2") or saved["labels"] != list(LABELS):
        raise ValueError("Format des trajectoires incompatible")
    frozen = {k:v for k,v in net.state_dict().items() if not k.startswith("readout.")}
    if frozen.keys()!=saved["frozen"].keys() or any(not torch.equal(v,saved["frozen"][k]) for k,v in frozen.items()):
        raise ValueError("Espace latent LeWM incompatible")
    with torch.random.fork_rng(devices=[]):
        models = [SequenceHead().eval() for _ in saved["members"]]
        for model, weights in zip(models,saved["members"]):
            model.load_state_dict(weights)
    if len(models)<2:
        raise ValueError("Deux prédicteurs au minimum pour estimer le désaccord")
    return models
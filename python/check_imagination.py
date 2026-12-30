"""Tests déterministes des fenêtres, des actions permises et du mode observateur."""
from copy import deepcopy

import torch

from anticipation import Anticipation
from food_model import FoodHead, examples, restore, targets
from imagination import imagine, eligible
from lewm import LeWM, NAMES
from ppo import LIFE_WIDTH


def check_windows():
    obs = torch.zeros(15,2,LIFE_WIDTH)
    obs[12,:,115] = 1
    trace = dict(obs=obs, live=torch.ones(15,2,dtype=torch.bool),
                 done=torch.zeros(15,2,dtype=torch.bool), hidden=torch.zeros(15,2,64),
                 action=torch.zeros(15,2,26))
    trace["done"][6,1] = True
    obs[:7,1,1] = 1
    x,_,_ = examples(trace, True)
    assert len(x)==9 and not x[:,1].any()
    obs[:,:,115] = 0
    assert len(examples(trace,True)[0])==0
    future = torch.zeros(3,6,LIFE_WIDTH)
    future[0,2:,111] = .25
    future[1,2:,10] = .33
    future[2,0,111] = .3
    future[2,1:,0] = .3
    truth = targets(future)
    assert truth[:,3].tolist()==[1,0,0]
    assert truth[:,2].tolist()==[0,1,0]


def check_attempts():
    obs = torch.zeros(7,2,LIFE_WIDTH)
    obs[-1,:,115] = 1
    obs[:,1,10] = .33
    obs[1,1,57] = 1
    action = torch.zeros(7,2,26)
    action[:,:,3] = 1
    trace = dict(obs=obs, action=action, live=torch.ones(7,2,dtype=torch.bool),
                 done=torch.zeros(7,2,dtype=torch.bool), hidden=torch.zeros(7,2,64))
    attempts = torch.zeros(24,2,2,dtype=torch.long)
    examples(trace, True, attempts)
    assert attempts[3].tolist()==[[2,0],[0,1]]
    obs[-1,:,115] = 0
    attempts.zero_()
    examples(trace, True, attempts)
    assert not attempts.any()


def check_shadow():
    net = LeWM().eval()
    ref = dict(format="EidosLeWM1",model=net.state_dict(),
               validation=dict(targets={k:dict(skill=.3,mae=0.) for k in NAMES}))
    weights = dict(format="EidosFood3",model=FoodHead().state_dict(),
                   frozen={k:v for k,v in net.state_dict().items() if not k.startswith("readout.")})
    control, probe = Anticipation(ref),Anticipation(ref)
    rng = torch.get_rng_state()
    probe.attach_food(weights)
    assert torch.equal(rng,torch.get_rng_state())
    probe = Anticipation(deepcopy(probe.save()))
    assert probe.imagination is not None
    obs = torch.zeros(5,LIFE_WIDTH)
    obs[:,0] = .3
    obs[:,1:4] = .8
    obs[:,37] = 1
    obs[:,87:89] = 1
    obs[1,39] = 1
    obs[2,1] = .1
    obs[3,13] = 1
    obs[4,37] = 0
    hidden,raw = torch.zeros(5,64),torch.randn(5,2)
    verbs = torch.zeros(5,dtype=torch.long)
    snap = [x.clone() for x in (obs,hidden,verbs,raw)]
    rng = torch.get_rng_state()
    assert eligible(obs).tolist()==[True,False,False,False,False]
    r = imagine(net,probe.imagination.head,obs,hidden,verbs,raw)
    assert not r["valid"][:,18:].any()
    assert not r["index"][1:].any()
    assert torch.equal(r["moves"][:,0],raw)
    assert r["valid"][torch.arange(5),r["index"]].all()
    for m in (control,probe):
        m.begin(8,[1,7,9,10,14])
    for t in range(8):
        args = t,[4,1,3,2,0],obs,hidden,verbs,raw
        assert torch.equal(control.record(*args),probe.record(*args))
    assert all(torch.equal(a,b) for a,b in zip(snap,(obs,hidden,verbs,raw)))
    assert torch.equal(rng,torch.get_rng_state())
    live = torch.ones(8,5,dtype=torch.bool)
    done = torch.zeros_like(live)
    done[6,4] = True
    live[7,4] = False
    probe.finish(live,done)
    out = probe.metrics()
    assert out["imagination_cases"]==8 and out["imagination_checked"]==2
    changed = deepcopy(weights)
    changed["frozen"]["center"][0] += 1
    try:
        restore(net,changed)
    except ValueError:
        pass
    else:
        raise AssertionError("Incompatible latent model")


if __name__=="__main__":
    torch.manual_seed(321)
    torch.set_num_threads(1)
    check_windows()
    check_attempts()
    check_shadow()
    print("Imagination checks OK")
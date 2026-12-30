"""Regression checks for censored targets, interventions and passive forecasts."""
from copy import deepcopy

import torch

from anticipation import Anticipation
from food_model import FoodHead
from hazards import HazardHead, TARGETS, examples, drink_counts
from lewm import LeWM,NAMES
from ppo import LIFE_WIDTH
from sequence_model import SequenceHead,LABELS,N
from sequence_planner import arbitrate,needs


def check_examples():
    obs = torch.zeros(9,3,LIFE_WIDTH)
    done = torch.zeros(9,3,dtype=torch.bool)
    live = ~done
    after = torch.zeros(9,3,3)
    done[2,0] = True
    live[3:,0] = False
    done[4,1] = True
    live[5:,1] = False
    after[5,1,1] = 1  # Cannot credit a later observation to a dead person.
    after[4,2,1] = .45
    after[5,2,0] = .9
    obs[6,2,69] = .9
    after[6,2,0] = .7  # Normal countdown.
    trace = dict(obs=obs,live=live,done=done,outcome=after,deaths=torch.tensor([3,1,0]),
                 action=torch.zeros(9,3,26),hidden=torch.zeros(9,3,64))
    x,a,y,fatal = examples(trace)
    assert len(x)==3+5+5
    assert y.sum(0).tolist()==[1,7,5] and int(fatal.sum())==1
    assert y[fatal].tolist()==[[1.,1.,0.]]
    after.zero_()
    other = examples(trace)
    assert torch.equal(x,other[0]) and torch.equal(a,other[1])


def check_drinking():
    obs = torch.zeros(4,2,LIFE_WIDTH)
    obs[0,0,36] = 1
    obs[0,0,27] = 1
    obs[0,0,16] = .05
    obs[1,0,57] = 1
    obs[0,1,65] = 1
    obs[1,1,57] = 1
    action = torch.zeros(4,2,26)
    action[:,:,4] = 1
    action[0,1,4] = 0
    action[0,1,15] = 1
    done = torch.zeros(4,2,dtype=torch.bool)
    done[2,1] = True
    counts = drink_counts(dict(obs=obs,live=torch.ones_like(done),done=done,action=action))
    assert counts.sum()==3 and counts[7,1]==1 and counts[23,1]==1 and counts[21,0]==1


def check_arbitration():
    obs = torch.zeros(6,LIFE_WIDTH)
    obs[:,1] = .2
    obs[:,36] = 1
    obs[:2,39] = 1
    obs[3,13] = 1
    assert needs(obs)[1].tolist()==[True,True,True,False,True,True]
    p = torch.zeros(6,3,3)
    p[:2,0,1] = .6
    p[:2,1,1] = .2
    p[:,2,2] = .7
    p[4,2,1] = .3
    sd = torch.zeros_like(p)
    sd[1,1,1] = .45
    valid = torch.ones(6,3,dtype=torch.bool)
    valid[5,2] = False
    result = dict(verbs=torch.tensor([[3,1,4]]).repeat(6,1),valid=valid)
    base = torch.zeros(6,3)
    index,*_ = arbitrate(obs,result,p,sd,base,torch.zeros(6,3,5,N),torch.ones_like(valid),base)
    assert index.tolist()==[1,0,2,0,0,0]
    assert int(result["escape"].sum())==1 and int(result["hydration"].sum())==1
    result["drink_start"] = torch.ones_like(base)
    result["drink_start"][2,2] = .02
    index,*_ = arbitrate(obs,result,p,sd,base,torch.zeros(6,3,5,N),torch.ones_like(valid),base)
    assert index[2]==0
    # The only candidate reducing bite risk here is a sprint to the right.
    result["moves"] = torch.zeros(6,3,2)
    result["moves"][:,1,0] = 2.
    obs[:,4] = 1.
    def guarded():
        return arbitrate(obs,result,p,sd,base,torch.zeros(6,3,5,N),
                         torch.ones_like(valid),base,mobility=True)[0][0]
    assert guarded()==1
    obs[0,32] = 1
    assert guarded()==0
    obs[0,32] = 0
    obs[0,4] = .04
    assert guarded()==0


def check_checkpoint():
    net = LeWM().eval()
    frozen = {k:v for k,v in net.state_dict().items() if not k.startswith("readout.")}
    source = dict(format="EidosLeWM1",model=net.state_dict(),
                  validation=dict(targets={k:dict(skill=.3,mae=0.) for k in NAMES}))
    weights = dict(format="EidosSequence2",mobility=True,labels=list(LABELS),frozen=frozen,
                   food=dict(format="EidosFood3",model=FoodHead().state_dict(),frozen=frozen),
                   hazards=dict(targets=list(TARGETS),models=[HazardHead().state_dict() for _ in range(2)]),
                   members=[SequenceHead().state_dict() for _ in range(2)],
                   validation=dict(skill={k:[.8]*5 for k in (*LABELS,"contact","threat")}))
    control,probe = Anticipation(source),Anticipation(source)
    rng = torch.get_rng_state()
    probe.attach_food(weights)
    obs = torch.zeros(2,LIFE_WIDTH)
    obs[:,36] = 1
    obs[:,87:89] = 1
    obs[:,91] = 1
    args = (0,[0,1],obs,torch.zeros(2,64),torch.zeros(2,dtype=torch.long),torch.zeros(2,2))
    for mind in (control,probe):
        mind.begin(1,[1,2])
    assert torch.equal(control.record(*args),probe.record(*args))
    probe.execute_plan = True
    active = Anticipation(deepcopy(probe.save()))
    assert active.execute_plan and active.imagination.planner.hazards is not None
    assert active.imagination.planner.mobility
    active.begin(1,[1,2])
    v,r,_ = active.imagination.observe(net,*args[2:],0,args[1],execute=True)
    assert obs[torch.arange(2),87+v].all()
    assert torch.isfinite(active.record(*args[:4],v,r)).all()
    assert torch.equal(rng,torch.get_rng_state())


if __name__=="__main__":
    torch.manual_seed(93)
    torch.set_num_threads(1)
    check_examples()
    check_drinking()
    check_arbitration()
    check_checkpoint()
    print("Hazard checks OK")
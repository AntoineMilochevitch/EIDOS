"""Fear may change preferences but never eligibility or physical observations."""
import torch

from coping import Coping,opportunities,regulate
from ppo import LIFE_WIDTH
from sequence_model import N
from sequence_planner import needs


def choice():
    obs = torch.zeros(7,LIFE_WIDTH)
    obs[:,0] = .45
    obs[:,1:6] = .85
    obs[:,10] = .5
    obs[:,121] = torch.tensor([0.,.119,.121,.9,.9,.9,.9])
    obs[4,0] = .05
    obs[6,39] = 1.
    assert opportunities(obs).all()
    result = dict(verbs=torch.tensor([[0,3]]).expand(7,2),valid=torch.ones(7,2,dtype=torch.bool))
    base = torch.zeros(7,2)
    base[:,1] = .145
    p = torch.zeros(7,2,3)
    p[6,1,:2] = .85
    experience = torch.zeros(7,24)
    experience[5:,3] = .8
    before = obs.clone()
    index,_,scores,available = regulate(obs,result,p,torch.zeros_like(p),base,torch.zeros(7,2,5,N),
                                        torch.zeros_like(base),experience,*needs(obs))
    assert available.all() and torch.equal(obs,before)
    assert abs(float(scores[1,1]-scores[2,1]))<.001
    # In a marginal situation fear matters. Need or past successes can outweigh it.
    assert index.tolist()==[1,1,1,0,1,1,0]
    result["valid"][:,1] = False
    assert not regulate(obs,result,p,torch.zeros_like(p),base,torch.zeros(7,2,5,N),
                        torch.zeros_like(base),experience,*needs(obs))[0].any()


def interrupt():
    obs = torch.zeros(3,LIFE_WIDTH)
    obs[:,57] = 1
    obs[:,58] = .65
    obs[:,59] = 4/23
    obs[:,1] = .1
    obs[:,2:6] = 1
    obs[:,121] = .9
    result = dict(verbs=torch.tensor([[23,4],[1,4],[23,4]]),
                  valid=torch.ones(3,2,dtype=torch.bool),follow_through=True)
    result["valid"][2,1] = False
    p = torch.zeros(3,2,3)
    p[1,1,:2] = .9
    base = torch.zeros(3,2)
    def decide():
        return regulate(obs,result,p,torch.zeros_like(p),base,torch.zeros(3,2,5,N),
                        base,torch.zeros(3,24),*needs(obs))[0]
    assert decide().tolist()==[1,0,0]
    result["follow_through"] = False
    assert not decide().any()


def learning():
    memory = Coping()
    memory.begin([20,30])
    obs = torch.zeros(2,LIFE_WIDTH)
    obs[:,1:6] = .8
    obs[:,121] = .9
    memory.record([0,1],obs,torch.tensor([3,3]))
    obs[:,57] = 1.
    memory.record([0,1],obs,torch.tensor([3,3]))
    # Reverse the order of individuals across a day boundary.
    memory.finish(torch.zeros(2,2,dtype=torch.bool))
    memory = Coping(memory.people)
    memory.begin([30,20])
    obs[:,57] = 0.
    obs[:,111] = .2
    obs[0,69] = 1.
    memory.record([0,1],obs,torch.tensor([0,0]))
    assert not memory.weights([0,1]).any()
    assert memory.metrics()["coping_successes"]==1 and memory.metrics()["coping_failures"]==1
    obs[:,13] = obs[:,115] = 1.
    memory.record([0,1],obs,torch.tensor([5,5]))
    weights = memory.weights([0,1])
    assert weights[0,3]<0<weights[1,3] and not weights[:,4].any()
    memory.record([0,1],obs,torch.tensor([5,5]))
    assert torch.equal(weights,memory.weights([0,1])) and memory.updates==2
    memory.finish(torch.tensor([[True,False]]))
    assert list(memory.people)==[20]
    memory.begin([31,20])
    assert not memory.weights([0]).any() and memory.weights([1])[0,3]>0


if __name__=="__main__":
    choice()
    interrupt()
    learning()
    print("Coping checks OK")
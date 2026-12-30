"""Navigation must stay personal, local, revisable, and independent from imagined trials."""
from copy import deepcopy
import torch

from autonomy import Navigation,goals,route_value
from ppo import LIFE_WIDTH


def check():
    obs = torch.zeros(3,LIFE_WIDTH)
    obs[:,0] = .8
    obs[:,1] = .1
    obs[:,51] = 1.
    obs[1,0:2] = torch.tensor([.1,.8])
    obs[2,57] = 1
    assert goals(obs)[0].tolist()==[1,2,0]
    sites = torch.tensor([[.3,0.,.7,-.3,0.,.6]]).expand(3,6)
    nav = Navigation()
    nav.begin([3,5,11])
    data = nav.prepare(obs,[0,1,2],sites)
    assert data[:,2].sign().tolist()==[1,-1,0]
    action = torch.tensor([[1.,0.],[-1.,0.],[1.,0.]])
    nav.record(obs,[0,1,2],data,torch.zeros(3,dtype=torch.long),action)
    obs[0,36] = 1
    for _ in range(6):
        nav.prepare(obs,[0,1,2],sites)
    assert nav.found==1 and nav.trials==2 and nav.updates==0
    assert not nav.people[3]["weights"].any()
    assert nav.people[5]["misses"]==[0,1]
    # Save midway, permute identities, deep sleep only in one individual.
    nav = Navigation(deepcopy(nav.people))
    nav.begin([5,3,11])
    obs[0,13] = obs[0,115] = 1
    for _ in range(2):
        nav.prepare(obs,[1,0,2],sites)
    assert nav.updates==1 and nav.people[3]["weights"][0,0]>0
    assert not nav.people[5]["weights"].any()
    nav.finish(torch.tensor([[True,False,False]]))
    assert set(nav.people)=={3,11}
    obs.zero_()
    obs[:,39] = 1
    obs[:,27] = 1
    obs[:,22] = .1
    obs[1:,34] = 1
    obs[2,33] = 1
    result = dict(verbs=torch.zeros(3,3,dtype=torch.long),
                  moves=torch.tensor([[[-2.,0.],[0.,2.],[0.,-2.]]]).expand(3,3,2))
    benefit = route_value(obs,data,result,torch.ones(3,dtype=torch.bool))
    assert not benefit[0].any()
    assert benefit[1,1]>benefit[1,0] and benefit[2,2]>benefit[2,1]
    assert not goals(obs)[0].any()
    print("Autonomy checks OK")


if __name__=="__main__":
    check()
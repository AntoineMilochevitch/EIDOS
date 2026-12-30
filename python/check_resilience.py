"""Paired decisions, identical forecasts, a different history or a different bearing."""
import torch

from coping import regulate, spatial_cost, searching, search_value
from sequence_planner import needs
from sequence_model import N
from ppo import LIFE_WIDTH


def check_water():
    obs = torch.zeros(8,LIFE_WIDTH)
    obs[:,1] = .08
    obs[:,47] = 1
    obs[1,32] = 1
    obs[2,36] = obs[3,65] = obs[4,39] = obs[5,57] = obs[6,13] = 1
    obs[7,1] = .3
    assert searching(obs).tolist()==[True,True]+[False]*6
    result = dict(verbs=torch.zeros(8,3,dtype=torch.long),valid=torch.ones(8,3,dtype=torch.bool),
                  moves=torch.tensor([[[-2.,0.],[2.,0.],[0.,2.]]]).repeat(8,1,1),
                  water_search=True,recall=torch.zeros(8,4))
    scores = search_value(obs,result)
    assert scores[0,1]>scores[0,2]>scores[0,0] and scores[1,1]<scores[1,2]
    base = torch.zeros(8,3)
    p = torch.zeros(8,3,3)
    def decide():
        return regulate(obs,result,p,torch.zeros_like(p),base,torch.zeros(8,3,5,N),
                        base,torch.zeros(8,24),*needs(obs))[0]
    assert decide()[:2].tolist()==[1,2]
    p[0,1,:2] = .9
    assert decide()[0]!=1
    result["water_search"] = False
    assert not decide()[:2].any()


def check():
    obs = torch.zeros(6,LIFE_WIDTH)
    obs[:,0:6] = .9
    obs[:,27] = 1
    obs[:,121] = .95
    obs[2:5,39] = 1
    obs[2:5,22] = -.1
    obs[4,32] = 1  # Wall on the escape side
    obs[5,0] = 0
    recall = torch.tensor([[.4,0.,.9,0.]]).repeat(6,1)
    recall[1,3] = 1
    recall[3,:] = 0
    result = dict(verbs=torch.zeros(6,2,dtype=torch.long),valid=torch.ones(6,2,dtype=torch.bool),
                  moves=torch.tensor([[[2.,0.],[-2.,0.]]]).repeat(6,1,1),recall=recall)
    base = torch.zeros(6,2)
    forecast = torch.zeros(6,2,3)
    idx,_,score,available = regulate(obs,result,forecast,forecast,base,torch.zeros(6,2,5,N),
                                    base,torch.zeros(6,24),*needs(obs))
    # With no alert the traveller detours, then resumes the original walk after safe visits.
    assert idx.tolist()[:4]==[1,0,0,0]
    assert torch.equal(score[2],score[3]) and score[4,0]<score[2,0]
    assert score[5,0]>score[0,0] and available.all() and score.isfinite().all()
    result["valid"][0,1] = False
    assert regulate(obs,result,forecast,forecast,base,torch.zeros(6,2,5,N),
                    base,torch.zeros(6,24),*needs(obs))[0][0]==0
    result["escape_adjustment"] = False
    cost = spatial_cost(obs,result,needs(obs)[0],base)
    assert cost[0,0]>0 and not cost[2:5].any()
    result["escape_adjustment"] = True
    result["recall"].zero_()
    cost = spatial_cost(obs,result,needs(obs)[0],base)
    assert cost[2,0]<cost[2,1] and not cost[:2].any()
    assert not spatial_cost(obs,result,needs(obs)[0],base)[0].any()


if __name__=="__main__":
    check()
    check_water()
    print("9.6 OK")
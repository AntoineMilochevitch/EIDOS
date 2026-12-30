"""Audit identity and replay invariants for the phase 9.5 probes."""
import torch

from coping import Coping
from probe_history_unity import assignment,CASES
from probe_individuals import pairs,offdiag,stability,replay
from sequence_model import N,LABELS,SequenceHead
from sequence_planner import Planner
from hazards import HazardHead,TARGETS
from food_model import FoodHead
from lewm import LeWM
from ppo import LIFE_WIDTH


def controls():
    n = 7
    slots = torch.stack([assignment(list(CASES)*4,j,n) for j in range(n)])
    for c in range(len(CASES)):
        assert (torch.bincount(slots[:,c::4].flatten(),minlength=n)==4).all()
    same = torch.zeros(7,18)
    assert offdiag(pairs(same,same))==0
    assert stability(same,same,95)["permutation_p"]==1.
    distinct = torch.eye(7)
    assert stability(distinct,distinct,95)["advantage"]>0
    assert stability(distinct,distinct.roll(1,0),95)["advantage"]<0


@torch.no_grad()
def direct():
    net = LeWM().eval()
    frozen = {k:v for k,v in net.state_dict().items() if not k.startswith("readout.")}
    weights = dict(format="EidosSequence2",labels=list(LABELS),frozen=frozen,
                   food=dict(format="EidosFood3",model=FoodHead().state_dict(),frozen=frozen),
                   hazards=dict(targets=list(TARGETS),models=[HazardHead().state_dict() for _ in range(2)],
                                drink_start=torch.full((24,),.8)),
                   members=[SequenceHead().state_dict() for _ in range(2)],
                   validation=dict(skill={k:[.8]*5 for k in (*LABELS,"contact","threat")}))
    planner = Planner(net,weights)
    planner.coping = Coping()
    planner.coping.begin([19,3,7])
    for person in planner.coping.people.values():
        person["weights"] = torch.rand(24)*2-1
    obs = torch.zeros(3,LIFE_WIDTH)
    obs[:,0:6] = .45
    obs[:,87:92] = 1
    obs[:,36:38] = 1
    obs[:,121] = .75
    obs[1,39] = 1
    args = net,obs,torch.randn(3,64),torch.tensor([0,2,3]),torch.randn(3,2)
    cache = {}
    planner.decide(*args,capture=cache)
    for ids in ([0,1,2],[2,0,1]):
        r = planner.decide(*args,slots=ids)
        index = r["index"]
        v = r["verbs"][torch.arange(3),index]
        code = 32*v+torch.where(v<2,index,0)
        assert torch.equal(code,replay(cache,torch.arange(3),planner.coping.weights(ids)))
        assert torch.equal(code.flip(0),replay(cache,torch.tensor([2,1,0]),planner.coping.weights(ids).flip(0)))


if __name__=="__main__":
    torch.set_num_threads(1)
    torch.manual_seed(95)
    controls()
    direct()
    print("Individual checks OK")
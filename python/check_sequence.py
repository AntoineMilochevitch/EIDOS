"""Contrôles de la planification à cinq gestes, sans lecteur Unity ni poids externes."""
import torch

from anticipation import Anticipation
from food_model import FoodHead
from lewm import LeWM, NAMES, HORIZON
from ppo import LIFE_WIDTH
from sequence_model import SequenceHead, LABELS, N, windows, initial, rollout
from sequence_planner import follow, cautious


def check_windows():
    obs = torch.zeros(15,2,LIFE_WIDTH)
    trace = dict(obs=obs,live=torch.ones(15,2,dtype=torch.bool),
                 done=torch.zeros(15,2,dtype=torch.bool),hidden=torch.zeros(15,2,64),
                 action=torch.zeros(15,2,26))
    obs[12,:,115] = 1
    trace["done"][6,1] = True
    obs[:7,1,1] = 1
    x,a,y,masks = windows(trace,True)
    assert len(x)==9 and not x[:,1].any() and not y[:,:,1].any()
    assert a.shape==(9,5,26) and masks.shape==(9,5,24)
    obs[12,:,115] = 0
    assert len(windows(trace,True)[0])==0


@torch.no_grad()
def check_plans():
    net = LeWM().eval()
    frozen = {k:v for k,v in net.state_dict().items() if not k.startswith("readout.")}
    food = dict(format="EidosFood3",model=FoodHead().state_dict(),frozen=frozen)
    ref = dict(format="EidosLeWM1",model=net.state_dict(),
               validation=dict(targets={k:dict(skill=.3,mae=0.) for k in NAMES}))
    weights = dict(format="EidosSequence1",labels=list(LABELS),frozen=frozen,food=food,
                   members=[SequenceHead().state_dict() for _ in range(2)],
                   validation=dict(skill={k:[.8]*5 for k in (*LABELS,"contact","threat")}))
    mind = Anticipation(ref)
    rng = torch.get_rng_state()
    mind.attach_food(weights)
    assert not mind.execute_plan
    mind.execute_plan = True
    mind = Anticipation(mind.save())
    assert mind.execute_plan
    agent = mind.imagination
    agent.reset(1,4)
    planner = agent.planner
    obs = torch.zeros(4,LIFE_WIDTH)
    obs[:,0] = .3
    obs[:,1:6] = .8
    obs[:,37] = 1
    obs[:,87:89] = 1
    obs[1,39],obs[2,56],obs[3,121] = 1,.2,.17
    assert cautious(obs).tolist()==[True,False,False,False]
    hidden = torch.zeros(4,64)
    x = torch.cat((obs,hidden),1)
    action = torch.zeros(4,26)
    action[:,0] = 1
    p,plan = planner.paths(net,x,action)
    assert p.shape==(2,8,HORIZON,N)
    assert torch.equal(plan[:,0],action.repeat_interleave(2,0))
    assert torch.equal(p[:,::2,0],p[:,1::2,0])
    start = initial(net,x)
    branch = plan[::2].clone()
    steps = rollout(net,start,branch)
    branch[:,-1,-1] += .5
    other = rollout(net,start,branch)
    assert torch.equal(steps[:,:-1],other[:,:-1]) and not torch.equal(steps,other)
    # A single legal non-locomotion verb must have zero motion in both branches.
    logits = torch.full((1,N+50),-10.)
    logits[0,N+3] = 10
    assert follow(logits,True)[:,3].sum()==2 and not follow(logits,True)[:,-2:].any()
    verb,raw = torch.zeros(4,dtype=torch.long),torch.zeros(4,2)
    result = planner.decide(net,obs,hidden,verb,raw)
    assert not result["index"][1:].any()
    assert result["valid"][torch.arange(4),result["index"]].all()
    # Force an admissible deviation to test the application mask independently of weights.
    result["index"][0] = 1
    planner.decide = lambda *args: {k:v[[0,2,3]] for k,v in result.items()}
    for execute in (False,True):
        v,r,applied = agent.observe(net,obs,hidden,verb,raw,0,[3,1,0,2],execute=execute)
        assert applied.tolist()==[execute,False,False,False]
        assert torch.equal(v,verb) and not raw.any() and bool(r[0].any())==execute
        assert torch.equal(r[1:],raw[1:])
    assert torch.equal(rng,torch.get_rng_state())


if __name__=="__main__":
    torch.manual_seed(92)
    torch.set_num_threads(1)
    check_windows()
    check_plans()
    print("Sequence checks OK")
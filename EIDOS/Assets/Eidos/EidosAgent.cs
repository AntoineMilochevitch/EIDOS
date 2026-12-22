using UnityEngine;
using Unity.MLAgents;
using Unity.MLAgents.Actuators;
using Unity.MLAgents.Policies;
using Unity.MLAgents.Sensors;

namespace Eidos
{
    public sealed class EidosAgent : Agent
    {
        public const int Branch=(int)Verb.Cancel+1, Width=87+Branch+9+6;
        public Simulation sim;
        public int slot;
        public static EidosAgent Create(Simulation owner,int index)
        {
            var obj=new GameObject("Individu "+(index+1));
            obj.SetActive(false);
            obj.transform.SetParent(owner.transform);
            var bp=obj.AddComponent<BehaviorParameters>();
            bp.BehaviorName=owner.ppo ? "EidosPPO2" : "EidosV3";
            bp.BrainParameters.VectorObservationSize=Width;
            bp.BrainParameters.ActionSpec=new ActionSpec(2,new[]{Branch});
            var agent=obj.AddComponent<EidosAgent>();
            agent.sim=owner; agent.slot=index;
            obj.SetActive(true);
            return agent;
        }
        public override void CollectObservations(VectorSensor sensor)
        {
            World w=sim.world;
            Person p=w.people[slot];
            var v=sim.views[slot];
            sensor.AddObservation(p.energy); sensor.AddObservation(p.water);
            sensor.AddObservation(p.health); sensor.AddObservation(p.rest);
            sensor.AddObservation(p.stamina); sensor.AddObservation(p.safety);
            sensor.AddObservation(p.stress); sensor.AddObservation(p.dopamine);
            sensor.AddObservation(p.age/100); sensor.AddObservation(p.Fitness);
            sensor.AddObservation((float)p.food/p.Pack(w.rules)); sensor.AddObservation(p.wood/6f);
            sensor.AddObservation(w.Light); sensor.AddObservation(p.sleeping);
            sensor.AddObservation(p.slept); sensor.AddObservation(p.illness/w.rules.sicknessSeconds);
            sensor.AddObservation(v.water/v.range); sensor.AddObservation(v.fruit/v.range);
            sensor.AddObservation(v.shelter/v.range); sensor.AddObservation(v.danger/v.range);
            sensor.AddObservation(v.other/v.range);
            sensor.AddObservation(v.camp!=null && v.camp.stock>0);
            sensor.AddObservation(v.range/14f);
            sensor.AddObservation(p.fear); sensor.AddObservation(p.curiosity);
            sensor.AddObservation(p.strength); sensor.AddObservation(p.sociability);
            sensor.AddObservation(World.Solid(w.At(p.pos+Vector2.right)));
            sensor.AddObservation(World.Solid(w.At(p.pos+Vector2.up)));
            sensor.AddObservation(World.Solid(w.At(p.pos+Vector2.left)));
            sensor.AddObservation(World.Solid(w.At(p.pos+Vector2.down)));
            sensor.AddObservation(v.seesWater); sensor.AddObservation(v.bush!=null);
            sensor.AddObservation(v.camp!=null); sensor.AddObservation(v.seesPredator);
            sensor.AddObservation(v.friend!=null);
            sensor.AddObservation(v.sound); sensor.AddObservation(v.footsteps);
            sensor.AddObservation(v.scent); sensor.AddObservation(v.stream);
            sensor.AddObservation(v.prey/v.range);
            sensor.AddObservation(p.heading); sensor.AddObservation(p.velocity/7);
            sensor.AddObservation(p.contact); sensor.AddObservation(p.painLevel);
            sensor.AddObservation(p.jobTotal>0); sensor.AddObservation(p.Progress);
            sensor.AddObservation((float)p.action/(Branch-1)); sensor.AddObservation(v.seesPrey);
            sensor.AddObservation(p.stone/5f); sensor.AddObservation(p.fibre/5f);
            sensor.AddObservation(p.herbs/3f); sensor.AddObservation((float)p.fish/p.Pack(w.rules));
            sensor.AddObservation((float)p.doses/w.rules.flaskDoses); sensor.AddObservation(p.flask);
            sensor.AddObservation(p.axe); sensor.AddObservation(p.basket); sensor.AddObservation(p.injured/5);
            sensor.AddOneHotObservation((int)w.Region(p.pos),6);
            sensor.AddOneHotObservation((int)w.weather,3);
            for(int i=0;i<8;i++) sensor.AddObservation(w.Ray(p,v,i));
            for(int i=0;i<Branch;i++)
                sensor.AddObservation(w.CanAttempt(p,(Verb)i,v));
            sensor.AddObservation(p.digesting); sensor.AddObservation(p.nausea);
            sensor.AddObservation(p.Resting && !p.sleeping);
            sensor.AddObservation(p.sleeping && !p.deep); sensor.AddObservation(p.deep);
            sensor.AddObservation(p.sleepDebt); sensor.AddObservation(p.inertia);
            sensor.AddObservation(w.Dryness); sensor.AddObservation(w.Dry);
            // Counters for diagnostics only. The policy never receives these six fields.
            sensor.AddObservation((float)p.meals); sensor.AddObservation((float)p.drinks);
            sensor.AddObservation(p.wasted); sensor.AddObservation((float)p.sleepBouts);
            sensor.AddObservation(p.deepTicks*World.Dt); sensor.AddObservation(p.sleepingTicks*World.Dt);
        }
        public override void OnActionReceived(ActionBuffers actions)
        {
            var c=actions.ContinuousActions;
            sim.actions[slot]=new Intent(new Vector2(c[0],c[1]),(Verb)actions.DiscreteActions[0]);
        }
    }
}
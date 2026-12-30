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
            bp.BehaviorName=owner.Autonomy ? "EidosMind3" : owner.Resilience ? "EidosMind2" : owner.Predictive ? "EidosMind1" : owner.Persistent ? "EidosLife1" : owner.ppo ? "EidosPPO2" : "EidosV3";
            bp.BrainParameters.VectorObservationSize=Width+(owner.Persistent ? 25 : 0)+(owner.Resilience ? 4 : 0)+(owner.Autonomy ? 6 : 0);
            bp.BrainParameters.ActionSpec=new ActionSpec(owner.Predictive ? 6 : 2,new[]{Branch});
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
            var history=w.biographical ? p.story : null;
            sensor.AddObservation(Mathf.Clamp01(p.fear+(history?.vigilance ?? 0)));
            sensor.AddObservation(Mathf.Clamp01(p.curiosity+(history?.exploration ?? 0)));
            sensor.AddObservation(p.strength);
            sensor.AddObservation(Mathf.Clamp01(p.sociability+(history?.sociability ?? 0)));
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
            if(sim.Persistent)
            {
                if(w.affective)
                {
                    var a=p.mood;
                    sensor.AddObservation(a.seeking); sensor.AddObservation(a.alarm);
                    sensor.AddObservation(a.anger); sensor.AddObservation(a.care);
                    sensor.AddObservation(a.separation); sensor.AddObservation(a.play); sensor.AddObservation(a.desire);
                    void Signal(Vector4 s)
                    {
                        sensor.AddObservation(s.x); sensor.AddObservation(s.y);
                        sensor.AddObservation(s.z); sensor.AddObservation(s.w);
                    }
                    Signal(a.Signal); Signal(v.signal);
                    sensor.AddObservation(a.trust); sensor.AddObservation(a.calm);
                    sensor.AddObservation(a.relief); sensor.AddObservation(a.surprise);
                    sensor.AddObservation(p.patience); sensor.AddObservation(Mathf.Clamp01(p.impulsivity-(history?.tolerance ?? 0))); sensor.AddObservation(p.pain);
                    sensor.AddObservation(v.friend!=null && v.friend.id==a.familiar ? a.bond : 0);
                    sensor.AddObservation(w.rules.emotionalGain);
                }
                else for(int i=0;i<24;i++) sensor.AddObservation(0f);
            }
            // Counters and identity are excluded from the policy.
            sensor.AddObservation((float)p.meals); sensor.AddObservation((float)p.drinks);
            sensor.AddObservation(p.wasted); sensor.AddObservation((float)p.sleepBouts);
            sensor.AddObservation(p.deepTicks*World.Dt); sensor.AddObservation(p.sleepingTicks*World.Dt);
            if(sim.Resilience)
            {
                sensor.AddObservation(p.story.recallOffset);
                sensor.AddObservation(p.story.remembered);
                sensor.AddObservation(p.story.reassurance);
            }
            if(sim.Autonomy)
            {
                sensor.AddObservation(p.story.RecallSite(p,true));
                sensor.AddObservation(p.story.RecallSite(p,false));
            }
            if(sim.Persistent) sensor.AddObservation((float)p.id);
        }
        public override void OnActionReceived(ActionBuffers actions)
        {
            // A reset can retire several slots while ML-Agents still dispatches the old batch.
            if(slot<0 || !sim.AcceptActions) return;
            var c=actions.ContinuousActions;
            if(sim.Predictive)
                sim.world.people[slot].mood.Forecast(c[2],c[3],c[4],c[5]);
            sim.actions[slot]=new Intent(new Vector2(c[0],c[1]),(Verb)actions.DiscreteActions[0]);
        }
    }
}
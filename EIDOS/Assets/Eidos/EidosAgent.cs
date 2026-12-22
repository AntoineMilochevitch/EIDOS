using UnityEngine;
using Unity.MLAgents;
using Unity.MLAgents.Actuators;
using Unity.MLAgents.Policies;
using Unity.MLAgents.Sensors;

namespace Eidos
{
    public sealed class EidosAgent : Agent
    {
        public const int Width=36;
        public Simulation sim;
        public int slot;
        public static EidosAgent Create(Simulation owner,int index)
        {
            var obj=new GameObject("Individu "+(index+1));
            obj.SetActive(false);
            obj.transform.SetParent(owner.transform);
            var bp=obj.AddComponent<BehaviorParameters>();
            bp.BehaviorName="EidosV1";
            bp.BrainParameters.VectorObservationSize=Width;
            bp.BrainParameters.ActionSpec=new ActionSpec(2,new[]{11});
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
            sensor.AddObservation(p.food/4f); sensor.AddObservation(p.wood/5f);
            sensor.AddObservation(w.Light); sensor.AddObservation(p.sleeping);
            sensor.AddObservation(p.slept); sensor.AddObservation(p.illness/100f);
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
        }
        public override void OnActionReceived(ActionBuffers actions)
        {
            var c=actions.ContinuousActions;
            sim.actions[slot]=new Intent(new Vector2(c[0],c[1]),(Verb)actions.DiscreteActions[0]);
        }
    }
}
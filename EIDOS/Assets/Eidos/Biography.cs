using System;
using System.Collections.Generic;
using UnityEngine;

namespace Eidos
{
    // One person's experienced events. No scan of the map or of another mind.
    public enum Experience { Threat, Recovery, Resource, Failure, Success, Company, Help }
    [Serializable]
    public sealed class Episode
    {
        public Experience kind;
        public int tick, other, repetitions;
        public Vector2 place;
        public Verb action;
        public float strength;
        public bool consolidated;
        public float reassurance, safeEvidence;
        public bool dangerReturned;
    }

    // Only sites where the person actually drank or harvested. No access to world state.
    [Serializable]
    public sealed class ResourceSite
    {
        public Vector2 pos;
        public bool water, pending;
        public float confidence;
    }

    [Serializable]
    public sealed class Biography
    {
        public const int Limit=24;
        public List<ResourceSite> sites=new();

        public void TrackSites(Person p,World.View view,Rules rules,int tick,bool completed)
        {
            if(p.deep && !deep)
                foreach(var site in sites)
                    if(site.pending)
                    {
                        site.confidence+=.45f*(1-site.confidence);
                        site.pending=false;
                    }
            if(tick%10==0)
            {
                float decay=Mathf.Exp(-Mathf.Log(2)/Mathf.Max(1,rules.memoryHalfLife));
                for(int i=sites.Count-1;i>=0;i--)
                {
                    var site=sites[i];
                    site.confidence*=decay;
                    // Repeated visits without the expected sensory cue weaken the recollection.
                    bool missing=site.water ? !view.seesWater && view.stream==default :
                                              view.bush==null && view.scent==default;
                    if(!p.sleeping && missing && (site.pos-p.pos).sqrMagnitude<4)
                        site.confidence*=.75f;
                    if(site.confidence<.04f) sites.RemoveAt(i);
                }
            }
            if(!completed || (p.action!=Verb.Drink && p.action!=Verb.Gather)) return;
            bool water=p.action==Verb.Drink;
            Vector2 pos=p.pos+(water ? view.water : view.fruit);
            var found=sites.Find(s=>s.water==water && (s.pos-pos).sqrMagnitude<4);
            if(found==null)
            {
                if(sites.Count>=12)
                {
                    int weakest=0;
                    for(int i=1;i<sites.Count;i++)
                        if(sites[i].confidence<sites[weakest].confidence) weakest=i;
                    sites.RemoveAt(weakest);
                }
                found=new ResourceSite{water=water};
                sites.Add(found);
            }
            found.pos=pos;
            found.pending=true;
            found.confidence+=.5f*(1-found.confidence);
        }

        public Vector3 RecallSite(Person p,bool water)
        {
            Vector3 best=default;
            if(p.sleeping) return best;
            foreach(var site in sites)
            {
                if(site.water!=water) continue;
                var offset=(site.pos-p.pos)/32f;
                float salience=site.confidence*(1-offset.sqrMagnitude);
                if(salience>best.z) best=new Vector3(offset.x,offset.y,salience);
            }
            return best;
        }
        public List<Episode> episodes=new();
        // Changes around inherited temperament. These four values change only in deep sleep.
        public float vigilance, exploration, tolerance, sociability;
        public Vector4 evidence;
        // A signed background mood, independent of the four long-term trait offsets.
        public float mood;
        public int consolidations, events, lastThreat, nextFailure, nextCompany, nextSuccess;
        public bool threatened, deep;
        public float peak, safeSeconds;
        public int companion;
        public float together, initialTone;
        public int resolveAt;
        public bool pending;
        public Vector2 recallOffset;
        public float remembered, reassurance;
        public float warning, comfort, recognition, resistance;

        public void Remember(Person p,Experience kind,float impact,int tick,int other=0,Verb action=Verb.Walk)
        {
            impact=Mathf.Clamp01(impact);
            if(impact<=0) return;
            // Always admit the new event. Preserve recent episodes and strong long-term associations.
            float Retention(Episode item) => item.strength+(item.consolidated ? .2f : 0);
            int weakest=0;
            Episode e=null;
            for(int i=0;i<episodes.Count;i++)
            {
                var old=episodes[i];
                // Ordered by last occurrence. The six most recent entries cannot be evicted.
                if(i<Limit-6 && Retention(old)<Retention(episodes[weakest])) weakest=i;
                if(old.kind==kind && old.other==other && old.action==action &&
                   (other!=0 || (old.place-p.pos).sqrMagnitude<4))
                {
                    e=old;
                    episodes.RemoveAt(i);
                    break;
                }
            }
            if(e==null)
            {
                if(episodes.Count==Limit) episodes.RemoveAt(weakest);
                e=new Episode{kind=kind,other=other,action=action};
            }
            episodes.Add(e);
            e.place=p.pos;
            e.strength+=impact*(1-e.strength);
            e.repetitions++;
            e.tick=tick;
            events++;
            // Evidence comes from actual outcomes only. Recalling a threat cannot teach it again.
            pending=true;
            Vector4 outcome=kind switch
            {
                Experience.Threat => new(1,-.55f,0,0),
                Experience.Recovery => new(-.45f,.3f,0,0),
                Experience.Resource => new(0,.2f,0,0),
                Experience.Failure => new(0,-.12f,0,0),
                Experience.Success => new(0,.15f,0,0),
                Experience.Company => new(0,0,0,Mathf.Clamp(3*(p.mood.valence-initialTone),-1,1)),
                Experience.Help => new(0,0,0,(1-p.energy)/e.repetitions),
                _ => default
            };
            evidence+=outcome*impact;
        }

        void Consolidate(Rules r)
        {
            if(!pending) return;
            pending=false;
            float Learn(float offset,float input)
            {
                float rate=r.longMemory ? r.slowPlasticity : r.plasticity;
                if(input==0) return offset*(1-.05f*rate);
                float target=r.personalityRange*input/(1+Mathf.Abs(input));
                return Mathf.Lerp(offset,target,rate);
            }
            vigilance=Learn(vigilance,evidence.x);
            exploration=Learn(exploration,evidence.y);
            tolerance=Learn(tolerance,evidence.z);
            sociability=Learn(sociability,evidence.w);
            foreach(var e in episodes)
                {
                    if(e.strength>=.55f || e.repetitions>=2) e.consolidated=true;
                    if(e.dangerReturned) e.reassurance*=.25f;
                    e.reassurance+=(1-e.reassurance)*.6f*e.safeEvidence;
                    e.safeEvidence=0;
                    e.dangerReturned=false;
                }
            evidence=default;
            consolidations++;
        }

        public void Advance(Person p,World.View view,Rules r,int tick,bool failed,Verb attempted,bool completed,float gain,bool resilience=false)
        {
            if(p.deep && !deep) Consolidate(r);
            deep=p.deep;
            recallOffset=default;
            remembered=reassurance=0;
            warning=comfort=recognition=resistance=0;
            float danger=1-p.safety;
            int neighbour=view.friend?.id ?? 0;
            if(!p.sleeping)
            {
                if(danger>=.4f)
                {
                    if(!threatened || (danger>peak+.15f && tick-lastThreat>=10))
                    {
                        Remember(p,Experience.Threat,danger,tick);
                        lastThreat=tick;
                    }
                    threatened=true;
                    safeSeconds=0;
                    peak=Mathf.Max(peak,danger);
                }
                else if(threatened)
                {
                    safeSeconds=danger<.1f ? safeSeconds+World.Dt : 0;
                    if(safeSeconds>=4)
                    {
                        Remember(p,Experience.Recovery,peak,tick);
                        peak=0;
                        threatened=false;
                    }
                }
                // Evaluate the recovery ten seconds later, or when the agent solves a task.
                bool usefulAction=completed && (gain>.002f || p.action==Verb.Gather || p.action==Verb.Fish);
                if(resolveAt>0 && (tick>=resolveAt || usefulAction))
                {
                    if(tick<=resolveAt)
                    {
                        evidence.z+=usefulAction ? .45f : .15f-p.mood.anger;
                        pending=true;
                    }
                    resolveAt=0;
                }
                if(failed && tick>=nextFailure)
                {
                    Remember(p,Experience.Failure,.22f,tick,0,attempted);
                    nextFailure=tick+150;
                    resolveAt=tick+100;
                }
                if(completed && gain>.002f)
                    Remember(p,Experience.Resource,Mathf.Sqrt(gain),tick,0,p.action);
                if(usefulAction && tick>=nextSuccess)
                {
                    Remember(p,Experience.Success,.35f,tick,0,p.action);
                    nextSuccess=tick+150;
                }
                // A calm encounter needs sustained contact. Presence during a threat is never blamed.
                if(neighbour!=companion) {companion=neighbour;together=0;}
                if(neighbour!=0 && danger<.1f && p.painLevel<.15f && view.signal.z<.25f)
                {
                    if(together==0) initialTone=p.mood.valence;
                    together+=World.Dt;
                    if(together>=4 && tick>=nextCompany)
                    {
                        Remember(p,Experience.Company,.32f,tick,neighbour);
                        nextCompany=tick+200;
                        together=0;
                    }
                }
                else together=0;
            }
            else {together=0;companion=0;resolveAt=0;}

            float radius=Mathf.Max(.1f,r.recallRadius);
            float decay=tick%10==0 ? Mathf.Log(2)/Mathf.Max(1,r.memoryHalfLife) : 0;
            float success=0;
            for(int i=episodes.Count-1;i>=0;i--)
            {
                var e=episodes[i];
                if(decay>0) e.strength*=Mathf.Exp(-decay*(e.consolidated ? .2f : 1));
                if(e.strength<.015f) {episodes.RemoveAt(i);continue;}
                if(p.sleeping || (e.tick==tick && !(resilience && e.kind==Experience.Threat))) continue;
                if(e.other!=0)
                {
                    if(e.other==neighbour) recognition=Mathf.Max(recognition,e.strength);
                    continue;
                }
                float near=1-(e.place-p.pos).sqrMagnitude/(radius*radius);
                if(near<=0) continue;
                float strength=near*e.strength;
                if(e.kind==Experience.Threat)
                {
                    if(resilience)
                    {
                        // Only the person's own sensory experience can revise the association.
                        if(danger>=.4f || view.sound!=default)
                        {
                            e.safeEvidence=0;
                            e.dangerReturned=pending=true;
                        }
                        else if(!view.seesPredator && danger<.1f && p.painLevel<.1f && !failed)
                        {
                            float exposure=World.Dt+(completed && gain>.002f ? 3f : 0f);
                            e.safeEvidence=Mathf.Min(1,e.safeEvidence+near*exposure/Mathf.Max(1,r.safeRevisitSeconds));
                            pending=true;
                        }
                        float proof=e.dangerReturned ? 0 : e.reassurance;
                        float alarm=strength*(1-.7f*proof);
                        if(alarm>warning)
                        {
                            warning=alarm;
                            remembered=strength;
                            reassurance=proof;
                            recallOffset=(e.place-p.pos)/radius;
                        }
                        continue;
                    }
                    warning=Mathf.Max(warning,strength);
                    if(danger<.1f && p.painLevel<.1f)
                        e.strength*=1-World.Dt*near/Mathf.Max(1,r.safeRevisitSeconds);
                }
                if(e.kind==Experience.Resource || e.kind==Experience.Recovery)
                    comfort=Mathf.Max(comfort,strength);
                if(e.kind==Experience.Failure && e.action==attempted)
                    resistance=Mathf.Max(resistance,strength);
                if(e.kind==Experience.Success && e.action==attempted)
                    success=Mathf.Max(success,strength);
            }
            resistance=Mathf.Max(0,resistance-success);
        }
    }
}
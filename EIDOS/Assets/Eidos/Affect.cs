using System;
using UnityEngine;

namespace Eidos
{
    // Dimensionless functional states. The static traits (fear, curiosity, etc.) live on Person.
    [Serializable]
    public sealed class Affect
    {
        public float seeking, alarm, anger, care, separation, play, desire;
        public float valence, activation, hostility, openness;
        public float trust, calm, relief, expected, surprise;
        public int familiar;
        public float bond, absence, dangerTrace;
        public Vector2 dangerPlace;

        // Predictions are evidence about changes, not additional motor commands.
        public float expectedFear, expectedTone, expectedCare, toneError;
        public float apprehension, anticipation, concern, reaction;

        public void Forecast(float fear,float tone,float social,float error)
        {
            expectedFear=Mathf.Clamp01(fear);
            expectedTone=Mathf.Clamp(tone,-1,1);
            expectedCare=Mathf.Clamp01(social);
            toneError=Mathf.Clamp(error,-1,1);
        }

        public Vector4 Signal => new(valence,activation,hostility,openness);

        public void Connect(int other,float amount)
        {
            if(familiar!=other)
            {
                if(bond>amount) return;
                familiar=other; bond=0;
            }
            bond=Mathf.Clamp01(bond+amount);
            absence=0;
        }

        public void Advance(Person p,World.View view,Rules rules,float gain,bool failed,Biography memory=null)
        {
            float dt=World.Dt;
            float Approach(float from,float target,float seconds) =>
                Mathf.Lerp(from,Mathf.Clamp01(target),dt/Mathf.Max(dt,seconds));
            float weight=rules.predictionGain;
            float recall=rules.recallGain;
            float mood=rules.longMemory && memory!=null ? rules.moodGain*memory.mood : 0;
            float fear=Mathf.Clamp01(p.fear+(memory?.vigilance ?? 0));
            float curiosity=Mathf.Clamp01(p.curiosity+(memory?.exploration ?? 0));
            float tolerance=memory?.tolerance ?? 0;
            float impulsivity=Mathf.Clamp01(p.impulsivity-tolerance);
            float social=Mathf.Clamp01(p.sociability+(memory?.sociability ?? 0));
            float recognition=recall*(memory?.recognition ?? 0);
            float safety=recall*(memory?.comfort ?? 0);
            apprehension=Approach(apprehension,expectedFear,1.5f);
            anticipation=Mathf.Lerp(anticipation,expectedTone,dt/2);
            concern=Approach(concern,expectedCare,2);
            reaction=Mathf.Lerp(reaction,toneError,dt);
            float need=1-Mathf.Min(Mathf.Min(p.energy+.5f*p.digesting,p.water),Mathf.Min(p.health,p.rest));
            float immediate=1-p.safety;
            if(immediate>.48f || p.painLevel>.5f && view.seesPredator)
            {
                dangerPlace=p.pos;
                dangerTrace=Mathf.Max(dangerTrace,immediate);
            }
            float near=Mathf.Clamp01(1-Vector2.Distance(p.pos,dangerPlace)/rules.traceRadius);
            dangerTrace=Approach(dangerTrace,0,rules.traceSeconds/(1+5*near*(1-immediate)));
            float threat=Mathf.Max(immediate,Mathf.Max(near*dangerTrace,recall*(memory?.warning ?? 0)));
            // The nearest visible neighbour's outward signal was sampled before the tick.
            bool together=view.friend!=null;
            float distress=together ? Mathf.Clamp01(-view.signal.x+.4f*view.signal.y) : 0;
            if(together && (familiar==0 || view.friend.id==familiar || bond<.01f))
            {
                if(familiar!=view.friend.id) {familiar=view.friend.id; bond=0;}
                absence=0;
                bond=Approach(bond,1,rules.bondSeconds/(.5f+social));
            }
            else
            {
                absence+=dt;
                bond=Approach(bond,0,8*rules.bondSeconds);
                if(bond<.001f) {familiar=0;absence=0;}
            }
            float affinity=together && view.friend.id==familiar ? bond : 0;
            trust=Approach(trust,(affinity+recognition)*(1-p.stress),5);
            alarm=Approach(alarm,threat*(.45f+fear)+.25f*p.painLevel+weight*apprehension,
                threat>alarm ? .45f : rules.calmSeconds);
            anger=Approach(anger,(failed || p.contact ? 1 : 0)*(.25f+need)*(.5f+impulsivity-mood)+recall*(memory?.resistance ?? 0),failed ? .55f : 4);
            care=Approach(care,distress*(affinity+recognition+.45f*social)+weight*concern,2);
            separation=Approach(separation,bond*Mathf.Clamp01(absence/rules.separationSeconds),4);
            calm=Approach(calm,(1-p.stress)*(1-need),6+12*Mathf.Clamp01(p.patience-tolerance));
            relief=Approach(relief,Mathf.Clamp01(calm+trust-alarm)*(.2f+play+trust+safety),4);
            float spare=(1-need)*(1-alarm)*(p.sleeping ? 0 : 1);
            seeking=Approach(seeking,spare*curiosity*(1+p.dopamine+weight*anticipation+safety+mood),3);
            play=Approach(play,together ? spare*social*(1-distress) : 0,3);
            desire=Approach(desire,p.age>=18 ? spare*social*Mathf.Exp(-3*p.stress) : 0,45);
            // Running estimate of net drive reduction, not a trained value function.
            surprise=Mathf.Clamp(gain-expected,-1,1);
            expected=Mathf.Lerp(expected,gain,dt/8);
            p.dopamine=Mathf.Max(.96f*p.dopamine,Mathf.Clamp01(5*surprise+weight*reaction));
            float tone=.55f*calm+.35f*trust+.35f*p.dopamine-need-.6f*alarm-.3f*anger-.55f*separation;
            tone+=weight*(anticipation+reaction)+safety*(1-immediate)*.4f;
            if(rules.longMemory && memory!=null)
            {
                if(rules.adaptiveMood)
                {
                    // Benign fluctuations in reserves weigh less than sustained deprivation.
                    // Relief and play require experienced comfort, not a constant positive offset.
                    float strain=need*Mathf.SmoothStep(0,1,Mathf.InverseLerp(.08f,.65f,need));
                    tone+=need-strain+rules.comfortGain*(relief+play)*(1-immediate)*(1-need);
                }
                // Integrate the affect before adding mood, so a recalled mood cannot reinforce itself directly.
                float target=p.sleeping ? 0 : Mathf.Clamp(tone,-1,1);
                memory.mood=Mathf.Lerp(memory.mood,target,dt*(p.deep ? 2 : 1)/Mathf.Max(1,rules.moodSeconds));
                tone+=mood;
            }
            valence=Mathf.Lerp(valence,Mathf.Clamp(tone,-1,1),dt/2);
            activation=Mathf.Clamp01(.2f*seeking+.35f*play+alarm+.5f*anger+.4f*care+.5f*need);
            hostility=Mathf.Clamp01(anger+.65f*alarm);
            openness=Mathf.Clamp01((social*.5f+trust+care+play)*(1-hostility));
        }
    }
}
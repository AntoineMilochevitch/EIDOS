using UnityEngine;

namespace Eidos
{
    public partial class World
    {
        // A daily heat wave varies in onset. Only the local drying trend is observable.
        public float DryStart => 245+(int)((unchecked((uint)seed*2654435761u+(uint)Day*2246822519u)>>16)%91);
        public float DryLength => rules.dryDuration*(profile.scenario switch {
            Scenario.Eden => .55f, Scenario.Drought => 1.65f, _ => 1 });
        public float Dryness
        {
            get
            {
                float offset=Seconds-DryStart;
                if(DryLength<=0 || offset>=DryLength) return 0;
                return Mathf.Clamp01(1+offset/rules.dryWarning);
            }
        }
        public bool Dry => Dryness>=1;
        public bool WaterAvailable(Vector2 shore) => !Dry ||
            (profile.scenario!=Scenario.Drought && !shallow[(int)shore.x+Size*(int)shore.y]);

        // Charge only the fraction not assimilable, including food still in the stomach.
        void Waste(Person p,float fraction)
        {
            fraction=Mathf.Clamp01(fraction);
            p.wasted+=fraction;
            p.actionCost+=rules.wastePenalty*fraction;
            p.nausea=Mathf.Clamp01(p.nausea+fraction*.65f);
        }
        void Feed(Person p,float portion)
        {
            float accepted=Mathf.Clamp(1-p.energy-p.digesting,0,portion);
            Waste(p,1-accepted/portion);
            p.digesting+=accepted;
            p.meals++;
        }
        void Hydrate(Person p,float portion)
        {
            float accepted=Mathf.Clamp(1-p.water,0,portion);
            Waste(p,1-accepted/portion);
            p.water+=accepted;
            p.drinks++;
        }
        void Sleep(Person p)
        {
            p.sleepTime+=Dt;
            if(p.sleepTime+.0001f<rules.sleepLatency) return;
            if(!p.sleeping) p.sleepBouts++;
            p.sleeping=true;
            p.sleepingTicks++;
            float elapsed=p.sleepTime-rules.sleepLatency;
            p.deep=elapsed+.001f>=rules.lightSeconds;
            if(p.deep) p.deepTicks++;
            if(elapsed+.001f>=rules.qualifyingSleep) p.slept=true;
        }
        void Wake(Person p)
        {
            if(p.sleeping) p.inertia=p.deep ? 1 : .35f;
            p.deep=p.sleeping=false;
            p.sleepTime=0;
        }
        void Recover(Person p,float effort,Camp refuge,bool warm)
        {
            p.nausea=Mathf.Max(0,p.nausea-Dt/rules.nauseaSeconds);
            p.inertia=Mathf.Max(0,p.inertia-Dt/rules.wakeSeconds);
            float absorbed=Mathf.Min(p.digesting,rules.digestionRate*Dt*(1-.5f*p.nausea));
            p.digesting-=absorbed;
            p.energy=Mathf.Min(1,p.energy+absorbed);
            if(p.deep) p.sleepDebt=Mathf.Max(0,p.sleepDebt-Dt/rules.debtRestSeconds);
            else if(!p.sleeping) p.sleepDebt=Mathf.Min(1,p.sleepDebt+Dt/rules.debtSeconds);
            if(p.sleeping)
            {
                float rate=refuge==null ? rules.outdoorRest : rules.indoorRest*(refuge.bed ? 1.25f : 1);
                rate*=p.deep ? 1 : rules.lightRecovery;
                if(refuge==null && weather==Weather.Rain) rate*=.8f;
                p.rest=Mathf.Min(1,p.rest+rate*Dt*p.Fitness*(1-.38f*p.stress)*(warm ? 1.15f : 1));
            }
            else p.rest=Mathf.Max(0,p.rest-Dt*(rules.tiredness+rules.exertion*effort)*(1+.45f*(1-p.water)));
        }
        public bool CanAttempt(Person p,Verb verb,View v)
        {
            if(p.jobTotal>0 || p.Resting)
                return verb==Verb.Cancel || verb==Verb.Run || verb==p.action;
            // Do not leak shore access through Fill or Fish, or appetite through the mask.
            return verb switch {
                Verb.Eat or Verb.Drink or Verb.Sleep => true,
                Verb.Sip or Verb.Fill => p.flask,
                Verb.Fish => p.Inventory<p.Pack(rules),
                Verb.Cancel => false,
                _ => Available(p,verb,v,out _)
            };
        }
    }
}
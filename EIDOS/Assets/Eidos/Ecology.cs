using UnityEngine;

namespace Eidos
{
    public partial class World
    {
        public void Step(Intent[] actions,View[] views)
        {
            if(tick%DayTicks==0) foreach(var p in people) p.slept=false;
            if(tick%10==0) EnvironmentSecond();
            for(int j=0;j<people.Count;j++)
            {
                int i=(tick+j)%people.Count;
                var p=people[i];
                if(!p.alive) continue;
                p.actionCost=0;
                float drive=p.Drive(rules);
                int failures=p.failedAttempts, finished=p.finished;
                float effort=Act(p,actions[i],views[i]);
                Metabolism(p,views[i],effort);
                float gain=drive-p.Drive(rules)-p.actionCost;
                if(affective)
                {
                    bool failed=p.failedAttempts!=failures;
                    var memory=biographical && p.alive ? p.story : null;
                    if(autonomy) memory?.TrackSites(p,views[i],rules,tick,finished!=p.finished);
                    memory?.Advance(p,views[i],rules,tick,failed,actions[i].verb,finished!=p.finished,gain,resilience);
                    p.mood.Advance(p,views[i],rules,gain,failed,memory);
                }
                else p.dopamine=Mathf.Max(p.dopamine*.96f,Mathf.Clamp01(gain*5));
            }
            Hunt();
            tick++;
        }
        void Kill(Person p,Cause cause)
        {
            if(!p.alive) return;
            Interrupt(p); p.health=0; p.alive=false; p.death=cause; p.diedAt=tick+1; living--;
        }
        void Metabolism(Person p,View v,float effort)
        {
            p.age+=1f/DayTicks;
            if(p.age>=p.lifespan) {Kill(p,Cause.Age); return;}
            p.injured=Mathf.Max(0,p.injured-Dt);
            p.painLevel=Mathf.Max(0,p.painLevel-Dt*(p.sleeping ? .012f : .002f));
            var terrain=Region(p.pos);
            bool sick=p.illness>0;
            float cold=(1-Light)*(terrain==Biome.Highlands ? .45f : .1f);
            float hazard=v.seesPredator ? 1-v.danger.magnitude/v.range : v.sound!=default ? .42f : 0;
            p.safety=1-hazard;
            float social=affective ? rules.emotionalGain*(p.mood.alarm+.6f*p.mood.separation-.35f*p.mood.trust) : 0;
            p.stress=Mathf.Lerp(p.stress,Mathf.Clamp01(social+hazard*(biographical ? Mathf.Clamp01(p.fear+p.story.vigilance) : p.fear)+p.painLevel*p.pain+.25f*p.nausea+.2f*p.sleepDebt+
                .5f*(1-Mathf.Min(p.water,p.energy))),.08f);
            p.energy=Mathf.Clamp01(p.energy-Dt*p.metabolism*(rules.calorie*(1+cold+(sick ? .32f : 0))+rules.effortEnergy*effort));
            p.water=Mathf.Clamp01(p.water-Dt*(rules.hydration+rules.sweat*effort)*profile.thirst*
                Mathf.Max(weather==Weather.Heat ? 1.32f : 1,Mathf.Lerp(1,rules.dryThirst,Dryness))*(sick ? 1.15f : 1));
            Camp refuge=p.sleeping ? Nearby(p) : null;
            bool warm=refuge!=null && refuge.fire>0;
            Recover(p,effort,refuge,warm);
            float regen=rules.recovery*(1-.5f*p.sleepDebt)*(.2f+.8f*p.energy*p.water*p.rest);
            p.stamina=Mathf.Clamp01(p.stamina+Dt*(p.action==Verb.Run ? -rules.sprintCost :
                effort>1.5f ? -.013f : regen));
            float risk=.3f*p.sleepDebt+.2f*p.nausea+(1-p.rest)*(1-p.stamina)+.12f*(1-p.water)+p.painLevel*.6f+(terrain==Biome.Marsh ? .45f : 0);
            if(!sick && Random01()<Dt*risk*rules.infectionRisk) p.illness=rules.sicknessSeconds;
            p.illness=Mathf.Max(0,p.illness-Dt*(p.deep ? (warm ? 3 : 2) : 1));
            p.recovery=p.deep && p.energy>.25f && p.water>.25f ? rules.healing*p.Fitness*(warm ? 1.3f : 1) : 0;
            float loss=(p.water<=0 ? rules.dehydrationDamage : 0)+(p.energy<=0 ? rules.hungerDamage : 0)
                +(sick ? rules.sicknessDamage : 0);
            p.health=Mathf.Clamp01(p.health+Dt*(p.recovery-loss));
            if(p.health<=0) Kill(p,p.water<=0 ? Cause.Thirst : p.energy<=0 ? Cause.Hunger : Cause.Disease);
            if(p.water<.15f || p.energy<.15f || p.health<.25f || p.rest<.1f) p.criticalTicks++;
            if(v.seesWater) p.waterSightings++;
            if(p.Inventory==0) p.spoilage=0;
            else if((p.spoilage+=Dt*(weather==Weather.Heat ? 1.6f : 1))>=rules.spoilSeconds)
            { if(p.fish>0) p.fish--; else p.food--; p.spoilage=0; spoiled++; p.actionCost+=rules.wastePenalty; p.wasted++; }
        }
        void EnvironmentSecond()
        {
            if(tick%Mathf.Max(10,Mathf.RoundToInt(rules.weatherSeconds)*10)==0)
            {
                float roll=Random01();
                weather=roll<profile.rain ? Weather.Rain : roll<profile.rain+profile.heat ? Weather.Heat : Weather.Clear;
            }
            float growth=profile.growth*(1-.95f*Dryness)*(weather==Weather.Heat ? .48f : weather==Weather.Rain ? 1.65f : 1);
            fishStock=Mathf.Min(profile.fishCapacity,fishStock+profile.fishPerSecond*growth);
            foreach(var bush in berries)
            {
                if(bush.fruit>=rules.fruitLimit) continue;
                bush.refill+=growth*(Region(bush.pos)==Biome.Woodland ? 1.3f : 1);
                if(bush.refill>=rules.fruitSeconds) {bush.fruit++; bush.refill=0;}
            }
            foreach(var c in camps)
            {
                c.fire=Mathf.Max(0,c.fire-1);
                if(c.stock==0) c.decay=0;
                else if(++c.decay>=rules.spoilSeconds*(c.chest ? 4 : 1)) {c.stock--;c.decay=0;spoiled++;}
            }
            for(int i=stumps.Count-1;i>=0;i--)
            {
                var s=stumps[i]; s.remaining-=growth;
                if(s.remaining>0) continue;
                if(cells[s.cell]!=Land.Grass) {stumps.RemoveAt(i);continue;}
                bool occupied=false;
                foreach(var p in people) if(p.alive && (int)p.pos.x+Size*(int)p.pos.y==s.cell) occupied=true;
                foreach(var b in beasts) if((int)b.pos.x+Size*(int)b.pos.y==s.cell) occupied=true;
                foreach(var g in grazers) if((int)g.pos.x+Size*(int)g.pos.y==s.cell) occupied=true;
                if(!occupied) {cells[s.cell]=Land.Forest;stumps.RemoveAt(i);}
            }
            foreach(var g in grazers)
            {
                if(g.respawn>0) { if(--g.respawn<=0) g.pos=Free(); continue; }
                g.fed--;
                if(Random01()<.18f || Solid(At(g.pos+g.heading))) g.heading=Direction();
                if(g.fed<=0)
                {
                    Patch target=null; float dist=36;
                    foreach(var q in berries)
                    {
                        float sq=(q.pos-g.pos).sqrMagnitude;
                        if(q.fruit>0 && sq<dist) {target=q;dist=sq;}
                    }
                    if(target!=null)
                    {
                        if(dist<1.6f && Clear(g.pos,target.pos)) {target.fruit--;g.fed=rules.grazingInterval;grazed++;}
                        else if(Clear(g.pos,target.pos)) g.heading=(target.pos-g.pos).normalized;
                    }
                }
                foreach(var b in beasts) if((b.pos-g.pos).sqrMagnitude<16) g.heading=(g.pos-b.pos).normalized;
            }
        }
        void Hunt()
        {
            foreach(var g in grazers) if(g.respawn<=0) g.pos=Move(g.pos,g.heading*(Dt*1.35f));
            foreach(var b in beasts)
            {
                b.cooldown-=Dt;
                if(b.rest>0) {b.rest-=Dt; continue;}
                b.hunger=Mathf.Min(1,b.hunger+Dt*.007f);
                float best=Light<.4f ? rules.nightHuntRange : rules.dayHuntRange;
                best*=best;
                Person prey=null; Grazer animal=null;
                float zone=rules.territory*rules.territory;
                if(b.hunger>.38f)
                {
                    foreach(var g in grazers)
                    {
                        float d=(g.pos-b.pos).sqrMagnitude;
                        if(g.respawn<=0 && d<best && (g.pos-b.home).sqrMagnitude<zone && Clear(b.pos,g.pos))
                        {best=d;animal=g;}
                    }
                    foreach(var p in people)
                    {
                        if(!p.alive || (p.pos-b.home).sqrMagnitude>zone) continue;
                        float d=(p.pos-b.pos).sqrMagnitude;
                        if(d<best && Clear(b.pos,p.pos))
                        {
                            var camp=Nearby(p);
                            if(camp!=null && (camp.fire>0 || camp.cave)) continue;
                            best=d; prey=p; animal=null;
                        }
                    }
                }
                float a=tick*.018f+b.home.x;
                Vector2 target=prey!=null ? prey.pos : animal!=null ? animal.pos : b.home+new Vector2(Mathf.Sin(a),Mathf.Cos(a))*4;
                b.pos=Move(b.pos,Vector2.ClampMagnitude(target-b.pos,1)*Dt*(prey==null && animal==null ? 1 : rules.huntSpeed));
                if(best>1.5f || b.cooldown>0) continue;
                if(animal!=null) { animal.respawn=rules.animalRespawn;kills++; b.hunger=0;b.rest=rules.predatorRest; }
                if(prey==null) continue;
                prey.bites++;
                if(prey.sleeping) prey.bitesAsleep++;
                Interrupt(prey); prey.health-=rules.bite; prey.injured=5;
                prey.painLevel=Mathf.Min(1,prey.painLevel+.32f); b.cooldown=rules.attackDelay;
                if(biographical && prey.health>0) prey.story.Remember(prey,Experience.Threat,1,tick);
                if(prey.health<=0) {Kill(prey,Cause.Attack); b.hunger=0; b.rest=rules.predatorRest;}
            }
        }
    }
}
using UnityEngine;

namespace Eidos
{
    public partial class World
    {
        public Camp Nearby(Person p)
        {
            foreach(var c in camps)
                if((c.pos-p.pos).sqrMagnitude<rules.reach*rules.reach && Clear(p.pos,c.pos)) return c;
            return null;
        }
        public void Interrupt(Person p)
        {
            if(p.jobTotal>0) p.interrupted++;
            p.jobTicks=p.jobTotal=0; p.jobTarget=-1;
            Wake(p); p.action=Verb.Walk;
        }
        public bool Available(Person p,Verb a,View v,out int target)
        {
            target=-1;
            float limit=rules.reach*rules.reach;
            bool shore=v.seesWater && v.water.sqrMagnitude<=limit;
            bool home=v.camp!=null && v.shelter.sqrMagnitude<=limit;
            switch(a)
            {
                case Verb.Eat: return p.Inventory>0;
                case Verb.Drink: return shore;
                case Verb.Sleep: return p.injured<=0 &&
                    (p.sleepDebt>rules.lowDebt || p.rest<(p.Resting ? rules.wakeRest : rules.sleepCeiling));
                case Verb.Gather:
                    target=v.bushId;
                    return v.bush!=null && v.bush.fruit>0 && v.fruit.sqrMagnitude<=limit && p.Inventory<p.Pack(rules);
                case Verb.Share:
                    target=v.friend?.id ?? -1;
                    return p.food>0 && v.friend!=null && v.friend.alive && (v.friend.pos-p.pos).sqrMagnitude<=limit
                        && Clear(p.pos,v.friend.pos) && v.friend.Inventory<v.friend.Pack(rules);
                case Verb.Store: target=v.campId; return home && p.food>0 && v.camp.stock<(v.camp.chest ? rules.chestLimit : rules.stockLimit);
                case Verb.Take: target=v.campId; return home && v.camp.stock>0 && p.Inventory<p.Pack(rules);
                case Verb.Cut:
                case Verb.Mine:
                    bool cut=a==Verb.Cut;
                    var t=p.pos+(cut ? v.tree : v.rock);
                    target=(int)t.x+Size*(int)t.y;
                    return p.stamina>.08f && (cut ? v.hasTree && p.wood<6 && cells[target]==Land.Forest :
                        v.hasRock && p.stone<5 && cells[target]==Land.Rock);
                case Verb.Build: return p.wood>=rules.shelterWood && Nearby(p)==null && At(p.pos)==Land.Grass;
                case Verb.Forage: return (v.hasTree || (v.bush!=null && v.fruit.sqrMagnitude<=limit)) && (p.herbs<3 || p.fibre<5);
                case Verb.Flask: return !p.flask && p.fibre>=2;
                case Verb.Fill: return p.flask && shore && p.doses<rules.flaskDoses;
                case Verb.Sip: return p.doses>0;
                case Verb.Axe: return !p.axe && p.wood>0 && p.stone>0;
                case Verb.Basket: return !p.basket && p.fibre>=3;
                case Verb.Fish: return shore && p.Inventory<p.Pack(rules) && fishStock>=1;
                case Verb.Treat: return p.herbs>0 && (p.health<.95f || p.illness>0 || p.painLevel>.1f);
                case Verb.Fire: target=v.campId; return home && p.wood>0 && v.camp.fire<=0;
                case Verb.Bed: target=v.campId; return home && p.fibre>=3 && !v.camp.bed;
                case Verb.Chest: target=v.campId; return home && p.wood>=2 && !v.camp.chest;
                default: return true;
            }
        }
        float Duration(Person p,Verb a) => a switch
        {
            Verb.Gather => rules.gather, Verb.Drink or Verb.Fill or Verb.Sip => rules.drink,
            Verb.Eat => rules.eat, Verb.Cut => rules.cut*(p.axe ? .46f : 1)/(.75f+p.strength*.5f)/p.Fitness,
            Verb.Mine => rules.mine/(.75f+p.strength*.5f)/p.Fitness, Verb.Build => rules.build,
            Verb.Forage => rules.forage, Verb.Fish => rules.fish, Verb.Treat => rules.tend,
            Verb.Share or Verb.Store or Verb.Take => rules.transfer, _ => rules.craft
        };
        void Complete(Person p,View v)
        {
            switch(p.action)
            {
                case Verb.Gather: v.bush.fruit--; p.food++; harvests++; break;
                case Verb.Drink: Hydrate(p,rules.drinkPortion); break;
                case Verb.Eat:
                    bool protein=p.fish>0;
                    if(protein) p.fish--; else p.food--;
                    Feed(p,rules.nutrition*(protein ? 1.4f : 1));
                    break;
                case Verb.Store: v.camp.stock++; p.food--; break;
                case Verb.Take: v.camp.stock--; p.food++; break;
                case Verb.Share:
                    v.friend.food++; p.food--;
                    if(affective)
                    {
                        if(biographical) v.friend.story.Remember(v.friend,Experience.Help,.85f,tick,p.id,Verb.Share);
                        v.friend.mood.Connect(p.id,.25f);
                        p.mood.Connect(v.friend.id,.15f);
                    }
                    break;
                case Verb.Cut:
                    cells[p.jobTarget]=Land.Grass; treesCut++; p.wood++;
                    stumps.Add(new Stump{cell=p.jobTarget,remaining=rules.treeSeconds}); break;
                case Verb.Mine: cells[p.jobTarget]=Land.Grass; p.stone++; break;
                case Verb.Build: p.wood-=rules.shelterWood; AddCamp(p.pos); built++; break;
                case Verb.Forage:
                    p.fibre=Mathf.Min(p.fibre+1,5);
                    float roll=Random01();
                    if(roll<rules.herbChance) p.herbs=Mathf.Min(p.herbs+1,3);
                    else if(roll<rules.herbChance+rules.toxicChance) p.illness=rules.sicknessSeconds;
                    break;
                case Verb.Flask: p.fibre-=2; p.flask=true; break;
                case Verb.Fill: p.doses=rules.flaskDoses; break;
                case Verb.Sip: p.doses--; Hydrate(p,rules.sip); break;
                case Verb.Axe: p.wood--; p.stone--; p.axe=true; break;
                case Verb.Basket: p.fibre-=3; p.basket=true; break;
                case Verb.Fish: fishStock--; p.fish++; catches++; break;
                case Verb.Treat:
                    p.herbs--; p.illness=0; p.health=Mathf.Min(1,p.health+.18f); p.painLevel*=.25f; break;
                case Verb.Fire: p.wood--; v.camp.fire=rules.fireSeconds; break;
                case Verb.Bed: p.fibre-=3; v.camp.bed=true; break;
                case Verb.Chest: p.wood-=2; v.camp.chest=true; break;
            }
            p.finished++; p.jobTicks=p.jobTotal=0; p.jobTarget=-1;
        }
        // A job is latched. Running or explicit cancellation aborts without granting its output.
        float Act(Person p,Intent a,View v)
        {
            p.velocity=default; p.contact=false; p.noise=0;
            if(a.verb==Verb.Cancel || a.verb==Verb.Run) Interrupt(p);
            if(a.verb==Verb.Cancel) return 0;
            if(p.jobTotal==0) p.action=a.verb;
            if(p.Resting && p.action!=Verb.Sleep) Wake(p);
            if(p.action==Verb.Walk || p.action==Verb.Run)
            {
                bool sprint=p.action==Verb.Run && p.stamina>.05f;
                if(!sprint) p.action=Verb.Walk;
                float terrain=Region(p.pos) switch { Biome.Marsh=>.68f, Biome.Highlands=>.82f, _=>1 };
                float speed=(sprint ? rules.runSpeed : rules.walkSpeed)*p.speed*p.Fitness*terrain*
                    (.65f+.35f*p.rest)*(1-.35f*p.inertia)*(1-.25f*p.nausea)*(1-.2f*p.sleepDebt)*(1-.32f*p.painLevel*(affective ? 1-rules.emotionalGain*p.mood.relief : 1))*(.8f+.2f*Mathf.Min(1,p.water*4));
                if(a.move.sqrMagnitude>.001f) p.heading=a.move.normalized;
                Vector2 next=Move(p.pos,a.move*(Dt*speed));
                p.velocity=(next-p.pos)/Dt;
                p.contact=(p.velocity-a.move*speed).sqrMagnitude>.01f;
                p.distance+=p.velocity.magnitude*Dt; p.pos=next;
                p.noise=p.velocity.magnitude*(sprint ? 2 : 1.3f);
                return a.move.magnitude*(sprint ? 2.5f : 1)/terrain;
            }
            if(!Available(p,p.action,v,out int id) || (p.jobTotal>0 && p.jobTarget!=id))
            {
                if(p.jobTotal==0)
                {
                    p.failedAttempts++;
                    p.actionCost+=rules.failedAttemptCost;
                }
                Interrupt(p);
                return 0;
            }
            if(p.action==Verb.Sleep) { Sleep(p); return 0; }
            if(p.jobTotal==0)
            {
                p.jobTotal=Mathf.Max(1,Mathf.CeilToInt(Duration(p,p.action)/Dt));
                p.jobTarget=id;
            }
            bool heavy=p.action==Verb.Cut || p.action==Verb.Mine || p.action==Verb.Build;
            if(heavy) p.noise=rules.hearing;
            if(++p.jobTicks>=p.jobTotal) Complete(p,v);
            return heavy ? 1.65f : .18f;
        }
    }
}
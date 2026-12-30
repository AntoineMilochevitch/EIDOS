using UnityEngine;

namespace Eidos
{
    public partial class World
    {
        // This baseline remembers a visited bank, but never receives a global route or map.
        public Intent Demo(Person p,View v)
        {
            if(v.seesWater)
            {
                p.knowsWater=true;
                p.lastWater=p.pos+v.water;
            }
            if(v.seesPredator && v.danger.magnitude<4+4*p.fear+(affective ? 3*p.mood.alarm : 0) || v.sound!=default && !v.seesPredator)
                return Navigate(p,v.seesPredator ? -v.danger : -v.sound,true);
            if(p.jobTotal>0) return new Intent(default,p.action);
            if(p.Resting)
                return new Intent(default,(p.rest<rules.wakeRest || p.sleepDebt>rules.lowDebt) && p.water>.22f && p.energy>.2f ? Verb.Sleep : Verb.Cancel);
            if(p.illness>0 && p.herbs>0) return new Intent(default,Verb.Treat);
            float reserve=p.energy+p.digesting;
            bool warning=Dryness>0 && !Dry;
            if(reserve<(p.fish>0 ? Mathf.Min(.52f,rules.eatBelow) : rules.eatBelow) && p.Inventory>0) return new Intent(default,Verb.Eat);
            if(v.seesWater && v.water.magnitude<=rules.reach)
            {
                if(p.water<rules.drinkBelow) return new Intent(default,Verb.Drink);
                if(p.flask && p.doses<rules.flaskDoses) return new Intent(default,Verb.Fill);
                if((reserve<.5f || warning) && p.Inventory==0 && fishStock>=1) return new Intent(default,Verb.Fish);
            }
            if(p.water<.43f && p.doses>0) return new Intent(default,Verb.Sip);
            bool thirsty=(p.water<rules.drinkBelow || warning && p.flask && p.doses<rules.flaskDoses)
                && !(Dry && profile.scenario==Scenario.Drought);
            if(Dry && !v.seesWater && v.stream==default) p.knowsWater=false;
            if(thirsty && (v.seesWater || v.stream!=default || p.knowsWater))
                return Navigate(p,v.seesWater ? v.water : v.stream!=default ? v.stream : p.lastWater-p.pos);
            if(Available(p,Verb.Sleep,v,out _) && p.water>.34f && reserve>.25f && (p.rest<rules.sleepBelow || p.sleepDebt>.68f || (Light<.4f && p.rest<.73f)))
            {
                if(v.camp!=null && v.shelter.magnitude>rules.reach && p.rest>.12f) return Navigate(p,v.shelter);
                return new Intent(default,Verb.Sleep);
            }
            if(p.fibre>=2 && !p.flask) return new Intent(default,Verb.Flask);
            if(!p.flask && p.water>.52f && (v.hasTree || (v.bush!=null && v.fruit.magnitude<=rules.reach)))
                return new Intent(default,Verb.Forage);
            if(p.Inventory<Mathf.Min(2,p.Pack(rules)) && p.water>.25f)
            {
                if(v.bush!=null)
                    return v.fruit.magnitude<=rules.reach ? new Intent(default,Verb.Gather) : Navigate(p,v.fruit);
                if(v.scent!=default && p.Inventory==0) return Navigate(p,v.scent);
            }
            if(p.Inventory>1 && v.friend!=null && v.other.magnitude<rules.reach && v.friend.Inventory==0 && p.sociability+(affective ? p.mood.care : 0)>.55f)
                return new Intent(default,Verb.Share);
            if(tick>=p.nextTurn) {p.nextTurn=tick+80+(int)(Random01()*100);p.explore=Direction();}
            return Navigate(p,p.explore);
        }
        Intent Navigate(Person p,Vector2 d,bool run=false)
        {
            if(p.contact && p.detour<=0)
            {
                p.detour=6+(int)(Random01()*12);
                p.explore=Direction();
            }
            if(p.detour>0)
            {
                p.detour--;
                if(p.contact) p.explore=Direction();
                d=p.explore;
            }
            return new Intent(d.normalized,run && p.stamina>.1f ? Verb.Run : Verb.Walk);
        }
    }
}
using UnityEngine;

namespace Eidos
{
    public partial class World
    {
        public struct View
        {
            public Vector2 water, fruit, shelter, danger, other;
            public Patch bush;
            public Camp camp;
            public Person friend;
            public float range;
        }
        public View Observe(Person p)
        {
            int radius=Mathf.RoundToInt((6+8*Light)*(.7f+.3f*p.rest));
            View v=new() { range=radius, water=NearestLand(p.pos,Land.Water,radius) };
            float f=radius*radius,c=f,b=f,n=f;
            foreach(var q in berries)
            {
                if(q.fruit==0) continue;
                var d=q.pos-p.pos;
                if(d.sqrMagnitude<f) { f=d.sqrMagnitude; v.fruit=d; v.bush=q; }
            }
            foreach(var q in camps)
            {
                var d=q.pos-p.pos;
                if(d.sqrMagnitude<c) { c=d.sqrMagnitude; v.shelter=d; v.camp=q; }
            }
            foreach(var q in beasts)
            {
                var d=q.pos-p.pos;
                if(d.sqrMagnitude<b) { b=d.sqrMagnitude; v.danger=d; }
            }
            foreach(var q in people)
            {
                if(q==p || !q.alive) continue;
                var d=q.pos-p.pos;
                if(d.sqrMagnitude<n) { n=d.sqrMagnitude; v.other=d; v.friend=q; }
            }
            return v;
        }
        // Demonstration only. The Python connection bypasses this controller.
        public Intent Demo(Person p,View v)
        {
            if(v.danger!=Vector2.zero && v.danger.magnitude<4+4*p.fear)
                return new Intent(-v.danger.normalized,Verb.Run);
            if(p.sleeping && p.rest<.98f && p.water>.15f && p.energy>.15f) return new Intent(default,Verb.Sleep);
            if(p.water<.77f && v.water!=Vector2.zero)
                return v.water.magnitude<1.6f ? new Intent(default,Verb.Drink) : new Intent(v.water);
            if(p.food>0 && p.energy<.7f) return new Intent(default,Verb.Eat);
            if(p.rest<.18f || (Light<.4f && p.rest<.72f))
                return v.camp!=null && v.shelter.magnitude>1.5f ? new Intent(v.shelter) : new Intent(default,Verb.Sleep);
            if(p.food<2 && v.bush!=null && p.water>.2f)
                return v.fruit.magnitude<1.5f ? new Intent(default,Verb.Gather) : new Intent(v.fruit);
            if(Random01()<.015f || Solid(At(p.pos+p.heading*.5f)))
            {
                float a=Random01()*Mathf.PI*2;
                p.heading=new(Mathf.Cos(a),Mathf.Sin(a));
            }
            return new Intent(p.heading);
        }
        void Hunt()
        {
            foreach(var b in beasts)
            {
                b.cooldown-=Dt;
                float best=Light<.4f ? 100 : 49;
                Person prey=null;
                foreach(var p in people)
                {
                    if(!p.alive || (p.pos-b.home).sqrMagnitude>225) continue;
                    float dist=(p.pos-b.pos).sqrMagnitude;
                    if(dist<best) { best=dist; prey=p; }
                }
                float a=tick*.018f+b.home.x;
                Vector2 target=prey!=null ? prey.pos : b.home+new Vector2(Mathf.Sin(a),Mathf.Cos(a))*4;
                b.pos=Move(b.pos,Vector2.ClampMagnitude(target-b.pos,1)*Dt*(prey==null ? 1 : 2.45f));
                if(prey==null || best>1.5f || b.cooldown>0) continue;
                prey.health-=.14f; prey.injured=5; prey.sleeping=false; b.cooldown=2;
            }
        }
        public void Step(Intent[] actions,View[] views)
        {
            foreach(var bush in berries)
                if(bush.fruit<4 && (bush.refill+=Dt)>=90) { bush.fruit++; bush.refill=0; }
            // Rotate priority when several agents contend for one item.
            for(int j=0;j<people.Count;j++)
            {
                int i=(tick+j)%people.Count;
                Person p=people[i];
                if(!p.alive) continue;
                UpdateBody(p,actions[i],views[i]);
            }
            Hunt();
            foreach(var p in people)
            {
                if(!p.alive || (p.health>0 && p.age<p.lifespan)) continue;
                p.health=0; p.alive=false; p.sleeping=false; living--;
            }
            tick++;
        }
        void UpdateBody(Person p,Intent a,View v)
        {
            float before=p.Drive;
            p.age+=1f/DayTicks;
            p.injured=Mathf.Max(0,p.injured-Dt);
            p.action=a.verb;
            bool safe=v.camp!=null && v.shelter.magnitude<2;
            p.sleeping=a.verb==Verb.Sleep && p.injured<=0;
            bool run=a.verb==Verb.Run && p.stamina>.05f;
            float effort=a.move.magnitude*(run ? 2.6f : 1);
            if(p.sleeping) effort=0;
            else p.pos=Move(p.pos,a.move*(Dt*(run ? 4.6f : 2.1f)*p.speed*p.Fitness*(.55f+.45f*p.rest)));
            switch(a.verb)
            {
                case Verb.Drink:
                    if(v.water!=Vector2.zero && v.water.magnitude<=1.65f) p.water=1;
                    break;
                case Verb.Gather:
                    if(v.bush!=null && v.fruit.magnitude<=1.5f && v.bush.fruit>0 && p.food<4)
                    { p.food++; v.bush.fruit--; }
                    break;
                case Verb.Eat:
                    if(p.food>0 && p.energy<.99f) { p.food--; p.energy=Mathf.Min(1,p.energy+.35f); }
                    break;
                case Verb.Store:
                    if(safe && p.food>0) { v.camp.stock++; p.food--; }
                    break;
                case Verb.Take:
                    if(safe && v.camp.stock>0 && p.food<4) { v.camp.stock--; p.food++; }
                    break;
                case Verb.Share:
                    if(v.friend!=null && v.other.magnitude<2 && p.food>0 && v.friend.food<4)
                    { p.food--; v.friend.food++; }
                    break;
                case Verb.Cut:
                    Vector2 tree=NearestLand(p.pos,Land.Forest,2);
                    if(tree!=Vector2.zero && p.stamina>.25f && p.wood<5)
                    {
                        Vector2 t=p.pos+tree;
                        cells[(int)t.x+Size*(int)t.y]=Land.Grass;
                        p.wood++; p.stamina-=.2f/(.85f+p.strength*.3f); revision++;
                    }
                    break;
                case Verb.Build:
                    if(p.wood>=3 && !safe && At(p.pos)==Land.Grass) { p.wood-=3; AddCamp(p.pos); }
                    break;
            }
            p.sleepTime=p.sleeping ? p.sleepTime+Dt : 0;
            if(p.sleepTime>=10) p.slept=true;
            p.energy=Mathf.Clamp01(p.energy-Dt*p.metabolism*(.0011f+.0008f*effort));
            p.water=Mathf.Clamp01(p.water-Dt*(.0015f+.0009f*effort));
            p.rest=Mathf.Clamp01(p.rest+Dt*(p.sleeping ? (safe ? .008f : .005f)*p.Fitness : -.00145f-.0003f*effort));
            p.stamina=Mathf.Clamp01(p.stamina+Dt*(run ? -.125f : .07f*p.energy*p.water*p.rest));
            float danger=v.danger==Vector2.zero ? 0 : Mathf.Clamp01(1-v.danger.magnitude/v.range);
            p.safety=1-danger;
            p.stress=Mathf.Lerp(p.stress,Mathf.Clamp01(danger*p.fear+p.injured*.15f*p.pain+
                .5f*(1-Mathf.Min(p.water,p.energy))),.08f);
            float risk=(1-p.rest)*(1-p.stamina)+(1-p.water)*.15f;
            if(p.illness<=0 && Random01()<Dt*risk*.0015f) p.illness=100;
            p.illness=Mathf.Max(0,p.illness-Dt*(p.sleeping ? 2 : 1));
            p.recovery=p.sleeping && p.energy>.25f && p.water>.25f ? .002f*p.Fitness : 0;
            p.health=Mathf.Clamp01(p.health+Dt*(p.recovery-(p.water<=0 ? .022f : 0)
                -(p.energy<=0 ? .012f : 0)-(p.illness>0 ? .001f : 0)));
            // Positive relief proxy until a learned value estimate is available.
            p.dopamine=Mathf.Max(p.dopamine*.96f,Mathf.Clamp01((before-p.Drive)*5));
        }
    }
}
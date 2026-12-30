using System;
using System.Collections.Generic;
using UnityEngine;

namespace Eidos
{
    public partial class World
    {
        public struct View
        {
            public Vector2 water, fruit, shelter, danger, other, sound, scent, stream, footsteps, prey, tree, rock;
            public Patch bush;
            public Camp camp;
            public Person friend;
            public Vector4 signal;
            public bool seesWater, seesPredator, seesPrey, hasTree, hasRock;
            public float range;
            public int bushId, campId;
        }
        // Static water and food positions, rebuilt lazily on restore or intervention.
        const int Bucket=8, Across=Size/Bucket;
        [NonSerialized] List<int>[] foodGrid, waterGrid;
        [NonSerialized] int indexedFood;
        [NonSerialized] List<Person>[] neighbours;
        [NonSerialized] int positionTick;
        public void InvalidatePositions() => positionTick=-1;
        void IndexPeople()
        {
            if(neighbours!=null && positionTick==tick) return;
            neighbours??=new List<Person>[Across*Across];
            foreach(var list in neighbours) list?.Clear();
            foreach(var q in people)
                if(q.alive) (neighbours[Bin(q.pos)]??=new List<Person>()).Add(q);
            positionTick=tick;
        }
        static int Bin(Vector2 p) => (int)p.x/Bucket+Across*((int)p.y/Bucket);
        void Index()
        {
            if(foodGrid!=null && indexedFood==berries.Count) return;
            foodGrid=new List<int>[Across*Across];
            waterGrid=new List<int>[Across*Across];
            for(int i=0;i<berries.Count;i++) (foodGrid[Bin(berries[i].pos)]??=new List<int>()).Add(i);
            for(int i=0;i<shores.Count;i++) (waterGrid[Bin(shores[i])]??=new List<int>()).Add(i);
            indexedFood=berries.Count;
        }
        // Traverse every crossed cell. The target cell itself may be a tree or a rock.
        public bool Clear(Vector2 a,Vector2 b)
        {
            int x=(int)a.x,y=(int)a.y, tx=(int)b.x,ty=(int)b.y;
            float dx=b.x-a.x,dy=b.y-a.y;
            int sx=dx<0 ? -1 : 1,sy=dy<0 ? -1 : 1;
            float ix=dx==0 ? float.PositiveInfinity : 1/Mathf.Abs(dx);
            float iy=dy==0 ? float.PositiveInfinity : 1/Mathf.Abs(dy);
            float nx=dx==0 ? ix : (sx>0 ? x+1-a.x : a.x-x)*ix;
            float ny=dy==0 ? iy : (sy>0 ? y+1-a.y : a.y-y)*iy;
            while(x!=tx || y!=ty)
            {
                if(x!=tx && (nx<ny || y==ty)) { x+=sx; nx+=ix; }
                else { y+=sy; ny+=iy; }
                if(x==tx && y==ty) return true;
                var tile=At(x,y);
                if(tile==Land.Forest || tile==Land.Rock) return false;
            }
            return true;
        }
        public bool Visible(Person p,Vector2 d,float range)
        {
            float sq=d.sqrMagnitude;
            if(sq>range*range || p.sleeping) return false;
            if(sq>rules.reach*rules.reach && Vector2.Dot(p.heading,d)<Mathf.Cos(rules.fieldOfView*Mathf.Deg2Rad*.5f)*Mathf.Sqrt(sq)) return false;
            return Clear(p.pos,p.pos+d);
        }
        // Quantised directions convey a bearing, never the source coordinates.
        static Vector2 Bearing(Vector2 d)
        {
            if(d.sqrMagnitude<.00001f) return Vector2.zero;
            float x=Mathf.Abs(d.x),y=Mathf.Abs(d.y);
            return new Vector2(x<.4142f*y ? 0 : Mathf.Sign(d.x),y<.4142f*x ? 0 : Mathf.Sign(d.y)).normalized;
        }
        public float Ray(Person p,View v,int index)
        {
            if(p.sleeping) return 0;
            float angle=(index/7f-.5f)*rules.fieldOfView*Mathf.Deg2Rad;
            Vector2 dir=p.heading*Mathf.Cos(angle)+new Vector2(-p.heading.y,p.heading.x)*Mathf.Sin(angle);
            for(float d=.25f;d<v.range;d+=.25f)
                if(Solid(At(p.pos+dir*d))) return d/v.range;
            return 1;
        }
        public View Observe(Person p)
        {
            Index();
            float radius=Mathf.Lerp(rules.nightSight,rules.daySight,Light)*(.63f+.37f*p.rest)*
                (weather==Weather.Rain ? .8f : 1)*(1-.18f*p.painLevel)*(1-.3f*p.inertia)*(Region(p.pos)==Biome.Woodland ? .83f : 1);
            View v=new(){range=radius,bushId=-1,campId=-1};
            float hear=rules.hearing*(weather==Weather.Rain ? .75f : 1);
            float noise=hear*hear,near=radius*radius;
            foreach(var q in beasts)
            {
                var d=q.pos-p.pos; float s=d.sqrMagnitude;
                if(s<noise && q.rest<=0) {noise=s; v.sound=Bearing(d);}
                if(s<near && Visible(p,d,radius)) {near=s;v.danger=d;v.seesPredator=true;}
            }
            if(p.sleeping) return v;
            float waterBest=radius*radius,foodBest=waterBest,moist=rules.waterCue*rules.waterCue,smell=rules.foodScent*rules.foodScent;
            float scan=Mathf.Max(radius,Mathf.Max(rules.waterCue,rules.foodScent));
            int x0=Mathf.Max(0,(int)(p.pos.x-scan)/Bucket),x1=Mathf.Min(Across-1,(int)(p.pos.x+scan)/Bucket);
            int y0=Mathf.Max(0,(int)(p.pos.y-scan)/Bucket),y1=Mathf.Min(Across-1,(int)(p.pos.y+scan)/Bucket);
            Vector2 waterHint=default,foodHint=default;
            for(int y=y0;y<=y1;y++)
            for(int x=x0;x<=x1;x++)
            {
                var water=waterGrid[x+Across*y];
                if(water!=null) foreach(int i in water)
                {
                    if(!WaterAvailable(shores[i])) continue;
                    Vector2 d=shores[i]-p.pos; float s=d.sqrMagnitude;
                    if(s<moist) { moist=s; waterHint=d; }
                    if(s<waterBest && Visible(p,d,radius)) { waterBest=s; v.water=d; v.seesWater=true; }
                }
                var food=foodGrid[x+Across*y];
                if(food==null) continue;
                foreach(int i in food)
                {
                    Patch q=berries[i]; if(q.fruit==0) continue;
                    Vector2 d=q.pos-p.pos; float s=d.sqrMagnitude;
                    if(s<smell) {smell=s; foodHint=d;}
                    if(s<foodBest && Visible(p,d,radius)) {foodBest=s;v.fruit=d;v.bush=q;v.bushId=i;}
                }
            }
            v.stream=Bearing(waterHint); v.scent=Bearing(foodHint);
            float campBest=radius*radius,otherBest=campBest,preyBest=campBest,loud=hear*hear;
            for(int i=0;i<camps.Count;i++)
            {
                Camp q=camps[i]; Vector2 d=q.pos-p.pos;
                if(d.sqrMagnitude<campBest && Visible(p,d,radius))
                { campBest=d.sqrMagnitude;v.shelter=d;v.camp=q;v.campId=i; }
            }
            void ScanPeople(List<Person> group)
            {
                if(group==null) return;
                foreach(var q in group)
                {
                    if(q==p || !q.alive) continue;
                    var d=q.pos-p.pos; float s=d.sqrMagnitude;
                    if(s<loud && s<q.noise*q.noise) { loud=s; v.footsteps=Bearing(d); }
                    if(s<otherBest && Visible(p,d,radius)) {otherBest=s;v.other=d;v.friend=q; if(affective) v.signal=q.mood.Signal;}
                }
            }
            if(people.Count<64) ScanPeople(people);
            else
            {
                IndexPeople();
                float social=Mathf.Max(radius,hear);
                int left=Mathf.Max(0,(int)(p.pos.x-social)/Bucket);
                int right=Mathf.Min(Across-1,(int)(p.pos.x+social)/Bucket);
                int bottom=Mathf.Max(0,(int)(p.pos.y-social)/Bucket);
                int top=Mathf.Min(Across-1,(int)(p.pos.y+social)/Bucket);
                for(int y=bottom;y<=top;y++)
                for(int x=left;x<=right;x++) ScanPeople(neighbours[x+y*Across]);
            }
            foreach(var g in grazers)
            {
                var d=g.pos-p.pos;
                if(g.respawn<=0 && d.sqrMagnitude<preyBest && Visible(p,d,radius))
                {preyBest=d.sqrMagnitude;v.prey=d;v.seesPrey=true;}
            }
            float tree=rules.reach*rules.reach,rock=tree;
            for(int y=(int)p.pos.y-2;y<=(int)p.pos.y+2;y++)
            for(int x=(int)p.pos.x-2;x<=(int)p.pos.x+2;x++)
            {
                if(!Inside(x,y)) continue;
                var tile=At(x,y);
                if(tile!=Land.Forest && tile!=Land.Rock) continue;
                var d=new Vector2(x+.5f,y+.5f)-p.pos;
                if(tile==Land.Forest && d.sqrMagnitude<=tree && Clear(p.pos,p.pos+d))
                {v.tree=d;tree=d.sqrMagnitude;v.hasTree=true;}
                if(tile==Land.Rock && d.sqrMagnitude<=rock && Clear(p.pos,p.pos+d))
                {v.rock=d;rock=d.sqrMagnitude;v.hasRock=true;}
            }
            return v;
        }
    }
}
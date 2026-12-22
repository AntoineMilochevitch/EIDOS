using System;
using System.Collections.Generic;
using UnityEngine;

namespace Eidos
{
    public enum Land : byte { Grass, Forest, Rock, Water, Sand, Shelter, Bridge }
    public enum Verb { Walk, Run, Gather, Eat, Drink, Sleep, Store, Take, Share, Cut, Build }
    public struct Intent
    {
        public Vector2 move;
        public Verb verb;
        public Intent(Vector2 direction, Verb action = Verb.Walk)
        { move = Vector2.ClampMagnitude(direction, 1); verb = action; }
    }

    [Serializable]
    public sealed class Person
    {
        public int id, food, wood, lifespan;
        public Vector2 pos, heading;
        public float age, metabolism, fear, curiosity, strength, sociability, patience, impulsivity, pain, speed;
        public float energy = .85f, water = .85f, health = 1, stamina = 1, rest = .8f, safety = 1;
        public float stress, dopamine, illness, injured, recovery, sleepTime;
        public bool sleeping, slept, alive = true;
        public Verb action;
        public float Fitness => Mathf.Lerp(1, .52f, Mathf.InverseLerp(55, lifespan, age));
        public float Drive => Sq(1-energy)+Sq(1-water)+2*Sq(1-health)+Sq(1-rest)+.25f*Sq(1-stamina)+.3f*Sq(1-safety);
        static float Sq(float x) => x*x;
    }

    [Serializable] public sealed class Beast { public Vector2 pos, home; public float cooldown; }
    [Serializable] public sealed class Patch { public Vector2 pos; public int fruit; public float refill; }
    [Serializable] public sealed class Camp { public Vector2 pos; public int stock; }

    [Serializable]
    public partial class World
    {
        public const int Size = 128, DayTicks = 6000, Capacity = 500;
        public const float Dt = .1f;
        public int seed, tick, living, revision;
        public uint state;
        public Land[] cells = new Land[Size*Size];
        public List<Person> people = new();
        public List<Beast> beasts = new();
        public List<Patch> berries = new();
        public List<Camp> camps = new();
        public List<string> interventions = new();
        public float Light => Mathf.Clamp01(Mathf.Min(Seconds/30, (420-Seconds)/30));
        public float Seconds => tick % DayTicks * Dt;
        public int Day => 1 + tick/DayTicks;
        public float Random01()
        {
            state ^= state << 13; state ^= state >> 17; state ^= state << 5;
            return (state >> 8) / 16777216f;
        }
        float Trait() => .15f + .7f*Random01();
        public static bool Inside(int x,int y) => x>=0 && x<Size && y>=0 && y<Size;
        public Land At(int x,int y) => Inside(x,y) ? cells[x+y*Size] : Land.Rock;
        public Land At(Vector2 p) => At(Mathf.FloorToInt(p.x), Mathf.FloorToInt(p.y));
        public static bool Solid(Land l) => l==Land.Rock || l==Land.Water || l==Land.Forest;
        public Vector2 Free()
        {
            for(int i=0;i<10000;i++)
            {
                Vector2 p=new(2+124*Random01(),2+124*Random01());
                if(At(p)==Land.Grass) return p;
            }
            throw new InvalidOperationException("Carte sans terrain disponible");
        }
        public World(int key, int count)
        {
            if(count<1 || count>Capacity) throw new ArgumentOutOfRangeException(nameof(count));
            seed=key; state=(uint)key | 0x80000000u; living=count;
            float offset=Random01()*500;
            for(int y=0;y<Size;y++)
            for(int x=0;x<Size;x++)
            {
                float river=Mathf.Abs(x-(61+12*Mathf.Sin(y*.09f+offset)+4*Mathf.Sin(y*.18f)));
                float lake=Vector2.Distance(new(x,y),new(26+offset%15,88));
                float pond=Vector2.Distance(new(x,y),new(98,30+offset%12));
                float forest=Mathf.PerlinNoise(offset+x*.065f,offset+y*.065f);
                Land t=forest>.55f && Random01()<.40f ? Land.Forest : Random01()<.027f ? Land.Rock : Land.Grass;
                if(river<3.6f || lake<10 || pond<8) t=Land.Sand;
                if(lake<8.5f || pond<6.5f) t=Land.Water;
                if(river<2.5f) t=y%29<3 ? Land.Bridge : Land.Water;
                cells[x+y*Size]=t;
            }
            for(int i=0;i<17;i++) AddCamp(Free());
            for(int i=0;i<250;i++) AddFood(Free());
            for(int i=0;i<8;i++) AddBeast(Free());
            for(int i=0;i<count;i++)
            {
                float angle=Random01()*Mathf.PI*2;
                people.Add(new Person { id=i+1,pos=Free(),heading=new(Mathf.Cos(angle),Mathf.Sin(angle)),
                    age=18+Random01()*7,lifespan=60+(int)(Random01()*41),metabolism=.85f+.3f*Random01(),
                    curiosity=Trait(),fear=Trait(),strength=Trait(),sociability=Trait(),patience=Trait(),
                    pain=Trait(),impulsivity=Trait(),speed=.88f+.24f*Random01(),rest=.65f+.35f*Random01() });
            }
        }
        public void AddFood(Vector2 p) => berries.Add(new Patch { pos=p,fruit=4 });
        public void AddBeast(Vector2 p) => beasts.Add(new Beast { pos=p,home=p });
        public void AddCamp(Vector2 p)
        {
            camps.Add(new Camp {pos=p});
            cells[(int)p.x+Size*(int)p.y]=Land.Shelter; revision++;
        }
        public Vector2 Move(Vector2 p,Vector2 d)
        {
            if(!Solid(At(p+new Vector2(d.x,0)))) p.x+=d.x;
            if(!Solid(At(p+new Vector2(0,d.y)))) p.y+=d.y;
            return p;
        }
        public Vector2 NearestLand(Vector2 p,Land kind,int range)
        {
            Vector2 result=Vector2.zero;
            float best=range*range;
            for(int y=(int)p.y-range;y<=(int)p.y+range;y++)
            for(int x=(int)p.x-range;x<=(int)p.x+range;x++)
            {
                if(At(x,y)!=kind) continue;
                Vector2 d=new Vector2(x+.5f,y+.5f)-p;
                if(d.sqrMagnitude<=best) { result=d; best=d.sqrMagnitude; }
            }
            return result;
        }
    }
}
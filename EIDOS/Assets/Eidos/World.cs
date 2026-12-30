using System;
using System.Collections.Generic;
using UnityEngine;

namespace Eidos
{
    public enum Land : byte { Grass, Forest, Rock, Water, Sand, Shelter, Bridge }
    public enum Verb { Walk, Run, Gather, Eat, Drink, Sleep, Store, Take, Share, Cut, Build, Mine, Forage, Flask, Fill, Sip, Axe, Basket, Fish, Treat, Fire, Bed, Chest, Cancel }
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
        public int id, food, wood, lifespan, stone, fibre, herbs, fish, doses;
        public bool flask, axe, basket, contact;
        public Vector2 velocity, lastWater, explore;
        public bool knowsWater;
        public int detour, jobTicks, jobTotal, jobTarget=-1, nextTurn;
        public float painLevel, spoilage, noise;
        public Cause death;
        public int diedAt, meals, drinks, interrupted, finished, sleepingTicks, criticalTicks, waterSightings;
        public float distance;
        public int Inventory => food+fish;
        public int Pack(Rules r) => r.pockets+(basket ? r.basketBonus : 0);
        public float Progress => jobTotal==0 ? 0 : (float)jobTicks/jobTotal;
        public Vector2 pos, heading;
        public float age, metabolism, fear, curiosity, strength, sociability, patience, impulsivity, pain, speed;
        public float energy = .85f, water = .85f, health = 1, stamina = 1, rest = .8f, safety = 1;
        public Affect mood=new();
        public Biography story=new();
        public float stress, dopamine, illness, injured, recovery, sleepTime;
        public bool sleeping, slept, alive = true;
        public Verb action;
        public float Fitness => Mathf.Lerp(1, .52f, Mathf.InverseLerp(55, lifespan, age));
        public float digesting, nausea, sleepDebt, inertia, wasted, actionCost;
        public int deepTicks, sleepBouts, failedAttempts;
        public int bites, bitesAsleep;
        public bool deep;
        public bool Resting => sleepTime>0;
        public float Drive(Rules r) =>
            Sq(Mathf.Max(0,r.energyComfort-energy-.5f*digesting)/r.energyComfort)+
            Sq(Mathf.Max(0,r.waterComfort-water)/r.waterComfort)+
            Sq(Mathf.Max(0,r.restComfort-rest)/r.restComfort)+
            2*Sq(1-health)+.25f*Sq(1-stamina)+.3f*Sq(1-safety)+.35f*Sq(sleepDebt)+.18f*Sq(nausea);
        static float Sq(float x) => x*x;
    }

    [Serializable] public sealed class Beast { public Vector2 pos, home; public float cooldown, hunger=.7f, rest; }
    [Serializable] public sealed class Patch { public Vector2 pos; public int fruit; public float refill; }
    [Serializable] public sealed class Camp { public Vector2 pos; public int stock; public float fire, decay; public bool chest, bed, cave; }
    [Serializable] public sealed class Grazer { public Vector2 pos,heading; public float respawn, fed; }
    [Serializable] public sealed class Stump { public int cell; public float remaining; }

    [Serializable]
    public partial class World
    {
        [System.NonSerialized] public bool resilience, autonomy;
        public const int Size = 128, DayTicks = 6000, Capacity = 500;
        public const float Dt = .1f;
        public bool affective, biographical;
        public int seed, tick, living, revision;
        public uint state;
        public Rules rules;
        public Profile profile;
        public Weather weather;
        public Biome[] biomes=new Biome[Size*Size];
        public List<Grazer> grazers=new();
        public List<Stump> stumps=new();
        public List<Vector2> shores=new();
        public int harvests, spoiled, treesCut, built, grazed, kills, catches;
        public float fishStock;
        public Biome Region(Vector2 p) => biomes[(int)p.x+Size*(int)p.y];
        public bool[] shallow=new bool[Size*Size];
        public Land[] cells = new Land[Size*Size];
        public List<Person> people = new();
        public List<Beast> beasts = new();
        public List<Patch> berries = new();
        public List<Camp> camps = new();
        public List<string> interventions = new();
        public float Light => Mathf.Clamp01(Mathf.Min(Seconds/30, (profile.dusk+30-Seconds)/30));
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
        public World(int key, int count, Rules config=null, Profile environment=null)
        {
            if(count<1 || count>Capacity) throw new ArgumentOutOfRangeException(nameof(count));
            rules=config ?? new Rules(); profile=environment ?? new Profile(); fishStock=profile.fishCapacity;
            seed=key; state=unchecked((uint)key*2654435761u+1013904223u); if(state==0) state=1;
            living=count;
            float offset=Random01()*500;
            for(int y=0;y<Size;y++)
            for(int x=0;x<Size;x++)
            {
                float river=Mathf.Abs(x-(61+12*Mathf.Sin(y*.09f+offset)+4*Mathf.Sin(y*.18f)));
                float lake=Vector2.Distance(new(x,y),new(26+offset%15,88));
                float pond=Vector2.Distance(new(x,y),new(98,30+offset%12));
                float forest=Mathf.PerlinNoise(offset+x*.065f,offset+y*.065f);
                float height=Mathf.PerlinNoise(81+x*.037f,offset+25+y*.037f);
                Biome region=height>.655f ? Biome.Highlands : forest>.55f ? Biome.Woodland : Biome.Meadow;
                float roll=Random01();
                Land t=region==Biome.Woodland && roll<rules.forestDensity ? Land.Forest :
                    roll<rules.rockDensity*(region==Biome.Highlands ? 6 : 1) ? Land.Rock : Land.Grass;
                if(river<5 || lake<12 || pond<10)
                {
                    region=forest<.42f ? Biome.Marsh : Biome.Bank;
                    t=region==Biome.Marsh ? Land.Grass : Land.Sand;
                }
                if(lake<8.5f || pond<6.5f) t=Land.Water;
                if(river<2.5f) t=y%29<3 ? Land.Bridge : Land.Water;
                cells[x+y*Size]=t; biomes[x+y*Size]=region;
            }
            uint layout=state;
            for(int i=0;i<profile.springs;i++)
            {
                Vector2 p=Free();
                for(int y=-1;y<=1;y++)
                for(int x=-1;x<=1;x++)
                {
                    int k=(int)p.x+x+Size*((int)p.y+y);
                    shallow[k]=true;
                    cells[k]=x*y==0 ? Land.Water : Land.Sand;
                    biomes[k]=Biome.Bank;
                }
            }
            for(int y=1;y<Size-1;y++)
            for(int x=1;x<Size-1;x++)
                if(At(x,y)==Land.Water && (!Solid(At(x+1,y)) || !Solid(At(x-1,y)) ||
                    !Solid(At(x,y+1)) || !Solid(At(x,y-1)))) shores.Add(new Vector2(x+.5f,y+.5f));
            state=layout^0x2d9312u;
            for(int i=0;i<profile.shelters;i++)
            {
                Vector2 p=Free();
                if(i%4==0)
                {
                    for(int trial=0;trial<100 && Region(p)!=Biome.Highlands;trial++) p=Free();
                    biomes[(int)p.x+Size*(int)p.y]=Biome.Cave;
                }
                AddCamp(p);
            }
            state=layout^0x939105u;
            for(int i=0;i<profile.bushes;i++)
            {
                Vector2 p=Free();
                if(profile.scenario==Scenario.Scarcity)
                    for(int n=0;n<100 && ((int)p.x/12+(int)p.y/12)%4!=0;n++) p=Free();
                AddFood(p);
            }
            state=layout^0x81d23u;
            for(int i=0;i<profile.predators;i++) AddBeast(Free());
            state=layout^0xbabad1u;
            for(int i=0;i<profile.grazers;i++) grazers.Add(new Grazer{pos=Free(),heading=Direction()});
            state=layout^0x63155u;
            for(int i=0;i<count;i++)
            {
                float angle=Random01()*Mathf.PI*2;
                Vector2 spawn=Free();
                for(int n=0;n<30 && beasts.Exists(b=>(b.pos-spawn).sqrMagnitude<36);n++) spawn=Free();
                Vector2 facing=new(Mathf.Cos(angle),Mathf.Sin(angle));
                people.Add(new Person { id=i+1,pos=spawn,heading=facing,explore=facing,
                    water=.65f+.2f*Mathf.Repeat(i*.618034f+(key%101)*.013f,1),
                    energy=.66f+.18f*Mathf.Repeat(i*.41421f+(key%103)*.017f,1),
                    age=18+Random01()*7,lifespan=60+(int)(Random01()*41),metabolism=.85f+.3f*Random01(),
                    curiosity=Trait(),fear=Trait(),strength=Trait(),sociability=Trait(),patience=Trait(),
                    pain=Trait(),impulsivity=Trait(),speed=.88f+.24f*Random01(),rest=.65f+.35f*Random01() });
            }
        }
        public Vector2 Direction() { float a=Random01()*Mathf.PI*2; return new Vector2(Mathf.Cos(a),Mathf.Sin(a)); }
        public void AddFood(Vector2 p) => berries.Add(new Patch { pos=p,fruit=rules.fruitLimit });
        public void AddBeast(Vector2 p) => beasts.Add(new Beast { pos=p,home=p });
        public void AddCamp(Vector2 p)
        {
            camps.Add(new Camp {pos=p,cave=Region(p)==Biome.Cave});
            cells[(int)p.x+Size*(int)p.y]=Land.Shelter; revision++;
        }
        public Vector2 Move(Vector2 p,Vector2 d)
        {
            if(!Solid(At(p+new Vector2(d.x,0)))) p.x+=d.x;
            if(!Solid(At(p+new Vector2(0,d.y)))) p.y+=d.y;
            return p;
        }
    }
}
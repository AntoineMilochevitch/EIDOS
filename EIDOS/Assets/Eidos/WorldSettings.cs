using System;
using UnityEngine;

namespace Eidos
{
    public enum Scenario { Normal, Eden, Drought, Famine, Hunt, LongNight, Scarcity, Crowd }
    public enum Biome { Meadow, Woodland, Bank, Highlands, Marsh, Cave }
    public enum Weather { Clear, Rain, Heat }
    public enum Cause { Alive, Thirst, Hunger, Attack, Disease, Age }

    [Serializable]
    public sealed class Profile
    {
        public Scenario scenario;
        [Min(1)] public int bushes=225;
        [Min(0)] public int springs=20, predators=5, shelters=15, grazers=18;
        [Range(.05f,3)] public float thirst=1, growth=1;
        [Min(0)] public int fishCapacity=40;
        [Min(0)] public float fishPerSecond=.045f;
        [Range(180,510)] public int dusk=390;
        [Range(0,1)] public float rain=.25f, heat=.12f;
        [Range(0,500)] public int populationOverride;
    }

    [Serializable]
    public sealed class Rules
    {
        [Header("Paysage et écologie")]
        [Range(.05f,.65f)] public float forestDensity=.29f;
        [Range(0,.15f)] public float rockDensity=.022f;
        [Range(1,10)] public int fruitLimit=4;
        [Min(1)] public float fruitSeconds=105, treeSeconds=900, spoilSeconds=800, weatherSeconds=120;
        [Min(.1f)] public float huntSpeed=2.65f, territory=12, predatorRest=40, attackDelay=2.5f;
        [Range(.01f,.5f)] public float bite=.105f;
        [Min(1)] public float animalRespawn=300, grazingInterval=65, fireSeconds=240;
        [Min(1)] public float dayHuntRange=7, nightHuntRange=10;
        [Range(0,1)] public float herbChance=.55f, toxicChance=.045f;
        [Range(1,20)] public int stockLimit=5, chestLimit=20;
        [Header("Sens • unités du terrain")]
        [Range(20,360)] public float fieldOfView=160;
        [Range(2,22)] public int daySight=14, nightSight=6;
        [Range(1,20)] public float hearing=9, foodScent=10, waterCue=18;
        [Range(1,2)] public float reach=1.55f;
        [Header("Corps • fractions par seconde")]
        [Min(0)] public float calorie=.00106f, effortEnergy=.00052f, hydration=.00165f, sweat=.00046f;
        [Min(0)] public float tiredness=.00156f, exertion=.00032f, outdoorRest=.0051f, indoorRest=.007f;
        [Min(0)] public float dehydrationDamage=.012f, hungerDamage=.009f, sicknessDamage=.00065f, healing=.0025f;
        [Min(.1f)] public float sicknessSeconds=100;
        [Min(0)] public float infectionRisk=.0015f, recovery=.075f, sprintCost=.115f;
        [Range(.1f,1)] public float nutrition=.34f;
        [Range(.5f,3)] public float walkSpeed=2.1f;
        [Range(1,6)] public float runSpeed=4.6f;
        [Min(1)] public float qualifyingSleep=10;
        [Header("Satiété et hydratation")]
        [Range(.1f,1)] public float energyComfort=0.68f, waterComfort=0.7f, restComfort=0.65f, drinkPortion=0.45f;
        [Min(.001f)] public float digestionRate=0.011f, nauseaSeconds=65f;
        [Min(0)] public float wastePenalty=0.12f, failedAttemptCost=0.001f;
        [Header("Sommeil • secondes simulées")]
        [Min(1)] public float sleepLatency=5f, lightSeconds=20f, wakeSeconds=9f, debtSeconds=850f, debtRestSeconds=220f;
        [Range(0,1)] public float sleepCeiling=.86f, wakeRest=.98f, lowDebt=.12f;
        [Range(0,1)] public float lightRecovery=0.23f;
        [Header("Saison sèche • secondes simulées")]
        [Range(30,180)] public float dryWarning=90f;
        [Range(0,240)] public float dryDuration=150f;
        [Range(1,2)] public float dryThirst=1.35f;
        [Header("Durées • secondes simulées")]
        [Min(.1f)] public float drink=1.5f, gather=1.5f, eat=2, transfer=1, cut=14, build=40;
        [Min(.1f)] public float mine=16, craft=6, fish=10, tend=8, forage=2;
        [Header("Inventaire et fabrication")]
        [Range(1,8)] public int pockets=3, basketBonus=3;
        [Range(1,6)] public int shelterWood=3;
        [Range(1,4)] public int flaskDoses=2;
        [Range(.1f,1)] public float sip=.55f;
        [Header("Affects • durées en secondes")]
        public bool enableAffect=true;
        [Min(.1f)] public float calmSeconds=7, traceSeconds=240, traceRadius=6, bondSeconds=90, separationSeconds=60;
        [Range(0,1)] public float emotionalGain=.35f;
        [Header("LeWM • modulation anticipée")]
        [Range(0,.5f)] public float predictionGain=.30f;
        [Header("Mémoire émotionnelle • secondes simulées")]
        public bool enableBiography=true;
        [Min(.1f)] public float recallRadius=5;
        [Min(1)] public float memoryHalfLife=1200, safeRevisitSeconds=60;
        [Range(0,1)] public float recallGain=.35f, plasticity=.2f;
        [Range(0,.35f)] public float personalityRange=.25f;
        [Header("Humeur et personnalité durable")]
        public bool longMemory;
        public bool adaptiveMood;
        [Range(0,1)] public float comfortGain=.35f;
        [Min(1)] public float moodSeconds=150;
        [Range(0,.35f)] public float moodGain=.18f;
        [Range(0,.1f)] public float slowPlasticity=.025f;
        [Header("Objectif du pont")]
        public float livingPerSecond=.001f, deathPenalty=2;
        [Header("Référence locale • seuils")]
        [Range(.2f,.9f)] public float drinkBelow=.53f, eatBelow=.57f;
        [Range(0,.6f)] public float sleepBelow=.2f;
    }

    public sealed class WorldSettings : ScriptableObject
    {
        public const string AssetPath="Assets/Eidos/Resources/WorldSettings.asset";
        public int seed=42;
        [Range(1,500)] public int population=100;
        [Range(1,16)] public int learners=16;
        public Scenario activeScenario;
        public Rules rules=new();
        public Profile[] profiles=Defaults();
        [Header("Banc d'essai • même série de cartes pour chaque profil")]
        [Range(1,100)] public int seedCount=3;
        [Range(1,30)] public int days=3;
        public int firstSeed=42;

        public static Profile[] Defaults() => new[] {
            new Profile(),
            new Profile{scenario=Scenario.Eden,bushes=360,springs=38,predators=0,shelters=32,heat=0},
            new Profile{scenario=Scenario.Drought,springs=2,thirst=1.32f,rain=0,heat=.75f},
            new Profile{scenario=Scenario.Famine,bushes=29,growth=.32f,grazers=22,fishCapacity=4,fishPerSecond=.005f},
            new Profile{scenario=Scenario.Hunt,predators=30},
            new Profile{scenario=Scenario.LongNight,dusk=215,predators=12},
            new Profile{scenario=Scenario.Scarcity,bushes=95,springs=4,shelters=4},
            new Profile{scenario=Scenario.Crowd,populationOverride=100}
        };
        public Profile Get(Scenario id) => Array.Find(profiles,p=>p.scenario==id)
            ?? throw new InvalidOperationException("Profil absent : "+id);
        public void Validate()
        {
            if(Mathf.Min(rules.calmSeconds,rules.traceSeconds,rules.traceRadius,rules.bondSeconds,rules.separationSeconds)<.1f)
                throw new InvalidOperationException("Vérifier les constantes du moteur affectif.");
            if(rules.sleepCeiling>=rules.wakeRest || rules.sleepBelow>=rules.sleepCeiling)
                throw new InvalidOperationException("Vérifier les seuils de repos, d'endormissement et de réveil.");
            if(rules.herbChance+rules.toxicChance>1 || rules.chestLimit<rules.stockLimit)
                throw new InvalidOperationException("Vérifier la probabilité des plantes et les capacités de stockage.");
            foreach(Scenario id in Enum.GetValues(typeof(Scenario))) Get(id);
            if(profiles.Length!=Enum.GetValues(typeof(Scenario)).Length)
                throw new InvalidOperationException("Un profil unique par scénario est requis.");
            foreach(var p in profiles)
                if(p.rain+p.heat>1) throw new InvalidOperationException("Probabilités météo > 1 : "+p.scenario);
        }
    }
}
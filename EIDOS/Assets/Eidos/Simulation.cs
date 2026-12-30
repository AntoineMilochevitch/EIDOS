using System;
using System.IO;
using UnityEngine;
using Unity.MLAgents;

namespace Eidos
{
    public sealed class Simulation : MonoBehaviour
    {
        public World world;
        public Intent[] actions;
        public World.View[] views;
        public bool connected, paused, ppo;
        bool watch;
        string lifeDir;
        public bool Autonomy {get; private set;}
        public bool Resilience {get; private set;}
        public bool Predictive {get; private set;}
        public bool Persistent => !string.IsNullOrEmpty(lifeDir);
        bool affects, biography, longMemory, adaptiveMood;
        bool[] managed;
        public bool Managed(int index) => connected && managed[index];
        public int rate=1, count=100, seed=42, controlled;
        public WorldSettings settings;
        public Scenario scenario;
        public static string Option(string name,string fallback)
        {
            var args=Environment.GetCommandLineArgs();
            int i=Array.IndexOf(args,name);
            return i>=0 && i+1<args.Length ? args[i+1] : fallback;
        }
        public string status="";
        public EidosAgent[] agents;
        float[] drive;
        float accumulator;
        bool[] terminal;
        public static string SavePath => Path.Combine(Application.persistentDataPath,"eidos-demo-v3.json");
        public static int Argument(string name,int fallback)
        {
            string[] args=Environment.GetCommandLineArgs();
            int i=Array.IndexOf(args,name);
            return i>=0 && i+1<args.Length && int.TryParse(args[i+1],out int v) ? v : fallback;
        }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Boot()
        {
            if(UnityEngine.SceneManagement.SceneManager.GetActiveScene().name=="SampleScene")
                new GameObject("EIDOS").AddComponent<Simulation>();
        }
        void Start()
        {
            settings=Instantiate(Resources.Load<WorldSettings>("WorldSettings"));
            settings.Validate();
            string report=Option("--balance","");
            if(report!="")
            {
                enabled=false;
                try
                {
                    Debug.Log(Bench.Run(settings,report,Argument("--seeds",settings.seedCount),
                        Argument("--days",settings.days),Argument("--seed",settings.firstSeed),Option("--scenario","all")));
                    Application.Quit(0);
                }
                catch(Exception ex) {Debug.LogException(ex);Application.Quit(2);}
                return;
            }
            scenario=Enum.Parse<Scenario>(Option("--scenario",settings.activeScenario.ToString()),true);
            seed=Argument("--seed",settings.seed);
            connected=Array.IndexOf(Environment.GetCommandLineArgs(),"--llapi")>=0;
            ppo=connected && Argument("--ppo",0)==1;
            lifeDir=ppo ? Option("--life-dir","") : "";
            affects=(!connected || Persistent) && Argument("--affect",settings.rules.enableAffect ? 1 : 0)!=0;
            biography=affects && Argument("--biography",settings.rules.enableBiography ? 1 : 0)!=0;
            longMemory=biography && Argument("--long-memory",settings.rules.longMemory ? 1 : 0)!=0;
            adaptiveMood=longMemory && Argument("--adaptive-mood",settings.rules.adaptiveMood ? 1 : 0)!=0;
            Predictive=Persistent && affects && Argument("--lewm",0)==1;
            Resilience=Predictive && biography && Argument("--resilience",0)==1;
            Autonomy=Resilience && Argument("--autonomy",0)==1;
            watch=ppo && Argument("--watch",0)==1;
            int preset=settings.Get(scenario).populationOverride;
            count=Mathf.Clamp(Argument("--population",preset>0 ? preset : connected ? settings.learners : settings.population),1,World.Capacity);
            controlled=connected ? Mathf.Clamp(Argument("--learners",settings.learners),1,Math.Min(16,count)) : 0;
            ResetWorld();
            if(connected)
            {
                var academy=Academy.Instance;
                academy.AutomaticSteppingEnabled=false;
                if(!academy.IsCommunicatorOn) { Debug.LogError("LLAPI indisponible"); Application.Quit(2); return; }
                agents=new EidosAgent[controlled];
                for(int i=0;i<controlled;i++) agents[i]=EidosAgent.Create(this,i);
                academy.OnEnvironmentReset+=RemoteReset;
                academy.AgentPreStep+=RequestLiving;
                Application.runInBackground=true;
                QualitySettings.vSyncCount=0;
                Application.targetFrameRate=watch ? 60 : -1;
            }
            else Application.targetFrameRate=60;
            if(!Application.isBatchMode || Argument("--capture",0)==1) gameObject.AddComponent<Observer>();
        }
        void OnDestroy()
        {
            if(connected && Academy.IsInitialized)
            {
                Academy.Instance.OnEnvironmentReset-=RemoteReset;
                Academy.Instance.AgentPreStep-=RequestLiving;
            }
        }
        World decisionWorld;
        public bool AcceptActions => decisionWorld==world;
        void RequestLiving(int step)
        {
            // The very first Academy reset occurs before AgentPreStep. Subsequent
            // remote resets can arrive later, while the communicator awaits actions.
            decisionWorld=world;
            foreach(var agent in agents)
                if(agent.slot>=0 && world.people[agent.slot].alive) agent.RequestDecision();
        }
        void RemoteReset()
        {
            if(ppo) seed=Mathf.RoundToInt(Academy.Instance.EnvironmentParameters.GetWithDefault("map_seed",seed));
            string input=Persistent ? Path.Combine(lifeDir,"start.json") : "";
            if(Persistent && File.Exists(input))
            {
                var saved=JsonUtility.FromJson<World>(File.ReadAllText(input));
                if(saved.seed!=seed || saved.people.Count!=count || saved.profile.scenario!=scenario ||
                   saved.tick%World.DayTicks!=0 || saved.living==0 || saved.affective!=affects || saved.biographical!=biography || saved.rules.longMemory!=longMemory ||
                   saved.rules.adaptiveMood!=adaptiveMood)
                    throw new InvalidDataException("Monde persistant incompatible");
                Bind(saved);
            }
            else ResetWorld();
        }
        public void ResetWorld()
        {
            var rules=settings.rules;
            if(rules.longMemory!=longMemory || rules.adaptiveMood!=adaptiveMood)
            {
                rules=JsonUtility.FromJson<Rules>(JsonUtility.ToJson(rules));
                rules.longMemory=longMemory;
                rules.adaptiveMood=adaptiveMood;
            }
            Bind(new World(seed,count,rules,settings.Get(scenario)){affective=affects,biographical=biography});
        }
        void Bind(World saved)
        {
            world=saved;
            world.resilience=Resilience;
            world.autonomy=Autonomy;
            managed=new bool[count];
            int next=0;
            for(int i=0;i<controlled;i++)
            {
                while(next<count && !world.people[next].alive) next++;
                if(agents!=null) agents[i].slot=next<count ? next : -1;
                if(next<count) managed[next++]=true;
            }
            actions=new Intent[count]; views=new World.View[count]; drive=new float[count]; terminal=new bool[count];
            accumulator=0; orderSlot=-1;
            Sense();
        }
        public void Refresh()
        {
            world.InvalidatePositions();
            Sense();
        }
        int orderSlot=-1;
        Verb order;
        public void Order(int index,Verb verb)
        {
            if(connected) return;
            orderSlot=index; order=verb;
            status=paused ? "En attente de reprise" : "Ordre transmis";
        }
        void Sense()
        {
            for(int i=0;i<count;i++)
                if(world.people[i].alive) views[i]=world.Observe(world.people[i]);
        }
        public void Save()
        {
            if(connected) return;
            WriteWorld(SavePath);
            status="Monde sauvegardé";
        }
        void WriteWorld(string path)
        {
            string pending=path+".writing";
            File.WriteAllText(pending,JsonUtility.ToJson(world));
            if(File.Exists(path)) File.Replace(pending,path,null);
            else File.Move(pending,path);
        }
        public void Load()
        {
            if(connected || !File.Exists(SavePath)) return;
            var saved=JsonUtility.FromJson<World>(File.ReadAllText(SavePath));
            if(saved.cells.Length!=World.Size*World.Size || saved.people.Count==0) return;
            count=saved.people.Count; seed=saved.seed;
            scenario=saved.profile.scenario; Bind(saved); status="Monde restauré";
        }
        void Update()
        {
            if(connected)
            {
                if(watch)
                {
                    accumulator+=Time.unscaledDeltaTime;
                    if(accumulator>=World.Dt) { accumulator-=World.Dt; Advance(); }
                }
                else for(int i=0;i<8;i++) Advance();
                return;
            }
            if(paused || world.living==0) return;
            accumulator+=Time.unscaledDeltaTime*rate;
            for(int n=0;n<40 && accumulator>=World.Dt;n++)
            { accumulator-=World.Dt; Advance(); }
        }
        void Advance()
        {
            // PPO communicates every simulated second. Keep the physics clock at 10 Hz.
            if(connected && (!ppo || world.tick%10==0))
            {
                Academy.Instance.EnvironmentStep();
                // Python may have reset the world instead of supplying actions.
                if(ppo && decisionWorld!=world) return;
            }
            for(int i=0;i<count;i++)
            {
                var p=world.people[i];
                if(!p.alive) continue;
                drive[i]=p.Drive(world.rules);
                if(i==orderSlot)
                {
                    actions[i]=new Intent(default,order);
                    world.interventions.Add($"{world.tick}|Action|{p.id}|{order}");
                    status="Ordre exécuté";
                }
                else if(!managed[i]) actions[i]=world.Demo(p,views[i]);
            }
            orderSlot=-1;
            world.Step(actions,views);
            Sense();
            if(connected)
            {
                int active=0;
                foreach(var agent in agents)
                {
                    int i=agent.slot;
                    if(i<0 || terminal[i]) continue;
                    Person p=world.people[i];
                    if(p.alive) active++;
                    agent.AddReward(drive[i]-p.Drive(world.rules)-p.actionCost+(p.alive ? World.Dt*world.rules.livingPerSecond : -world.rules.deathPenalty));
                    // A timed action may finish partway through the second. Do not start it twice.
                    if(ppo && p.jobTotal==0 && actions[i].verb!=Verb.Sleep && actions[i].verb!=Verb.Run)
                    {
                        if(actions[i].verb!=Verb.Walk) actions[i]=new Intent(default);
                    }
                    if(!p.alive)
                    {
                        views[i]=world.Observe(p);
                        agent.EndEpisode(); terminal[i]=true;
                    }
                }
                // The observer and the learners stop together at a day boundary. If the
                // cohort dies earlier, let the other inhabitants finish the day unaided.
                if(Persistent && active==0)
                    while(world.living>0 && world.tick%World.DayTicks!=0)
                    {
                        for(int i=0;i<count;i++)
                            if(world.people[i].alive) actions[i]=world.Demo(world.people[i],views[i]);
                        world.Step(actions,views);
                        Sense();
                    }
                if(Persistent && (world.tick%World.DayTicks==0 || world.living==0))
                    WriteWorld(Path.Combine(lifeDir,"end.json"));
                // LLAPI needs a decision packet after the final terminal. Python discards
                // this placeholder and explicitly loads the committed snapshot on reset.
                if(active==0) { if(!Persistent) seed++; ResetWorld(); }
            }

        }
    }
}
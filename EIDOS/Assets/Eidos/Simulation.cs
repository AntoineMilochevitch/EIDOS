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
        public bool connected, paused;
        public int rate=1, count=100, seed=42;
        public string status="";
        public EidosAgent[] agents;
        float[] drive;
        float accumulator;
        bool[] terminal;
        public static string SavePath => Path.Combine(Application.persistentDataPath,"eidos-demo-v1.json");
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
            count=Mathf.Clamp(Argument("--population",100),1,World.Capacity);
            seed=Argument("--seed",42);
            connected=Array.IndexOf(Environment.GetCommandLineArgs(),"--llapi")>=0;
            ResetWorld();
            if(connected)
            {
                var academy=Academy.Instance;
                academy.AutomaticSteppingEnabled=false;
                if(!academy.IsCommunicatorOn) { Debug.LogError("LLAPI indisponible"); Application.Quit(2); return; }
                agents=new EidosAgent[count];
                for(int i=0;i<count;i++) agents[i]=EidosAgent.Create(this,i);
                academy.OnEnvironmentReset+=ResetWorld;
                Application.runInBackground=true;
                QualitySettings.vSyncCount=0;
                Application.targetFrameRate=-1;
            }
            else Application.targetFrameRate=60;
            if(!Application.isBatchMode || Argument("--capture",0)==1) gameObject.AddComponent<Observer>();
        }
        void OnDestroy()
        {
            if(connected && Academy.IsInitialized) Academy.Instance.OnEnvironmentReset-=ResetWorld;
        }
        public void ResetWorld()
        {
            world=new World(seed,count);
            actions=new Intent[count]; views=new World.View[count]; drive=new float[count]; terminal=new bool[count];
            accumulator=0;
            Sense();
        }
        void Sense()
        {
            for(int i=0;i<count;i++)
                if(world.people[i].alive) views[i]=world.Observe(world.people[i]);
        }
        public void Save()
        {
            if(connected) return;
            File.WriteAllText(SavePath,JsonUtility.ToJson(world));
            status="Monde sauvegardé";
        }
        public void Load()
        {
            if(connected || !File.Exists(SavePath)) return;
            var saved=JsonUtility.FromJson<World>(File.ReadAllText(SavePath));
            if(saved.cells.Length!=World.Size*World.Size || saved.people.Count==0) return;
            count=saved.people.Count; seed=saved.seed;
            ResetWorld(); world=saved; Sense(); status="Monde restauré";
        }
        void Update()
        {
            if(connected)
            {
                for(int i=0;i<8;i++) Advance();
                return;
            }
            if(paused || world.living==0) return;
            accumulator+=Time.unscaledDeltaTime*rate;
            for(int n=0;n<40 && accumulator>=World.Dt;n++)
            { accumulator-=World.Dt; Advance(); }
        }
        void Advance()
        {
            if(connected)
            {
                for(int i=0;i<count;i++) if(world.people[i].alive) agents[i].RequestDecision();
                Academy.Instance.EnvironmentStep();
            }
            for(int i=0;i<count;i++)
            {
                var p=world.people[i];
                if(!p.alive) continue;
                drive[i]=p.Drive;
                if(!connected) actions[i]=world.Demo(p,views[i]);
            }
            world.Step(actions,views);
            Sense();
            if(connected)
            {
                for(int i=0;i<count;i++)
                {
                    if(terminal[i]) continue;
                    Person p=world.people[i];
                    agents[i].SetReward(drive[i]-p.Drive+(p.alive ? .0001f : -2f));
                    if(!p.alive)
                    {
                        views[i]=world.Observe(p);
                        agents[i].EndEpisode(); terminal[i]=true;
                    }
                }
                if(world.living==0) { seed++; ResetWorld(); }
            }
            if(world.tick%World.DayTicks==0)
                foreach(var p in world.people) p.slept=false;
        }
    }
}

using System;
using System.IO;
using System.Text;
using System.Globalization;
using System.Threading.Tasks;
using UnityEngine;

namespace Eidos
{
    public static class Bench
    {
        [Serializable]
        sealed class Experiment
        {
            public int seeds, days, firstSeed, learners;
            public Profile[] profiles;
            public Rules rules;
        }

        public static string Run(WorldSettings settings,string path,int seeds,int days,int first,string filter="all")
        {
            settings.Validate();
            var profiles=Array.FindAll(settings.profiles,p=>filter=="all" || string.Equals(filter,p.scenario.ToString(),StringComparison.OrdinalIgnoreCase));
            if(profiles.Length==0 || seeds<1 || days<1) throw new ArgumentException("Scénario, nombre de jours ou graines invalide");
            string[] results=new string[profiles.Length*seeds];
            Rules rules=settings.rules;
            int learners=settings.learners;
            Parallel.For(0,results.Length,new ParallelOptions{MaxDegreeOfParallelism=5},i=>
            {
                Profile profile=profiles[i/seeds];
                int count=profile.populationOverride>0 ? profile.populationOverride : learners;
                var w=new World(first+i%seeds,count,rules,profile);
                var actions=new Intent[count]; var views=new World.View[count];
                var report=new StringBuilder();
                for(int day=1;day<=days;day++)
                {
                    for(int t=0;t<World.DayTicks && w.living>0;t++)
                    {
                        for(int k=0;k<count;k++)
                        {
                            var p=w.people[k]; if(!p.alive) continue;
                            views[k]=w.Observe(p); actions[k]=w.Demo(p,views[k]);
                        }
                        w.Step(actions,views);
                    }
                    int[] causes=new int[6];
                    long ticks=0,asleep=0,critical=0;
                    int drank=0,ate=0,neverSawWater=0,stops=0;
                    float distance=0,wasted=0; long bouts=0,deep=0;
                    foreach(var p in w.people)
                    {
                        causes[(int)p.death]++;
                        ticks+=p.alive ? w.tick : p.diedAt;
                        bouts+=p.sleepBouts; deep+=p.deepTicks; wasted+=p.wasted;
                        asleep+=p.sleepingTicks; critical+=p.criticalTicks;
                        drank+=p.drinks; ate+=p.meals; stops+=p.interrupted; distance+=p.distance;
                        if(p.waterSightings==0) neverSawWater++;
                    }
                    string F(double v)=>v.ToString("0.####",CultureInfo.InvariantCulture);
                    report.AppendLine(string.Join(",",profile.scenario,w.seed,day,count,w.living,
                        causes[1],causes[2],causes[3],causes[4],causes[5],neverSawWater,F(100d*asleep/ticks),
                        F(100d*critical/ticks),F((double)drank*World.DayTicks/ticks),F((double)ate*World.DayTicks/ticks),
                        F(distance/count),stops,w.grazed,w.spoiled,w.catches,F(wasted*World.DayTicks/ticks),
                        F((double)bouts*World.DayTicks/ticks),F(asleep*World.Dt/Math.Max(1,bouts)),F(100d*deep/ticks)));
                }
                results[i]=report.ToString();
            });
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path)));
            File.WriteAllText(path,"scenario,seed,day,initial,alive,thirst,hunger,attack,disease,age,no_water_seen,sleep_pct,critical_pct,drinks_per_day,meals_per_day,mean_distance,interruptions,grazed,spoiled,fished,waste_per_day,bouts_per_day,sleep_duration,deep_pct\n"+string.Concat(results));
            File.WriteAllText(Path.ChangeExtension(path,".json"),JsonUtility.ToJson(new Experiment {
                firstSeed=first,seeds=seeds,days=days,learners=learners,profiles=profiles,rules=rules
            },true));
            return path;
        }
    }
}
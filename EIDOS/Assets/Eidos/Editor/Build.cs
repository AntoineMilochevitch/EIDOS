using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Eidos.Editor
{
    public static class Build
    {
        [MenuItem("EIDOS/Vérifier le simulateur")]
        public static void Check()
        {
            var a=new World(42,100);
            var b=JsonUtility.FromJson<World>(JsonUtility.ToJson(a));
            if(b.people.Count!=100 || b.cells.Length!=16384 || b.state!=a.state) throw new Exception("Save format");
            var moves=new Intent[100]; var views=new World.View[100];
            void Frame(World world)
            {
                for(int i=0;i<100;i++)
                {
                    var p=world.people[i];
                    views[i]=world.Observe(p);
                    moves[i]=world.Demo(p,views[i]);
                }
                world.Step(moves,views);
            }
            for(int t=0;t<100;t++) { Frame(a); Frame(b); }
            if(JsonUtility.ToJson(a)!=JsonUtility.ToJson(b)) throw new Exception("Divergent replay");
            var settings=SettingsEditor.Ensure();
            settings.Validate();
            foreach(var profile in settings.profiles)
            {
                var sample=new World(22,16,settings.rules,profile);
                if(sample.shores.Count==0 || sample.people.Count!=16 || sample.beasts.Count!=profile.predators)
                    throw new Exception("Génération "+profile.scenario);
            }
            var w=new World(9,1);
            var who=w.people[0]; w.beasts.Clear(); w.grazers.Clear(); w.berries.Clear(); w.camps.Clear();
            w.tick=800;
            who.pos=new Vector2(30.5f,30.5f); who.heading=Vector2.right;
            for(int y=26;y<36;y++) for(int x=26;x<36;x++) w.cells[x+y*128]=Land.Grass;
            w.AddFood(who.pos+3*Vector2.right);
            w.cells[31+30*128]=Land.Forest;
            var hidden=w.Observe(who);
            if(hidden.bush!=null || hidden.scent==default || !hidden.hasTree) throw new Exception("Occlusion / odorat");
            w.AddBeast(who.pos+3*Vector2.right);
            if(w.Observe(who).seesPredator || w.Observe(who).sound==default) throw new Exception("Audition");
            w.beasts.Clear();
            w.cells[31+30*128]=Land.Grass;
            who.heading=Vector2.left;
            if(w.Observe(who).bush!=null) throw new Exception("Champ de vision");
            who.heading=Vector2.right;
            if(w.Observe(who).bush==null) throw new Exception("Vue de face");
            who.pos+=2*Vector2.right;
            void Do(Verb verb,int frames)
            {
                for(int i=0;i<frames;i++) {views[0]=w.Observe(who); moves[0]=new Intent(default,verb); w.Step(moves,views);}
            }
            Do(Verb.Gather,14);
            if(who.food!=0 || who.Progress<=0) throw new Exception("Action instantanée");
            Do(Verb.Cancel,1);
            if(who.jobTotal!=0 || w.berries[0].fruit!=4) throw new Exception("Interruption");
            Do(Verb.Gather,15);
            if(who.food!=1 || w.berries[0].fruit!=3) throw new Exception("Cueillette");
            who.fibre=2; Do(Verb.Flask,60);
            if(!who.flask || who.fibre!=0) throw new Exception("Fabrication");
            w.cells[33+30*128]=Land.Water; w.shores.Clear(); w.shores.Add(who.pos+Vector2.right);
            w.AddFood(new Vector2(90,90));
            Do(Verb.Fill,15);
            who.water=.2f; Do(Verb.Sip,15);
            if(who.water<.7f || who.doses!=1) throw new Exception("Gourde");
            Do(Verb.Fish,100);
            if(who.fish!=1 || w.catches!=1 || w.fishStock>=40) throw new Exception("Pêche");
            who.energy=.3f; Do(Verb.Eat,20);
            if(who.fish!=0 || who.food!=1 || who.energy>.32f || who.digesting<.45f) throw new Exception("Alimentation");
            Do(Verb.Walk,480);
            if(who.energy<.68f || who.digesting>.001f) throw new Exception("Digestion différée");
            who.wood=3; Do(Verb.Build,400);
            if(w.Nearby(who)==null || who.wood!=0 || w.built!=1) throw new Exception("Construction");
            who.wood=3; who.fibre=3;
            Do(Verb.Chest,60); Do(Verb.Fire,60); Do(Verb.Bed,60); Do(Verb.Store,10);
            var camp=w.Nearby(who);
            if(camp.stock!=1 || !camp.chest || camp.fire<=0 || !camp.bed || who.food!=0 || who.wood!=0 || who.fibre!=0)
                throw new Exception("Refuge et stockage");
            Do(Verb.Take,10);
            if(camp.stock!=0 || who.food!=1) throw new Exception("Retrait");
            who.illness=100; who.herbs=1; who.painLevel=.8f; Do(Verb.Treat,80);
            if(who.herbs!=0 || who.illness!=0 || who.painLevel>.25f) throw new Exception("Soin");
            who.rest=.2f;
            for(int i=0;i<5;i++) { Do(Verb.Sleep,30); Do(Verb.Cancel,1); }
            if(who.rest>.2f || who.sleepBouts!=0) throw new Exception("Microsommeil");
            float debt=who.sleepDebt;
            Do(Verb.Sleep,55);
            float beforeLight=who.rest;
            Do(Verb.Sleep,125);
            if(who.deep || who.sleepBouts!=1) throw new Exception("Sommeil léger");
            if(!who.slept || who.rest<=beforeLight || w.Observe(who).seesWater) throw new Exception("Sommeil");
            Do(Verb.Sleep,350);
            if(!who.deep || who.deepTicks==0 || who.sleepDebt>=debt) throw new Exception("Sommeil profond");
            who.rest=1; who.sleepDebt=.01f;
            Do(Verb.Sleep,1);
            if(who.inertia<.9f || who.Resting || who.deep) throw new Exception("Inertie");
            Do(Verb.Sleep,70);
            if(who.Resting) throw new Exception("Sommeil sans pression de repos");
            who.energy=who.water=1; who.digesting=0; who.food=1;
            Do(Verb.Eat,20);
            if(who.food!=0 || who.wasted<.9f || who.nausea<.45f || who.actionCost<=0)
                throw new Exception("Gaspillage alimentaire");
            var unavailable=new World.View();
            if(!w.CanAttempt(who,Verb.Drink,unavailable) || !w.CanAttempt(who,Verb.Eat,unavailable)
                || w.Available(who,Verb.Drink,unavailable,out _) || w.Available(who,Verb.Eat,unavailable,out _))
                throw new Exception("Indice illégitime");
            who.health=.0001f; who.water=0;
            Do(Verb.Walk,1);
            if(w.living!=0 || who.alive || who.death!=Cause.Thirst) throw new Exception("Décès");

            var dry=new World(88,2,new Rules{infectionRisk=0},WorldSettings.Defaults()[(int)Scenario.Drought]);
            dry.beasts.Clear(); dry.grazers.Clear(); dry.tick=(int)(dry.DryStart*10)-400;
            dry.shores.Clear(); dry.shores.Add(new Vector2(30.5f,30.5f));
            dry.cells[30+128*30]=Land.Water; dry.cells[31+128*30]=Land.Grass;
            foreach(var p in dry.people)
            {
                p.pos=new Vector2(31.5f,30.5f); p.flask=true; p.water=.37f;
            }
            if(dry.Dry || dry.Dryness<=0) throw new Exception("Préavis de sécheresse");
            for(int t=0;t<2700;t++)
            {
                for(int i=0;i<2;i++)
                {
                    var p=dry.people[i]; views[i]=dry.Observe(p);
                    if(t==500 && (views[i].seesWater || views[i].stream!=default ||
                        dry.Available(p,Verb.Drink,views[i],out _))) throw new Exception("Source à sec");
                    moves[i]=new Intent(default,i==0 && t<20 ? Verb.Fill :
                        i==0 && t>=600 && t<620 ? Verb.Sip : Verb.Walk);
                }
                dry.Step(moves,views);
            }
            if(!dry.people[0].alive || dry.people[1].death!=Cause.Thirst)
                throw new Exception("Réserve avant sécheresse");
            var duel=new World(11,2); duel.beasts.Clear(); duel.grazers.Clear(); duel.berries.Clear();
            duel.people[1].pos=duel.people[0].pos;
            duel.AddFood(duel.people[0].pos); duel.berries[0].fruit=1;
            for(int t=0;t<15;t++)
            {
                for(int i=0;i<2;i++) {views[i]=duel.Observe(duel.people[i]); moves[i]=new Intent(default,Verb.Gather);}
                duel.Step(moves,views);
            }
            if(duel.people[0].food+duel.people[1].food!=1 || duel.berries[0].fruit!=0) throw new Exception("Stock concurrent");
            var crowd=new World(25,500);
            var first=crowd.people[0]; var second=crowd.people[1];
            second.pos=first.pos;
            if(crowd.Observe(first).friend!=second) throw new Exception("Voisinage de foule");
            second.pos=new Vector2(1,1); crowd.InvalidatePositions();
            if(crowd.Observe(first).friend==second) throw new Exception("Position périmée");
            Debug.Log("EIDOS CHECKS OK");
        }
        public static void Windows()
        {
            Check();
            string output=Path.GetFullPath(Path.Combine(Application.dataPath,"../../builds/Eidos/Eidos.exe"));
            string root=Directory.GetParent(Application.dataPath).FullName;
            if(new DirectoryInfo(root).Name=="validation") output=Path.GetFullPath(Path.Combine(root,"../../builds/Eidos/Eidos.exe"));
            var report=BuildPipeline.BuildPlayer(new[]{"Assets/Scenes/SampleScene.unity"},output,
                BuildTarget.StandaloneWindows64,BuildOptions.None);
            if(report.summary.result!=BuildResult.Succeeded) throw new Exception(report.summary.result.ToString());
        }
    }
}
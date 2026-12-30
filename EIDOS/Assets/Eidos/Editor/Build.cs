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
            CheckAffect();
            CheckBiography();
            CheckLongMemory();
            Debug.Log("EIDOS CHECKS OK");
        }
        static void CheckAffect()
        {
            var w=new World(5,2){affective=true};
            var p=w.people[0]; var q=w.people[1];
            q.pos=p.pos;
            q.mood.valence=-.9f;
            var v=w.Observe(p);
            if(v.friend!=q || v.signal.x!=-.9f) throw new Exception("Signal de voisin absent");
            p.safety=0;
            for(int i=0;i<80;i++) p.mood.Advance(p,v,w.rules,0,false);
            if(p.mood.alarm<.3f || p.mood.care<=0 || p.mood.familiar!=q.id) throw new Exception("Réaction affective");
            p.sleeping=true;
            v=w.Observe(p);
            if(v.friend!=null || v.signal!=Vector4.zero) throw new Exception("Fuite de signal social");
            p.safety=1; p.sleeping=false;
            var clone=JsonUtility.FromJson<World>(JsonUtility.ToJson(w));
            var other=clone.people[0];
            float fear=p.mood.alarm;
            for(int i=0;i<1800;i++)
            {
                p.mood.Advance(p,v,w.rules,0,false);
                other.mood.Advance(other,v,clone.rules,0,false);
            }
            if(p.mood.alarm>=fear || p.mood.separation<=0 ||
                JsonUtility.ToJson(p.mood)!=JsonUtility.ToJson(other.mood))
                throw new Exception("Mémoire affective après reprise");
            var quiet=new Person();
            var anticipating=new Person();
            anticipating.mood.Forecast(.7f,.5f,.5f,.1f);
            for(int i=0;i<30;i++)
            {
                quiet.mood.Advance(quiet,default,w.rules,0,false);
                anticipating.mood.Advance(anticipating,default,w.rules,0,false);
            }
            if(anticipating.mood.alarm<=quiet.mood.alarm || anticipating.mood.care<=quiet.mood.care
               || anticipating.mood.valence<=quiet.mood.valence || quiet.mood.apprehension!=0)
                throw new Exception("Modulation anticipée LeWM");
        }
        static void CheckBiography()
        {
            var r=new Rules();
            Person Twin() => new Person{fear=.5f,curiosity=.5f,impulsivity=.5f,sociability=.5f,pos=new Vector2(30,30)};
            void Frame(Person p,int t,Person neighbour=null)
            {
                var v=new World.View{friend=neighbour};
                p.story.Advance(p,v,r,t,false,Verb.Walk,false,0);
                p.mood.Advance(p,v,r,0,false,p.story);
            }
            var traveller=Twin();
            var source=new World.View{water=Vector2.right,seesWater=true};
            traveller.action=Verb.Drink;
            var journal=traveller.story;
            journal.TrackSites(traveller,source,r,1,false);
            if(journal.sites.Count!=0) throw new Exception("Tentative sans succès");
            journal.TrackSites(traveller,source,r,2,true);
            var firstSite=journal.RecallSite(traveller,true);
            if(firstSite.x<=0 || firstSite.z<=0 || journal.RecallSite(traveller,false)!=default)
                throw new Exception("Confusion des ressources");
            traveller.deep=traveller.sleeping=true;
            journal.TrackSites(traveller,default,r,3,false);
            if(journal.RecallSite(traveller,true)!=default) throw new Exception("Rappel pendant le sommeil");
            traveller.deep=traveller.sleeping=false;
            journal=JsonUtility.FromJson<Biography>(JsonUtility.ToJson(journal));
            if(journal.RecallSite(traveller,true).z<=firstSite.z) throw new Exception("Consolidation du lieu");
            traveller.pos+=Vector2.right*40;
            if(journal.RecallSite(traveller,true)!=default) throw new Exception("Lieu hors de portée");
            traveller.pos-=Vector2.right*40;
            for(int t=10;t<=150;t+=10) journal.TrackSites(traveller,default,r,t,false);
            if(journal.sites.Count!=0) throw new Exception("Source disparue");
            var visitor=Twin();
            void Visit(int tick) => visitor.story.Advance(visitor,default,r,tick,false,Verb.Walk,false,0,true);
            visitor.safety=.1f;
            Visit(1);
            visitor.safety=1;
            visitor.pos+=Vector2.right;
            for(int t=2;t<=401;t++) Visit(t);
            var memory=visitor.story;
            if(memory.recallOffset.x>=0 || memory.reassurance!=0 || memory.warning<.4f)
                throw new Exception("Direction et alerte avant consolidation");
            visitor.sleeping=true; Visit(402);
            if(memory.episodes[0].reassurance!=0 || memory.remembered!=0)
                throw new Exception("Sommeil léger et rappel");
            visitor.deep=true; Visit(403);
            visitor.story=memory=JsonUtility.FromJson<Biography>(JsonUtility.ToJson(memory));
            visitor.deep=visitor.sleeping=false; Visit(404);
            if(memory.reassurance<=0 || memory.warning>=memory.remembered || memory.warning<=0)
                throw new Exception("Réévaluation sans effacement");
            visitor.pos+=Vector2.right*20; Visit(405);
            if(memory.remembered!=0 || memory.recallOffset!=default)
                throw new Exception("Souvenir hors de portée");
            visitor.pos-=Vector2.right*20;
            visitor.safety=.1f; Visit(406);
            if(memory.reassurance!=0 || memory.warning<.4f || memory.episodes[0].safeEvidence!=0)
                throw new Exception("Retour de la menace");
            var exposed=Twin(); var control=Twin(); var donor=new Person{id=17};
            exposed.safety=.1f;
            Frame(exposed,1,donor);
            if(exposed.story.vigilance!=0 || exposed.story.episodes[0].other!=0)
                throw new Exception("Acquisition prématurée ou attribution au voisin");
            exposed.safety=1;
            exposed.sleeping=true; Frame(exposed,2);
            if(exposed.story.consolidations!=0) throw new Exception("Sommeil léger");
            exposed.deep=true; Frame(exposed,3); Frame(exposed,4);
            if(exposed.story.consolidations!=1 || exposed.story.vigilance<=0 || exposed.fear!=control.fear)
                throw new Exception("Consolidation en sommeil profond");
            // Transfer history alone, leaving both agents with identical bodies and transient states.
            var recalled=Twin();
            recalled.story=JsonUtility.FromJson<Biography>(JsonUtility.ToJson(exposed.story));
            var away=Twin(); away.pos+=Vector2.right*15;
            away.story=JsonUtility.FromJson<Biography>(JsonUtility.ToJson(exposed.story));
            for(int t=5;t<=34;t++) {Frame(recalled,t); Frame(control,t); Frame(away,t);}
            float response=recalled.mood.alarm;
            if(response<.15f || control.mood.alarm!=0 || away.mood.alarm!=0 || away.mood.seeking>=control.mood.seeking)
                throw new Exception("Spécificité du lieu et généralisation du tempérament");
            for(int t=35;t<=1840;t++) Frame(recalled,t);
            if(recalled.mood.alarm>=response*.2f) throw new Exception("Extinction de la peur conditionnée");

            var helped=Twin(); var stranger=Twin();
            helped.story.Remember(helped,Experience.Help,.85f,1,donor.id,Verb.Share);
            stranger.story=JsonUtility.FromJson<Biography>(JsonUtility.ToJson(helped.story));
            var unknown=new Person{id=18};
            for(int t=2;t<=31;t++){Frame(helped,t,donor);Frame(stranger,t,unknown);}
            if(helped.mood.trust<=stranger.mood.trust+.05f) throw new Exception("Confiance non spécifique");
            Debug.Log($"EIDOS TWINS fear={response:F4} control={control.mood.alarm:F4} away={away.mood.alarm:F4} "+
                      $"safe={recalled.mood.alarm:F4} trust={helped.mood.trust:F4} stranger={stranger.mood.trust:F4}");
            var solved=Twin(); var stuck=Twin();
            foreach(var agent in new[]{solved,stuck})
            {
                agent.story.Advance(agent,default,r,1,true,Verb.Drink,false,0);
                agent.action=Verb.Drink;
                agent.mood.anger=.6f;
                agent.story.Advance(agent,default,r,101,false,Verb.Drink,agent==solved,.1f);
                agent.sleeping=agent.deep=true;
                Frame(agent,102);
            }
            if(solved.story.tolerance<=0 || stuck.story.tolerance>=0)
                throw new Exception("Évolution de la tolérance après un échec");
            for(int t=1;t<=80;t++) control.story.Remember(control,Experience.Help,1,t,t);
            control.story.Remember(control,Experience.Failure,.2f,81,0,Verb.Drink);
            if(control.story.episodes.Count!=Biography.Limit || control.story.events!=81)
                throw new Exception("Capacité autobiographique ou rejet du vécu récent");
            control.story.Advance(control,default,r,82,false,Verb.Eat,false,0);
            if(control.story.resistance!=0) throw new Exception("Échec attribué au mauvais geste");
            control.story.Advance(control,default,r,83,false,Verb.Drink,false,0);
            if(control.story.resistance<=0) throw new Exception("Souvenir de l'échec absent");
            control.story.Remember(control,Experience.Success,.6f,84,0,Verb.Drink);
            control.story.Advance(control,default,r,85,false,Verb.Drink,false,0);
            if(control.story.resistance!=0) throw new Exception("Réussite ignorée");
        }
        static void CheckLongMemory()
        {
            var r=new Rules{longMemory=true};
            var p=new Person{energy=.1f,water=.2f};
            for(int t=0;t<600;t++) p.mood.Advance(p,default,r,0,false,p.story);
            float low=p.story.mood;
            if(low>=-.1f || low<=-.8f) throw new Exception("Inertie de l'humeur");
            p.story.Remember(p,Experience.Threat,1,600);
            p.sleeping=true;
            p.story.Advance(p,default,r,601,false,Verb.Sleep,false,0);
            if(p.story.vigilance!=0) throw new Exception("Apprentissage avant sommeil profond");
            p.deep=true;
            for(int t=602;t<902;t++)
            {
                p.story.Advance(p,default,r,t,false,Verb.Sleep,false,0);
                p.mood.Advance(p,default,r,0,false,p.story);
            }
            if(p.story.mood<=low || p.story.mood>=0 || p.story.consolidations!=1 ||
               Mathf.Abs(p.story.vigilance-r.slowPlasticity*r.personalityRange/2)>1e-6f)
                throw new Exception("Récupération lente et plasticité");
            var copy=JsonUtility.FromJson<Person>(JsonUtility.ToJson(p));
            if(copy.story.mood!=p.story.mood || !copy.story.deep)
                throw new Exception("Sauvegarde du sommeil");
            r.adaptiveMood=true;
            var well=new Person{energy=.85f,water=.8f,rest=.75f};
            var ill=new Person{energy=.07f,water=.12f,safety=.2f};
            for(int t=0;t<600;t++)
            {
                well.mood.Advance(well,default,r,0,false,well.story);
                ill.mood.Advance(ill,default,r,0,false,ill.story);
            }
            if(!(well.story.mood>0 && ill.story.mood<-.12f))
                throw new Exception("Le confort et la privation doivent produire des humeurs distinctes");
            Debug.Log($"EIDOS MOOD {low:F3} -> {p.story.mood:F3}");
        }
        public static void Windows() => WindowsPlayer("Eidos");
        public static void WindowsResilience() => WindowsPlayer("Eidos96");
        public static void WindowsAutonomy() => WindowsPlayer("Eidos97");
        static void WindowsPlayer(string target)
        {
            Check();
            string root=Directory.GetParent(Application.dataPath).FullName;
            string relative=new DirectoryInfo(root).Name=="validation" ? "../../builds" : "../builds";
            string output=Path.GetFullPath(Path.Combine(root,relative,target,"Eidos.exe"));
            var report=BuildPipeline.BuildPlayer(new[]{"Assets/Scenes/SampleScene.unity"},output,
                BuildTarget.StandaloneWindows64,BuildOptions.None);
            if(report.summary.result!=BuildResult.Succeeded) throw new Exception(report.summary.result.ToString());
        }
    }
}
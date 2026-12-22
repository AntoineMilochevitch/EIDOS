using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Eidos.Editor
{
    public static class Build
    {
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
            var w=new World(9,1);
            var who=w.people[0]; w.beasts.Clear(); w.AddFood(who.pos);
            views[0]=w.Observe(who); moves[0]=new Intent(default,Verb.Gather); w.Step(moves,views);
            if(who.food!=1 || views[0].bush.fruit!=3) throw new Exception("Gather");
            who.rest=.2f; moves[0]=new Intent(default,Verb.Sleep);
            for(int i=0;i<110;i++) w.Step(moves,views);
            if(!who.slept || who.rest<=.2f) throw new Exception("Sleep");
            who.health=.0001f; who.water=0;
            w.Step(moves,views);
            if(w.living!=0 || who.alive) throw new Exception("Death");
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
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using UnityEditor;
using UnityEngine;

namespace Eidos.Editor
{
    [CustomEditor(typeof(WorldSettings))]
    public class SettingsEditor : UnityEditor.Editor
    {
        [MenuItem("EIDOS/Réglages du monde")]
        public static void SelectSettings() => Selection.activeObject=Ensure();

        public static WorldSettings Ensure()
        {
            var asset=AssetDatabase.LoadAssetAtPath<WorldSettings>(WorldSettings.AssetPath);
            if(asset==null)
            {
                asset=CreateInstance<WorldSettings>();
                AssetDatabase.CreateAsset(asset,WorldSettings.AssetPath);
                AssetDatabase.SaveAssets();
            }
            return asset;
        }
        static bool running;
        static string summary;
        static string Output => Path.GetFullPath(Path.Combine(Application.dataPath,"../../runs/balance.csv"));

        [MenuItem("EIDOS/Tester les scénarios")]
        public static async void Compare()
        {
            if(running) return;
            var settings=Ensure();
            AssetDatabase.SaveAssets();
            var snapshot=Instantiate(settings);
            string output=Output;
            running=true;
            summary=null;
            try
            {
                await Task.Run(()=>Bench.Run(snapshot,output,snapshot.seedCount,snapshot.days,snapshot.firstSeed));
                var last=File.ReadLines(output).Skip(1).Select(line=>line.Split(','))
                    .Where(row=>int.Parse(row[2])==snapshot.days).GroupBy(row=>row[0]);
                summary=$"Survivants au jour {snapshot.days} sur {snapshot.seedCount} cartes\n"+
                    string.Join("\n",last.Select(g=>$"{g.Key}    {g.Sum(r=>int.Parse(r[4]))} / {g.Sum(r=>int.Parse(r[3]))}"));
                Debug.Log(summary+"\n"+output);
            }
            catch(System.Exception ex) { Debug.LogException(ex); }
            finally { running=false; DestroyImmediate(snapshot); }
        }
        public override bool RequiresConstantRepaint() => running;
        public override void OnInspectorGUI()
        {
            EditorGUILayout.HelpBox("Modifier avant Play. Les durées sont exprimées en secondes simulées. Les réglages sont copiés à la création du monde.",MessageType.Info);
            DrawDefaultInspector();
            try { ((WorldSettings)target).Validate(); }
            catch(System.Exception ex) { EditorGUILayout.HelpBox(ex.Message,MessageType.Error); return; }
            if(running) EditorGUILayout.HelpBox("Calcul en arrière-plan sur une copie des réglages…",MessageType.Info);
            else if(GUILayout.Button("Comparer les scénarios et exporter les résultats")) Compare();
            if(summary!=null) EditorGUILayout.HelpBox(summary,MessageType.Info);
            if(File.Exists(Output) && GUILayout.Button("Afficher le dernier rapport")) EditorUtility.RevealInFinder(Output);
        }
    }
}
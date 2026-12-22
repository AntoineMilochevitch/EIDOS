using System;
using UnityEngine;

namespace Eidos
{
    public sealed partial class Observer
    {
        int tab;
        static readonly string[] Tabs={"Corps","Sens","Objets","Bilan"};
        static readonly string[] Verbs={"Marche","Course","Cueillir","Manger","Boire","Dormir","Déposer","Retirer",
            "Donner","Couper","Bâtir","Extraire","Glaner","Gourde","Remplir","Gorgée","Hache","Panier","Pêcher","Soins",
            "Feu","Lit","Coffre","Annuler"};
        static readonly string[] Climate={"Clair","Pluie","Canicule"};
        static readonly string[] Regions={"Prairie","Forêt","Rive","Hauteurs","Marais","Grotte"};
        static readonly string[] Causes={"En vie","Soif","Faim","Attaque","Maladie","Âge"};
        static readonly Color Sky=new Color32(104,197,245,255), Amber=new Color32(255,195,103,255),
            Coral=new Color32(254,131,112,255);
        void Marker(Vector2 pos,Color color,float size)
        {
            var a=ToScreen(pos);
            float s=Mathf.Max(4,size*Unit);
            Box(new Rect(a.x-s/2,a.y-s/2,s,s),color);
        }
        void Rabbit(Vector2 pos)
        {
            var a=ToScreen(pos);
            float u=Unit/12;
            Color fur=new Color32(182,116,69,255);
            Box(new Rect(a.x-5*u,a.y-2*u,10*u,6*u),Ink);
            Box(new Rect(a.x-4*u,a.y-2*u,8*u,5*u),fur);
            Box(new Rect(a.x-5*u,a.y-u,3*u,3*u),Color.white);
            Box(new Rect(a.x,a.y-7*u,2*u,6*u),fur);
            Box(new Rect(a.x+3*u,a.y-6*u,2*u,6*u),fur);
            Box(new Rect(a.x+2*u,a.y-u,u,u),Ink);
        }
        void DrawSenses(Person p,World.View v)
        {
            Vector2 a=ToScreen(p.pos);
            for(int i=0;i<8 && !p.sleeping;i++)
            {
                float angle=-Mathf.Atan2(p.heading.y,p.heading.x)*Mathf.Rad2Deg-(i/7f-.5f)*W.rules.fieldOfView;
                float length=W.Ray(p,v,i)*v.range*Unit;
                var prev=GUI.matrix;
                GUIUtility.RotateAroundPivot(angle,a);
                Box(new Rect(a.x,a.y-1,length,2),new Color(.83f,1,.85f,.54f));
                Box(new Rect(a.x+length-2,a.y-2,4,4),Mint);
                GUI.matrix=prev;
            }
            if(v.seesWater) Marker(p.pos+v.water,Sky,.34f);
            if(v.bush!=null) Marker(p.pos+v.fruit,Amber,.34f);
            if(v.seesPredator) Marker(p.pos+v.danger,Coral,.38f);
            if(v.camp!=null) Marker(p.pos+v.shelter,Mint,.34f);
        }
        static string Compass(Vector2 dir)
        {
            if(dir==default) return "—";
            return (dir.y>.3f ? "N" : dir.y<-.3f ? "S" : "")+(dir.x>.3f ? "E" : dir.x<-.3f ? "O" : "");
        }
        void Details(float x,Person p,World.View v)
        {
            Text(x,17,sim.connected && selected<sim.controlled ? "PYTHON    /    LLAPI" : "OBSERVATOIRE    /    AUTO",14,Mint);
            Text(x,61,$"Individu {p.id:000}",23,Color.white);
            Text(x,94,$"{p.age:F1} j    ·    {Regions[(int)W.Region(p.pos)]}    ·    "+
                (!p.alive ? Causes[(int)p.death] : p.deep ? "Profond" : p.sleeping ? "Léger" : p.Resting ? "Endorm." : Verbs[(int)p.action]),14,Soft);
            Box(new Rect(x,121,216,3),new Color32(47,72,76,255));
            Box(new Rect(x,121,216*p.Progress,3),Amber);
            tab=GUI.Toolbar(new Rect(x,136,216,28),tab,Tabs);
            if(tab==0)
            {
                Meter(x,172,"Santé",p.health,Mint); Meter(x,203,"Énergie",p.energy,Amber);
                Meter(x,234,"Hydratation",p.water,Sky); Meter(x,265,"Repos",p.rest,Mint);
                Meter(x,296,"Endurance",p.stamina,Mint); Meter(x,327,"Dette de sommeil",p.sleepDebt,Coral);
                Text(x,358,$"Stress {p.stress:P0}    Douleur {p.painLevel:P0}",13,Soft);
                Text(x,380,$"Digestion {p.digesting:P0}    Nausée {p.nausea:P0}",13,Soft);
                Text(x,402,$"Repas {p.meals}    Boissons {p.drinks}",13,Soft);
                Text(x,424,$"Gaspillage {p.wasted:F1}    Réveil {p.inertia:P0}",13,Soft);
                Text(x,446,(p.illness>0 ? "Malade   " : "")+(W.Dry ? "Sécheresse" : W.Dryness>0 ? "Le sol s’assèche" : $"Sommeils  {p.sleepBouts}"),13,W.Dryness>0 ? Amber : Mint);
            }
            else if(tab==1 && p.alive)
            {
                Text(x,180,p.sleeping ? "Vision au repos" : $"Portée  {v.range:F1}    /    {W.rules.fieldOfView:F0}°",16,Mint);
                void Sight(int y,string name,bool seen,Vector2 d,Color color)
                {
                    Text(x,y,name,14,Soft);
                    Text(x+142,y,seen ? $"{d.magnitude:F1} u" : "—",14,color);
                }
                Sight(213,"Eau",v.seesWater,v.water,Sky);
                Sight(238,"Fruits",v.bush!=null,v.fruit,Amber);
                Sight(263,"Refuge",v.camp!=null,v.shelter,Mint);
                Sight(288,"Prédateur",v.seesPredator,v.danger,Coral);
                Sight(313,"Voisin",v.friend!=null,v.other,Color.white);
                Sight(338,"Herbivore",v.seesPrey,v.prey,Color.white);
                Text(x,375,$"Prédateur entendu    {Compass(v.sound)}",14,Coral);
                Text(x,397,$"Activité proche          {Compass(v.footsteps)}",14,Soft);
                Text(x,419,$"Odeur de fruits          {Compass(v.scent)}",14,Amber);
                Text(x,441,$"Présence d’eau         {Compass(v.stream)}",14,Sky);
            }
            else if(tab==2 && p.alive)
            {
                Text(x,177,$"Fruits {p.food}    Poisson {p.fish}    Sac {p.Inventory}/{p.Pack(W.rules)}",14,Soft);
                Text(x,201,$"Bois {p.wood}    Pierre {p.stone}    Fibres {p.fibre}",14,Soft);
                Text(x,225,$"Herbes {p.herbs}    Gourde "+(p.flask ? $"{p.doses}/{W.rules.flaskDoses}" : "—"),14,Soft);
                Text(x,249,(p.axe ? "Hache    " : "")+(p.basket ? "Panier    " : "")+(v.camp!=null ? $"Stock {v.camp.stock}" : ""),14,Mint);
                for(int i=2;i<Verbs.Length;i++)
                {
                    GUI.enabled=!sim.connected && (i==(int)Verb.Cancel || p.jobTotal==0 && W.Available(p,(Verb)i,v,out _));
                    if(GUI.Button(new Rect(x+(i-2)%3*73,281+(i-2)/3*23,70,21),Verbs[i])) sim.Order(selected,(Verb)i);
                }
                GUI.enabled=true;
            }
            else
            {
                var deaths=new int[6];
                foreach(var q in W.people) deaths[(int)q.death]++;
                Text(x,180,$"Population  {W.living} / {W.people.Count}",16,Mint);
                for(int i=1;i<6;i++) Text(x,193+i*23,Causes[i]+"    "+deaths[i],14,Soft);
                Text(x,342,$"Prédations animales   {W.kills}",14,Soft);
                Text(x,366,$"Fruits cueillis   {W.harvests}",14,Soft);
                Text(x,390,$"Fruits broutés   {W.grazed}",14,Soft);
                Text(x,414,$"Pertes par péremption   {W.spoiled}",14,Soft);
                Text(x,438,$"Prises de pêche   {W.catches}",14,Soft);
            }
            if(!sim.connected)
            {
                Text(x,476,"INTERVENTIONS",13,Mint);
                mode=GUI.SelectionGrid(new Rect(x,501,216,85),mode,Tools,2);
                if(GUI.Button(new Rect(x,598,105,30),"Sauvegarder")) sim.Save();
                if(GUI.Button(new Rect(x+110,598,106,30),"Charger")) {sim.Load();selected=Math.Min(selected,sim.count-1);}
                Text(x,636,sim.status,13,Soft);
            }
            Text(x,674,"Clic droit · déplacer la vue",13,Soft);
            Text(x,695,follow ? "Molette · zoom     F · détacher" : "Molette · zoom     F · suivre",13,Soft);
            Text(x,716,"V · afficher les sens",13,Mint);
        }
    }
}
using System;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Eidos
{
    public sealed partial class Observer : MonoBehaviour
    {
        Simulation sim;
        World W => sim.world;
        World drawn;
        int revision=-1, selected, mode;
        float zoom=18;
        Vector2 center;
        Texture2D ground,town,dungeon;
        GUIStyle label;
        bool capture, follow;
        static readonly string[] Tools={"Inspecter","Fruits","Prédateur","Déplacer","Refuge"};
        static readonly Color Ink=new Color32(14,32,36,250), Mint=new Color32(139,236,190,255), Soft=new Color32(175,200,198,255);
        float Scale => Mathf.Max(.65f,Mathf.Min(Screen.width/1250f,Screen.height/750f));
        float Panel => 255*Scale;
        float Unit => Screen.height/(zoom*2);
        Vector2 Origin => new((Screen.width-Panel)*.5f,Screen.height*.5f);
        Vector2 ToScreen(Vector2 p) => Origin + Vector2.Scale(p-center,new Vector2(Unit,-Unit));
        void Start()
        {
            sim=GetComponent<Simulation>();
            capture=Simulation.Argument("--capture",0)==1;
            if(capture)
            {
                Application.runInBackground=true;
                sim.rate=16;
                follow=true;
                tab=1;
                StartCoroutine(Preview());
            }
            town=Resources.Load<Texture2D>("Art/kenney_tiny-town");
            dungeon=Resources.Load<Texture2D>("Art/kenney_tiny-dungeon");
            town.filterMode=dungeon.filterMode=FilterMode.Point;
            center=W.people[0].pos;
            foreach(var p in W.people)
                if((p.pos-new Vector2(57,66)).sqrMagnitude<(center-new Vector2(57,66)).sqrMagnitude)
                { selected=p.id-1; center=p.pos; }
        }
        void Bake()
        {
            drawn=W; revision=W.revision;
            const int n=World.Size*8;
            if(ground==null) ground=new Texture2D(n,n,TextureFormat.RGBA32,false){filterMode=FilterMode.Point};
            Color32[] pixels=new Color32[n*n];
            var rng=new System.Random(W.seed);
            for(int y=0;y<World.Size;y++)
            for(int x=0;x<World.Size;x++)
            {
                Land land=W.At(x,y);
                float hue=Mathf.PerlinNoise(x*.095f+20,y*.095f);
                Color grass=Color.Lerp(new Color32(85,158,105,255),new Color32(173,200,103,255),hue);
                grass=W.Region(new Vector2(x,y)) switch {
                    Biome.Woodland => Color.Lerp(grass,new Color32(54,130,89,255),.54f),
                    Biome.Highlands => Color.Lerp(grass,new Color32(182,166,135,255),.65f),
                    Biome.Marsh => Color.Lerp(grass,new Color32(68,139,145,255),.68f),
                    Biome.Cave => new Color32(117,106,100,255), _ => grass };
                Color c=land switch {
                    Land.Water => Color.Lerp(new Color32(46,125,170,255),new Color32(61,168,184,255),hue),
                    Land.Bridge => new Color32(163,102,64,255),
                    Land.Sand => new Color32(219,192,132,255),
                    Land.Forest => grass*.88f,
                    _ => grass };
                for(int j=0;j<8;j++)
                for(int i=0;i<8;i++)
                {
                    float v=.99f+(float)rng.NextDouble()*.025f;
                    if(land==Land.Water && j==4 && (x+y)%3==0 && i<5) v=1.28f;
                    if(land==Land.Bridge && i%4==0) v=.72f;
                    if(land==Land.Grass && rng.Next(50)==0) v=.82f;
                    Color tint=c*v; tint.a=1; pixels[(y*8+j)*n+x*8+i]=tint;
                }
            }
            ground.SetPixels32(pixels); ground.Apply();
        }
        System.Collections.IEnumerator Preview()
        {
            yield return new WaitForSecondsRealtime(3);
            yield return new WaitForEndOfFrame();
            var image=new Texture2D(Screen.width,Screen.height,TextureFormat.RGB24,false);
            image.ReadPixels(new Rect(0,0,Screen.width,Screen.height),0,0);
            image.Apply();
            System.IO.File.WriteAllBytes(System.IO.Path.GetFullPath("eidos-preview.png"),image.EncodeToPNG());
            Destroy(image);
            Application.Quit();
        }
        void Update()
        {
            if(capture && Time.realtimeSinceStartup>20) Application.Quit(3);
            var m=Mouse.current; var k=Keyboard.current;
            if(k!=null)
            {
                if(k.spaceKey.wasPressedThisFrame && !sim.connected) sim.paused=!sim.paused;
                if(k.vKey.wasPressedThisFrame) tab=tab==1 ? 0 : 1;
                if(k.fKey.wasPressedThisFrame) follow=!follow;
            }
            if(follow) center=W.people[selected].pos;
            if(m==null) return;
            Vector2 mouse=m.position.ReadValue(); mouse.y=Screen.height-mouse.y;
            if(mouse.x>=Screen.width-Panel || mouse.y<60*Scale) return;
            float scroll=m.scroll.ReadValue().y;
            if(scroll!=0) zoom=Mathf.Clamp(zoom*(scroll>0 ? .85f : 1.18f),5,75);
            if(m.rightButton.isPressed) { follow=false; center-=m.delta.ReadValue()/Unit; }
            center.x=Mathf.Clamp(center.x,0,128); center.y=Mathf.Clamp(center.y,0,128);
            if(!m.leftButton.wasPressedThisFrame) return;
            Vector2 pos=center+Vector2.Scale(mouse-Origin,new Vector2(1,-1))/Unit;
            if(mode==0)
            {
                float best=Mathf.Max(1,14/Unit);
                foreach(var p in W.people)
                    if(p.alive && Vector2.Distance(pos,p.pos)<best) { selected=p.id-1; best=Vector2.Distance(pos,p.pos); }
            }
            else if(!sim.connected && !World.Solid(W.At(pos)))
            {
                if(mode==1) W.AddFood(pos);
                if(mode==2) W.AddBeast(pos);
                if(mode==3) { W.Interrupt(W.people[selected]); W.people[selected].pos=pos; }
                if(mode==4) W.AddCamp(pos);
                sim.Refresh();
                W.interventions.Add(FormattableString.Invariant($"{W.tick}|{mode}|{selected+1}|{pos.x:R}|{pos.y:R}"));
                sim.status="Interventions   "+W.interventions.Count;
            }
        }
        static void Box(Rect r,Color color)
        { GUI.color=color; GUI.DrawTexture(r,Texture2D.whiteTexture); GUI.color=Color.white; }
        void Tile(Texture2D atlas,int index,Vector2 p,float size=1,float width=1,float height=1)
        {
            float s=size*Unit; Vector2 a=ToScreen(p);
            if(a.x < -4*s || a.x>Screen.width-Panel+4*s || a.y < -4*s || a.y>Screen.height+4*s) return;
            GUI.DrawTextureWithTexCoords(new Rect(a.x-s*width/2,a.y-s*height/2,s*width,s*height),atlas,
                new Rect(index%12/12f,1-(index/12+height)/11f,width/12,height/11));
        }
        void Map()
        {
            if(drawn!=W || revision!=W.revision) Bake();
            Box(new Rect(0,0,Screen.width,Screen.height),new Color32(26,59,61,255));
            Vector2 start=ToScreen(new Vector2(0,128));
            GUI.DrawTexture(new Rect(start.x,start.y,128*Unit,128*Unit),ground);
            int dx=(int)(Origin.x/Unit)+3,dy=(int)zoom+3;
            for(int y=Mathf.Max(0,(int)center.y-dy);y<Mathf.Min(128,center.y+dy);y++)
            for(int x=Mathf.Max(0,(int)center.x-dx);x<Mathf.Min(128,center.x+dx);x++)
            {
                Vector2 pos=new(x+.5f,y+.5f);
                int h=(x*1597+y*503+x*y*113)%101;
                switch(W.At(x,y))
                {
                    case Land.Water:
                        if(!W.WaterAvailable(pos))
                        {
                            var dry=ToScreen(pos);
                            Box(new Rect(dry.x-Unit*.5f,dry.y-Unit*.5f,Unit+1,Unit+1),new Color32(148,119,80,209));
                        }
                        break;
                    case Land.Forest: Tile(town,h%7==0 ? 3 : 4,pos+Vector2.up*.38f,1.08f,1,2); break;
                    case Land.Rock: Tile(dungeon,102,pos,1.15f); break;
                    case Land.Grass:
                        if(h<5)
                        {
                            Vector2 dot=ToScreen(pos);
                            float px=Mathf.Max(1,Unit/9);
                            Box(new Rect(dot.x,dot.y,px*2,px),new Color32(66,133,81,170));
                            Box(new Rect(dot.x+px,dot.y-px,px,px),h==1 ? new Color32(255,230,136,255) : new Color32(66,133,81,170));
                        }
                        break;
                }
            }
            foreach(var c in W.camps)
            {
                if(c.cave)
                {
                    Tile(dungeon,102,c.pos,2);
                    var a=ToScreen(c.pos);
                    Box(new Rect(a.x-.38f*Unit,a.y,.76f*Unit,.63f*Unit),Ink);
                }
                else
                {
                    Tile(town,72,c.pos,.87f,3,2);
                    Tile(town,52,c.pos+Vector2.up*1.73f,.87f,3,2);
                }
                if(c.fire>0) Marker(c.pos+Vector2.right,new Color32(255,154,43,255),.38f);
            }
            foreach(var f in W.berries) { Tile(town,5,f.pos,.9f); if(f.fruit>0) Tile(town,29,f.pos,.76f); }
            foreach(var g in W.grazers)
                if(g.respawn<=0) Rabbit(g.pos);
            foreach(var b in W.beasts) Tile(dungeon,110,b.pos,1.25f);
            foreach(var p in W.people)
            {
                if(!p.alive) continue;
                if(p.id==selected+1)
                {
                    Vector2 a=ToScreen(p.pos);
                    Box(new Rect(a.x-Unit*.58f,a.y+Unit*.55f,Unit*1.16f,3),Color.yellow);
                }
                Tile(dungeon,(p.id%2==0 ? 84 : 96)+p.id%5,p.pos,1.13f);
                if(p.sleeping) Text(ToScreen(p.pos).x,ToScreen(p.pos).y-Unit*1.3f,"zz",14,Color.white);
            }
            Box(new Rect(0,0,Screen.width,Screen.height),new Color(.025f,.075f,.23f,.58f*(1-W.Light)));
            if(tab==1 && W.people[selected].alive) DrawSenses(W.people[selected],sim.views[selected]);
        }
        void Text(float x,float y,string value,int size,Color c)
        {
            label.fontSize=size; label.normal.textColor=c;
            GUI.Label(new Rect(x,y,600,32),value,label);
        }
        void Meter(float x,float y,string title,float value,Color color)
        {
            Text(x,y,title,14,Soft); Text(x+178,y,Mathf.RoundToInt(value*100)+" %",13,Color.white);
            Box(new Rect(x,y+21,215,5),new Color32(47,72,76,255));
            Box(new Rect(x,y+21,215*Mathf.Clamp01(value),5),color);
        }
        void OnGUI()
        {
            if(sim==null) return;
            label??=new GUIStyle(GUI.skin.label);
            if(Event.current.type==EventType.Repaint) Map();
            float s=Scale,x=Screen.width/s-255;
            GUI.matrix=Matrix4x4.Scale(new Vector3(s,s,1));
            Box(new Rect(0,0,x,56),Ink); Box(new Rect(x,0,255,Screen.height/s),Ink);
            Text(18,12,"E I D O S",22,Mint);
            int minutes=(300+W.tick%World.DayTicks*1440/World.DayTicks)%1440;
            Text(155,15,$"JOUR {W.Day:00}     {minutes/60:00}:{minutes%60:00}     •     {W.living} vivants     •     {(W.Dry ? "Sécheresse" : W.Dryness>0 ? "Air sec" : Climate[(int)W.weather])}     •     {W.profile.scenario}",16,Color.white);
            if(!sim.connected)
            {
                if(GUI.Button(new Rect(x-333,12,80,31),sim.paused ? "Reprendre" : "Pause")) sim.paused=!sim.paused;
                int j=0;
                foreach(int n in new[]{1,4,16,64})
                {
                    GUI.backgroundColor=n==sim.rate ? Mint : Color.gray;
                    if(GUI.Button(new Rect(x-244+j++*58,12,54,31),"×"+n)) {sim.rate=n;sim.paused=false;}
                }
                GUI.backgroundColor=Color.white;
            }
            x+=19;
            Person p=W.people[selected];
            Details(x,p,sim.views[selected]);
            GUI.matrix=Matrix4x4.identity;
        }
    }
}
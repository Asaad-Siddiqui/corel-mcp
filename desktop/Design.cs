using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Globalization;
using System.Text.RegularExpressions;
using Map = System.Collections.Generic.Dictionary<string,object>;

namespace CorelMcp
{
    sealed class Box
    {
        public readonly double X, Y, W, H;
        public Box(Map b)
        {
            X=b.Num("x"); Y=b.Num("y"); W=b.Num("width", null, .001); H=b.Num("height", null, .001);
        }
    }

    sealed class Segment
    {
        public char Kind;
        public double[] P;

        public static IEnumerable<Segment> Read(string path)
        {
            var words = Regex.Split(path.Trim(), @"[\s,]+");
            bool open = false, edges = false;
            for (int i = 0; i < words.Length; )
            {
                string op = words[i++];
                if (op.Length != 1 || !"MLCZ".Contains(op) || (!open && op != "M"))
                    throw new ArgumentException("Expected an absolute M, L, C or Z path command.");
                int count = op == "C" ? 6 : op == "Z" ? 0 : 2;
                var values = new double[count];
                for (int j=0; j<count; j++)
                {
                    if (i == words.Length || !Double.TryParse(words[i++], NumberStyles.Float, Json.Inv, out values[j]) ||
                        !(Math.Abs(values[j]) <= 100000)) throw new ArgumentException("Invalid path coordinates.");
                }
                if ((op == "Z" || op == "M") && open && !edges) throw new ArgumentException("Empty subpath.");
                open = op != "Z";
                edges = op != "M";
                yield return new Segment {Kind=op[0], P=values};
            }
            if (!edges) throw new ArgumentException("Empty path.");
        }
    }

    sealed class Design
    {
        public readonly double Width, Height;
        public readonly List<Map[]> Batches=new List<Map[]>();
        public IEnumerable<Map> Operations { get { return Batches.SelectMany(b=>b); } }
        public readonly int PageCount;
        public Design(string path)
        {
            path=Files.Input(path, ".json");
            if (!path.EndsWith(".corel.json",StringComparison.OrdinalIgnoreCase) || new FileInfo(path).Length>8000000)
                throw new ArgumentException("Expected a .corel.json file up to 8 MB.");
            var data=Json.Parse(File.ReadAllText(path));
            Width=data.Num("width_mm",null,.1,45000);
            Height=data.Num("height_mm",null,.1,45000);
            if (!data.ContainsKey("pages"))
            {
                PageCount=1;
                Batches.Add(Validate(data.List("operations"),true));
                return;
            }
            if (data.ContainsKey("operations")) throw new ArgumentException("Use pages or operations, not both.");
            var pages=data.List("pages");
            if (pages.Length<1 || pages.Length>250) throw new ArgumentException("Use 1–250 pages per plan. Append further pages in batches.");
            PageCount=pages.Length;
            for (int i=0;i<PageCount;i++)
            {
                var page=pages[i].MapValue();
                var batch=new List<Map>();
                if (i!=0 || page.ContainsKey("width_mm") || page.ContainsKey("height_mm"))
                    batch.Add(new Map{{"op",i==0?"page.resize":"page.append"},
                        {"width_mm",page.Num("width_mm",Width,.1,45000)},{"height_mm",page.Num("height_mm",Height,.1,45000)}});
                if (page.ContainsKey("name")) batch.Add(new Map{{"op","page.rename"},{"name",page.Str("name")}});
                try { batch.AddRange(Validate(page.List("operations"),true)); }
                catch (ArgumentException e) { throw new ArgumentException("Page "+(i+1)+": "+e.Message,e); }
                Batches.Add(batch.ToArray());
            }
        }

        public static Map[] EditFile(string path)
        {
            path=Files.Input(path,".json");
            if (!path.EndsWith(".ops.json",StringComparison.OrdinalIgnoreCase) || new FileInfo(path).Length>8000000)
                throw new ArgumentException("Expected a .ops.json array up to 8 MB.");
            var items=new System.Web.Script.Serialization.JavaScriptSerializer {MaxJsonLength=8000000,RecursionLimit=64}.DeserializeObject(File.ReadAllText(path));
            return Validate(Json.ArrayValue(items,"operations"));
        }

        static void Gradient(Map g)
        {
            Color(g.Get("start")); Color(g.Get("end")); g.Num("angle_degrees",0); g.Flag("radial"); g.Flag("screen");
            g.Num("offset_x",0,-50,50); g.Num("offset_y",0,-50,50);
            if (!g.ContainsKey("stops")) return;
            int last=0;
            foreach (object raw in g.List("stops"))
            {
                var stop=raw.MapValue();
                last=stop.Int("position",null,last+1,99);
                Color(stop.Get("color"));
            }
        }

        public static int[] Color(object value, int count=0)
        {
            string hex=value as string;
            if (hex!=null && Regex.IsMatch(hex,"^#[0-9a-fA-F]{6}$") && count!=4)
                return new[] {1,3,5}.Select(i=>Convert.ToInt32(hex.Substring(i,2),16)).ToArray();
            var array=Json.ArrayValue(value,"color");
            if ((count>0 && array.Length!=count) || (array.Length!=3 && array.Length!=4))
                throw new ArgumentException("Expected 3 RGB or 4 CMYK values.");
            return array.Select(v=>(int)Math.Round(Json.Number(v,"component",0,array.Length==4?100:255))).ToArray();
        }

        public static string Target(Map op)
        {
            object id=op.Get("target")??op.Get("shape_id");
            if (id is Map) id=((Map)id).Get("shape_id")??((Map)id).Get("name");
            if (String.IsNullOrWhiteSpace(id as string)) throw new ArgumentException("Missing string shape_id.");
            return (string)id;
        }

        public static Map[] Validate(object[] items, bool design=false)
        {
            if (items.Length<1 || items.Length>500) throw new ArgumentException("Use 1 to 500 operations.");
            var result=new List<Map>();
            int segments=0;
            var layers=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var raw in items)
            {
                try
                {
                    var op=raw.MapValue();
                    if (op.Get("bounds") is string || op.Get("gradient") is string)
                        throw new ArgumentException("Send bounds and gradient as nested objects. For clients that quote JSON use apply_operations_file.");
                    string name=op.Str("op");
                    if (new[]{"append_page","page.add","add_page"}.Contains(name)) op["op"]=name="page.append";
                    if (!Catalog.Ops.ContainsKey(name)) throw new ArgumentException("Unknown op " + name);
                    bool create=name.StartsWith("shape.create_") || name.StartsWith("text.create_");
                    if (design && !create && name!="layer.create") throw new ArgumentException("Design files support creation only.");
                    if (design && name=="layer.create" && !layers.Add(op.Str("name"))) throw new ArgumentException("Duplicate layer.");
                    var required=Catalog.Ops[name].Split('[')[0].Split(new[]{' '},StringSplitOptions.RemoveEmptyEntries);
                    foreach (var key in required)
                    {
                        var pair=key.Split(':');
                        if (pair.Length==2)
                        {
                            if (!pair[1].Split('|').Contains(op.Str(pair[0]))) throw new ArgumentException("Use "+key);
                            continue;
                        }
                        switch(key)
                        {
                            case "shape_id": Target(op); break;
                            case "ids":
                                var ids=op.List(key);
                                if (ids.Length < (name=="shape.select"?1:2) || ids.Length>500 ||
                                    (name=="shape.boolean" && ids.Length!=2) ||
                                    ids.Any(id=>String.IsNullOrWhiteSpace(id as string)) || ids.Distinct().Count()!=ids.Length)
                                    throw new ArgumentException("Expected distinct string shape IDs.");
                                break;
                            case "style":
                                if (!new[]{"font_family","font_size_pt","bold","italic","alignment","tracking"}.Any(op.ContainsKey))
                                    throw new ArgumentException("Place text style fields directly on the operation.");
                                break;
                            case "bounds": break;
                            case "stroke": Color(op.Get(key)); break;
                            case "start": case "end": Color(op.Get(key)); break;
                            case "value":
                                if (name=="text.set_content") { if (!(op.Get(key) is string)) throw new ArgumentException("Expected text value."); }
                                else Color(op.Get(key),name=="fill.set_rgb"?3:4);
                                break;
                            case "locked": if (!op.ContainsKey(key)) throw new ArgumentException(key); op.Flag(key); break;
                            case "text": case "name": case "layer": case "path_id": case "container_id": op.Str(key); break;
                            case "node_index": case "page_index": op.Int(key,null,1); break;
                            case "sides": op.Int(key,null,3,500); break;
                            case "start_percent": case "end_percent": case "percent": op.Int(key,null,0,100); break;
                            case "path":
                                if (name=="shape.import") Files.Input(op.Str(key),".png .jpg .jpeg .svg");
                                else segments+=Segment.Read(op.Str(key)).Count();
                                break;
                            case "width": case "height": case "height_mm": case "width_mm": case "stroke_mm": op.Num(key,null,.001); break;
                            default: op.Num(key); break;
                        }
                    }
                    if (required.Contains("bounds") || op.ContainsKey("bounds")) new Box(op.Get("bounds").MapValue());
                    if (segments>30000) throw new ArgumentException("Split paths into batches of at most 30,000 segments.");
                    foreach (var field in new[]{"fill","stroke"})
                        if (op.ContainsKey(field) && !Equals(op[field],"none")) Color(op[field]);
                    if (op.ContainsKey("gradient"))
                    {
                        var g=op["gradient"].MapValue();
                        Gradient(g);
                    }
                    if (name=="fill.gradient") Gradient(op);
                    if (name=="shape.fade") { op.Num("offset_x",0,-50,50); op.Num("offset_y",0,-50,50); op.Flag("screen"); }
                    if (op.ContainsKey("expected_text") && !(op["expected_text"] is string)) throw new ArgumentException("expected_text must be the whole original story.");
                    if (name=="page.append" && (op.ContainsKey("width_mm") || op.ContainsKey("height_mm")))
                    {
                        op.Num("width_mm",null,.1,45000); op.Num("height_mm",null,.1,45000);
                    }
                    if (op.ContainsKey("name")) op.Str("name");
                    if (op.ContainsKey("font_family")) op.Str("font_family");
                    foreach (string field in new[]{"bold","italic","star","visible","printable","editable","keep_originals","recursive","center","remove_background","radial"})
                        op.Flag(field);
                    op.Num("corner_radius",0,0); op.Num("angle_degrees",0); op.Num("tracking",0);
                    op.Num("font_size_pt",12,.1,10000); op.Num("stroke_mm",.25,.001); op.Int("transparency",0,0,100);
                    op.Int("opacity",50,0,100); op.Int("feather",15,0,100);
                    if (!new[]{"left","right","center","justify"}.Contains(op.Str("alignment","left"))) throw new ArgumentException("Invalid alignment.");
                    if (!new[]{"logo","detail","photo","line"}.Contains(op.Str("preset","logo"))) throw new ArgumentException("Invalid trace preset.");
                    result.Add(op);
                }
                catch(Exception e) { throw new ArgumentException("Operation "+(result.Count+1)+": "+e.Message,e); }
            }
            return result.ToArray();
        }
    }
}

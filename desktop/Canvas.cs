using System;
using System.Collections.Generic;
using System.Linq;
using Map = System.Collections.Generic.Dictionary<string,object>;

namespace CorelMcp
{
    // Convert page-local mm into the document's existing unit and ruler origin.
    // Neither the reference point nor document preferences are changed.
    sealed partial class Canvas
    {
        readonly dynamic doc, app;
        dynamic page;
        double unit, left, top;
        public Canvas(object application, object document, int pageIndex=0)
        {
            app=application; doc=document;
            unit=(double)doc.ToUnits(1.0,3);
            if (!(unit>0)) throw new InvalidOperationException("Invalid document units.");
            SetPage(pageIndex==0 ? doc.ActivePage : doc.Pages[pageIndex]);
        }
        void SetPage(object p)
        {
            page=p;
            left=page.LeftX;
            top=page.TopY;
        }
        double X(double x) { return left+x*unit; }
        double Y(double y) { return top-y*unit; }
        double Mm(double size) { return Math.Round(size/unit,5); }
        double Px(double x) { return Mm(x-left); }
        double Py(double y) { return Mm(top-y); }
        public double Width { get { return Mm(page.SizeWidth); } }
        public double Height { get { return Mm(page.SizeHeight); } }

        static IEnumerable<object> Items(object collection)
        {
            dynamic all=collection;
            int count=all.Count;
            for (int i=1;i<=count;i++) yield return all[i];
        }
        static IEnumerable<object> Walk(object shapes)
        {
            foreach (dynamic s in Items(shapes))
            {
                yield return s;
                if ((int)s.Type==7)
                    foreach (object child in Walk((object)s.Shapes)) yield return child;
            }
        }
        static readonly string[] Units={"tenth_micron","inch","ft","mm","cm","px","mile","m","km","didot","agate","yd","pica","cicero","pt","Q","H"};
        internal static string UnitName(int id) { return id>=0 && id<Units.Length ? Units[id] : "unit_"+id; }
        static readonly string[] Types={"none","rectangle","ellipse","curve","polygon","bitmap","text","group"};
        static string Id(dynamic s) { return Convert.ToString(s.StaticID,Json.Inv); }
        dynamic Resolve(string id)
        {
            object match=null;
            int numeric;
            if (Int32.TryParse(id,out numeric) && numeric>0)
            {
                dynamic found=page.Shapes.FindShape("",0,numeric,true,"");
                if (found!=null && Id(found)==id) return found;
            }
            foreach (dynamic s in Walk((object)page.Shapes))
            {
                if (Id(s)==id) return s;
                if (s.Name!=id) continue;
                if (match!=null) throw new ArgumentException("Ambiguous shape name. Use a StaticID.");
                match=s;
            }
            if (match==null) throw new ArgumentException("No shape on this page named "+id);
            return match;
        }
        dynamic Layer(string name)
        {
            return Items((object)page.Layers).Single(l=>((dynamic)l).Name==name);
        }
        static object DescribeColor(dynamic c)
        {
            switch((int)c.Type)
            {
                case 2: return new int[]{c.CMYKCyan,c.CMYKMagenta,c.CMYKYellow,c.CMYKBlack};
                case 5: return new int[]{c.RGBRed,c.RGBGreen,c.RGBBlue};
                default: return new {type=(int)c.Type};
            }
        }
        object Describe(dynamic s)
        {
            int type=s.Type;
            var data=new Map {
                {"shape_id",Id(s)}, {"name",s.Name}, {"type",type}, {"type_name",type>=0 && type<Types.Length?Types[type]:"type_"+type}, {"layer",s.Layer.Name},
                {"locked",s.Locked}, {"angle_degrees",s.RotationAngle},
                {"bounds",new {x=Px(s.LeftX), y=Py(s.TopY), width=Mm(s.SizeWidth),height=Mm(s.SizeHeight)}}
            };
            if (type==7) data["children"]=Items((object)s.Shapes).Select(x=>Id(x)).ToArray();
            if (type==6)
            {
                dynamic text=s.Text;
                dynamic story=text.Story;
                data["text"]=story.Text;
                data["editable_text"]=true;
                data["font_style_id"]=(int)story.Style;
                data["tracking"]=story.CharSpacing;
                data["alignment_id"]=(int)story.Alignment;
                data["font_family"]=story.Font;
                data["font_size_pt"]=story.Size;
                data["bold"]=story.Bold;
                data["italic"]=story.Italic;
                data["artistic"]=text.IsArtisticText;
                if (!text.IsArtisticText) data["linked_frames"]=text.FramesInLink;
                if (!text.IsArtisticText) data["overflow"]=text.Overflow;
            }
            if (type==3) data["nodes"]=s.Curve.Nodes.Count;
            if (type!=7 && s.CanHaveFill)
            {
                dynamic f=s.Fill;
                int kind=f.Type;
                data["fill_type"]=kind;
                if (kind==1) data["fill"]=DescribeColor(f.UniformColor);
                if (kind==2)
                {
                    dynamic g=f.Fountain;
                    var stops=new List<object>();
                    dynamic colors=g.Colors;
                    int count=colors.Count;
                    for (int i=0;i<count;i++)
                    {
                        dynamic stop=colors[i];
                        stops.Add(new {position=stop.Position,color=DescribeColor(stop.Color)});
                    }
                    data["gradient"]=new {start=DescribeColor(g.StartColor),end=DescribeColor(g.EndColor),angle=g.Angle,radial=(int)g.Type==2,stops};
                }
            }
            if (type!=7 && s.CanHaveOutline && (int)s.Outline.Type!=0)
            {
                data["stroke_mm"]=Mm(s.Outline.Width);
                data["stroke"]=DescribeColor(s.Outline.Color);
            }
            return data;
        }
        public string Summary()
        {
            return Json.Encode(new {active=page.Index,layer=page.ActiveLayer.Name,count=page.Shapes.Count,
                pages=doc.Pages.Count,dirty=doc.Dirty,width=Width,height=Height,name=doc.Name});
        }

        public object Inspect(int offset=0,int limit=500,bool shapes=true,bool textOnly=false)
        {
            var rows=new List<object>();
            if (shapes)
                foreach (object s in Walk((object)page.Shapes).Where(o=>!textOnly || (int)((dynamic)o).Type==6).Skip(offset).Take(limit+1))
                    rows.Add(Describe(s));
            var layers=new List<object>();
            foreach (dynamic l in Items((object)page.Layers))
                layers.Add(new {name=l.Name,visible=l.Visible,editable=l.Editable,printable=l.Printable});
            return new { name=doc.Name, pages=doc.Pages.Count,page_index=page.Index,page_name=page.Name,
                active_page=doc.ActivePage.Index,dirty=doc.Dirty,document_unit=UnitName((int)doc.Unit),document_unit_id=(int)doc.Unit,root_shapes=page.Shapes.Count,
                canvas=new {width=Width,height=Height,unit="mm",coordinate_space="page_top_left"},
                layers,active_layer=page.ActiveLayer.Name, shapes=rows.Take(limit).ToArray(), offset,
                truncated=rows.Count>limit };
        }
        public string Stamp()
        {
            // A bounded snapshot. Don't silently compare a partial page.
            var snap=Inspect(0,3000);
            if (((dynamic)snap).truncated) throw new InvalidOperationException("Snapshot coverage exceeds 3000 shapes on this release.");
            return Json.Encode(snap);
        }

        public object Nodes(Map args)
        {
            dynamic nodes=Resolve(args.Str("shape_id")).Curve.Nodes;
            int offset=args.Int("offset",0),limit=args.Int("limit",250,1,1000),count=nodes.Count;
            var result=new List<object>();
            for (int i=offset+1; i<=Math.Min(count,(long)offset+limit); i++)
            {
                dynamic n=nodes[i];
                dynamic s=n.NextSegment;
                object controls=null;
                if (s!=null && (int)s.Type==1) controls=new double[]{
                    Px(s.StartingControlPointX),Py(s.StartingControlPointY),Px(s.EndingControlPointX),Py(s.EndingControlPointY)};
                result.Add(new {index=i,x=Px(n.PositionX),y=Py(n.PositionY),type=(int)n.Type,next_controls=controls});
            }
            return new {count,nodes=result};
        }

        dynamic Color(object value)
        {
            var c=Design.Color(value);
            return c.Length==3 ? app.CreateRGBColor(c[0],c[1],c[2]) : app.CreateCMYKColor(c[0],c[1],c[2],c[3]);
        }
        void Gradient(dynamic s,Map g)
        {
            s.Fill.ApplyFountainFill(Color(g["start"]),Color(g["end"]),g.Flag("radial")?2:1,g.Num("angle_degrees",0),
                0,0,50,0,g.Num("offset_x",0),-g.Num("offset_y",0));
            if (g.ContainsKey("stops"))
            {
                dynamic colors=s.Fill.Fountain.Colors;
                foreach (object raw in g.List("stops"))
                {
                    var stop=raw.MapValue();
                    colors.Add(Color(stop["color"]),stop.Int("position"));
                }
            }
            if (g.Flag("screen")) s.Fill.Fountain.MergeMode=28;
        }
        void Outline(dynamic s,Map op)
        {
            if (!op.ContainsKey("stroke") || Equals(op["stroke"],"none")) s.Outline.SetNoOutline();
            else {
                s.Outline.Type=1;
                s.Outline.Width=op.Num("stroke_mm",.25)*unit;
                s.Outline.Color=Color(op["stroke"]);
            }
        }
        static void Style(dynamic s,Map op)
        {
            dynamic t=s.Text.Story;
            if (op.ContainsKey("font_family"))
            {
                string requested=op.Str("font_family");
                t.Font=requested;
                if (!String.Equals((string)t.Font,requested,StringComparison.OrdinalIgnoreCase))
                    throw new InvalidOperationException("CorelDRAW returned '"+t.Font+"' for '"+requested+"'. Inspect for substitution.");
            }
            if (op.ContainsKey("font_size_pt")) t.Size=op.Num("font_size_pt");
            if (op.ContainsKey("bold")) t.Bold=op.Flag("bold");
            if (op.ContainsKey("italic")) t.Italic=op.Flag("italic");
            if (op.ContainsKey("tracking")) t.CharSpacing=op.Num("tracking");
            if (op.ContainsKey("alignment")) t.Alignment=Array.IndexOf(new[]{"","left","right","center","justify"},op.Str("alignment"));
        }
        dynamic PathShape(dynamic layer,string path)
        {
            dynamic curve=doc.CreateCurve(), sub=null;
            foreach (var seg in Segment.Read(path))
            {
                double[] p=seg.P;
                switch(seg.Kind)
                {
                    case 'M': sub=curve.CreateSubPath(X(p[0]),Y(p[1])); break;
                    case 'L': sub.AppendLineSegment(X(p[0]),Y(p[1])); break;
                    case 'C': sub.AppendCurveSegment2(X(p[4]),Y(p[5]),X(p[0]),Y(p[1]),X(p[2]),Y(p[3])); break;
                    case 'Z': sub.Closed=true; break;
                }
            }
            return layer.CreateCurve(curve);
        }
        void Fit(dynamic s, Box b)
        {
            s.SetSize(b.W*unit,b.H*unit);
            s.SetPositionEx(3,X(b.X),Y(b.Y));
        }
        dynamic Create(Map op)
        {
            dynamic l=page.ActiveLayer, s;
            string kind=op.Str("op");
            Box b=op.ContainsKey("bounds")?new Box(op["bounds"].MapValue()):null;
            double x=b==null?0:X(b.X), y=b==null?0:Y(b.Y);
            double r=b==null?0:x+b.W*unit, bottom=b==null?0:y-b.H*unit;
            switch(kind)
            {
                case "shape.create_rectangle":
                    s=l.CreateRectangle2(x,bottom,b.W*unit,b.H*unit,op.Num("corner_radius",0)*unit); break;
                case "shape.create_ellipse": s=l.CreateEllipse(x,y,r,bottom); break;
                case "shape.create_polygon": s=l.CreatePolygon(x,y,r,bottom,op.Int("sides"),1,1,op.Flag("star")); break;
                case "shape.create_line": s=l.CreateLineSegment(X(op.Num("x")),Y(op.Num("y")),X(op.Num("x2")),Y(op.Num("y2"))); break;
                case "shape.create_path": s=PathShape(l,op.Str("path")); break;
                case "text.create_artistic":
                    s=l.CreateArtisticText(x,bottom,op.Str("text"));
                    Style(s,op);
                    Fit(s,b);
                    break;
                case "text.create_frame":
                    s=l.CreateParagraphText(x,y,r,bottom,op.Str("text"));
                    Style(s,op);
                    break;
                case "shape.import":
                    doc.ClearSelection();
                    l.Import(op.Str("path"),0,app.CreateStructImportOptions());
                    dynamic selection=doc.SelectionRange;
                    if (selection.Count==0) throw new InvalidOperationException("No shapes selected after import.");
                    s=selection.Count==1?selection[1]:selection.Group();
                    if (b!=null) Fit(s,b);
                    break;
                default: throw new ArgumentException(kind);
            }
            if (op.ContainsKey("name")) s.Name=op.Str("name");
            if (op.ContainsKey("gradient")) Gradient(s,op["gradient"].MapValue());
            else if (op.ContainsKey("fill"))
            {
                if (Equals(op["fill"],"none")) s.Fill.ApplyNoFill();
                else s.Fill.ApplyUniformFill(Color(op["fill"]));
            }
            if (kind!="shape.import" || op.ContainsKey("stroke")) Outline(s,op);
            if (op.ContainsKey("transparency")) s.Transparency.ApplyUniformTransparency(op.Int("transparency"));
            if (op.ContainsKey("angle_degrees")) s.Rotate(op.Num("angle_degrees"));
            return s;
        }
    }
}

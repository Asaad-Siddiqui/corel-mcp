using System;
using System.Collections.Generic;
using System.Linq;
using Map = System.Collections.Generic.Dictionary<string,object>;

namespace CorelMcp
{
    sealed partial class Canvas
    {
        object Many(Map op)
        {
            string action=op.Str("op");
            dynamic range=app.CreateShapeRange(), result=null;
            var shapes=new List<object>();
            var seen=new HashSet<string>();
            foreach (string id in op.List("ids"))
            {
                dynamic s=Resolve(id);
                if (!seen.Add(Id(s))) throw new ArgumentException("The same shape was referenced twice.");
                range.Add(s);
                shapes.Add(s);
            }
            switch(action)
            {
                case "shape.group": result=range.Group(); break;
                case "shape.combine": result=range.Combine(); break;
                case "shape.select": range.CreateSelection(); break;
                case "shape.boolean":
                    dynamic a=shapes[0],b=shapes[1];
                    bool keep=op.Flag("keep_originals");
                    switch(op.Str("mode"))
                    {
                        case "weld": result=a.Weld(b,keep,keep); break;
                        case "trim": result=a.Trim(b,keep,keep); break;
                        case "intersect": result=a.Intersect(b,keep,keep); break;
                    }
                    if (result==null) throw new InvalidOperationException("Boolean operation returned no shape.");
                    break;
                case "shape.align":
                    int edge=new Dictionary<string,int>{{"left",1},{"center",3},{"right",2},{"top",4},{"middle",12},{"bottom",8}}[op.Str("edge")];
                    if (op.Flag("to_page")) range.AlignToPage(edge);
                    else range.AlignToShape(edge,shapes.Last());
                    break;
                case "shape.distribute": range.Distribute(op.Str("axis")=="horizontal"?4:32); break;
                default: throw new ArgumentException(action);
            }
            if (result==null) return new {op=action,ids=seen};
            if (op.ContainsKey("name")) result.Name=op.Str("name");
            return new {op=action,shape_id=Id(result)};
        }

        object Run(Map op)
        {
            string action=op.Str("op");
            if (action.StartsWith("shape.create_") || action.StartsWith("text.create_") || action=="shape.import")
                return new {op=action,shape_id=Id(Create(op))};
            if (action.StartsWith("page."))
            {
                if (action=="page.rename") doc.ActivePage.Name=op.Str("name");
                if (action=="page.append") { doc.AddPages(1); doc.Pages[doc.Pages.Count].Activate(); }
                if (action=="page.activate") doc.Pages[op.Int("page_index")].Activate();
                if (action=="page.resize" || (action=="page.append" && op.ContainsKey("width_mm")))
                    doc.ActivePage.SetSize(unit*op.Num("width_mm"),unit*op.Num("height_mm"));
                SetPage(doc.ActivePage);
                return new {op=action,page_index=page.Index};
            }
            if (action.StartsWith("layer."))
            {
                string name=op.Str("name");
                dynamic l=action=="layer.create"?page.CreateLayer(name):Layer(name);
                if (action=="layer.set")
                {
                    if (op.ContainsKey("visible")) l.Visible=op.Flag("visible");
                    if (op.ContainsKey("editable")) l.Editable=op.Flag("editable");
                    if (op.ContainsKey("printable")) l.Printable=op.Flag("printable");
                }
                else l.Activate();
                return new {op=action,layer=l.Name};
            }
            if (action=="guide.create")
            {
                dynamic guide=page.GuidesLayer.CreateGuide(X(op.Num("x")),Y(op.Num("y")),X(op.Num("x2")),Y(op.Num("y2")));
                return new {op=action,shape_id=Id(guide)};
            }
            if (op.ContainsKey("ids")) return Many(op);
            dynamic s=Resolve(Design.Target(op));
            string id=Id(s);
            dynamic pieces=null;
            switch(action)
            {
                case "shape.move": s.SetPositionEx(3,X(op.Num("x")),Y(op.Num("y"))); break;
                case "shape.resize":
                    s.SetSizeEx(s.LeftX,s.TopY,unit*op.Num("width"),unit*op.Num("height")); break;
                case "shape.set_bounds": Fit(s,new Box(op["bounds"].MapValue())); break;
                case "shape.rename": s.Name=op.Str("name"); break;
                case "shape.rotate": s.RotationAngle=op.Num("angle_degrees"); break;
                case "shape.flip": s.Flip(Array.IndexOf(new[]{"","horizontal","vertical","both"},op.Str("axis"))); break;
                case "shape.skew": s.Skew(op.Num("x_degrees"),op.Num("y_degrees")); break;
                case "shape.duplicate":
                    dynamic dup=s.Duplicate(unit*op.Num("dx"),-unit*op.Num("dy"));
                    if (op.ContainsKey("name")) dup.Name=op.Str("name");
                    id=Id(dup);
                    break;
                case "shape.delete": s.Delete(); break;
                case "shape.lock": s.Locked=op.Flag("locked"); break;
                case "shape.to_layer": s.MoveToLayer(Layer(op.Str("layer"))); break;
                case "shape.order":
                    switch(op.Str("order"))
                    {
                        case "front": s.OrderToFront(); break;
                        case "back": s.OrderToBack(); break;
                        case "forward": s.OrderForwardOne(); break;
                        case "backward": s.OrderBackOne(); break;
                    }
                    break;
                case "shape.to_curves": s.ConvertToCurves(); break;
                case "shape.break_apart": pieces=s.BreakApartEx(); break;
                case "shape.ungroup": pieces=op.Flag("recursive")?s.UngroupAllEx():s.UngroupEx(); break;
                case "shape.powerclip": s.AddToPowerClip(Resolve(op.Str("container_id")),op.Flag("center")?-1:0); break;
                case "shape.shadow": s.CreateDropShadow(0,op.Int("opacity",50),op.Int("feather",15),unit*op.Num("dx"),-unit*op.Num("dy")); break;
                case "shape.fade":
                    s.Transparency.ApplyFountainTransparency(op.Int("start_percent"),op.Int("end_percent"),op.Flag("radial")?2:1,
                        op.Num("angle_degrees",0),0,0,50,op.Num("offset_x",0),-op.Num("offset_y",0));
                    if (op.Flag("screen")) s.Transparency.MergeMode=28;
                    break;
                case "shape.transparency": s.Transparency.ApplyUniformTransparency(op.Int("percent")); break;
                case "text.set_content":
                    dynamic story=s.Text.Story;
                    if (op.ContainsKey("expected_text") && (string)story.Text!=op.Str("expected_text",""))
                        throw new InvalidOperationException("The complete text story differs. Inspect before replacing.");
                    story.Text=op.Str("value","");
                    break;
                case "text.set_style":
                    if ((int)s.Type!=6) throw new ArgumentException("Select an editable text shape.");
                    dynamic range=s.Text.Story;
                    if (op.ContainsKey("expected_text") && (string)range.Text!=op.Str("expected_text",""))
                        throw new InvalidOperationException("The complete text story differs. Inspect before styling.");
                    Style(s,op);
                    return new {op=action,shape_id=id,font_family=range.Font,font_size_pt=range.Size,
                        bold=range.Bold,italic=range.Italic,overflow=s.Text.IsArtisticText?null:(object)s.Text.Overflow};
                case "text.fit_frame": s.Text.FitTextToFrame(); break;
                case "text.fit_path": s.Text.FitToPath(Resolve(op.Str("path_id"))); break;
                case "fill.set_rgb": case "fill.set_cmyk": s.Fill.ApplyUniformFill(Color(op["value"])); break;
                case "fill.none": s.Fill.ApplyNoFill(); break;
                case "fill.gradient": Gradient(s,op); break;
                case "outline.set": Outline(s,op); break;
                case "outline.none": s.Outline.SetNoOutline(); break;
                case "node.move": s.Curve.Nodes[op.Int("node_index")].SetPosition(X(op.Num("x")),Y(op.Num("y"))); break;
                case "node.break": s.Curve.Nodes[op.Int("node_index")].BreakApart(); break;
                case "node.delete": s.Curve.Nodes[op.Int("node_index")].Delete(); break;
                case "bitmap.trace":
                    int preset=new Dictionary<string,int>{{"logo",2},{"detail",3},{"photo",6},{"line",1}}[op.Str("preset","logo")];
                    dynamic trace=s.Bitmap.Trace(preset);
                    trace.DeleteOriginalObject=false;
                    trace.RemoveBackground=op.Flag("remove_background",true);
                    pieces=trace.Finish();
                    break;
                default: throw new ArgumentException(action);
            }
            if (pieces!=null) return new {op=action,ids=Items((object)pieces).Select(x=>Id(x)).ToArray()};
            return new {op=action,shape_id=id};
        }

        public object[] Apply(string label,Map[] operations)
        {
            var results=new List<object>();
            doc.BeginCommandGroup(label);
            try
            {
                foreach (var op in operations) results.Add(Run(op));
            }
            catch(Exception ex)
            {
                // Undoing an empty command group may undo unrelated user work.
                throw new InvalidOperationException("Operation "+(results.Count+1)+" ("+operations[results.Count].Str("op")+
                    ") failed. The batch may be partial. Inspect the document before retrying. "+ex.Message,ex);
            }
            finally { doc.EndCommandGroup(); }
            return results.ToArray();
        }
    }
}

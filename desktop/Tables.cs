using System;
using System.Collections.Generic;
using System.Linq;
using Map = System.Collections.Generic.Dictionary<string,object>;

namespace CorelMcp
{
    sealed partial class Canvas
    {
        // Infer structure only for a user-selected set of editable components.
        // Do not identify an arbitrary page or a native table as a regular grid.
        sealed class Component
        {
            public string Id;
            public double X,Y,W,H;
            public Map Details;
            public readonly List<Map> Text=new List<Map>();
            public bool Contains(Component text,double tolerance)
            {
                double x=text.X+text.W/2,y=text.Y+text.H/2;
                return x>=X-tolerance && x<=X+W+tolerance && y>=Y-tolerance && y<=Y+H+tolerance;
            }
        }

        static double[] Anchors(IEnumerable<double> values,double tolerance)
        {
            var anchors=new List<double>();
            foreach (double v in values.OrderBy(x=>x))
                if (anchors.Count==0 || v-anchors.Last()>tolerance) anchors.Add(v);
            return anchors.ToArray();
        }

        public object Table(Map args)
        {
            if (args.ContainsKey("group_id")==args.ContainsKey("layer"))
                throw new ArgumentException("Choose one table group_id or a dedicated layer.");
            double tolerance=args.Num("tolerance_mm",.25,0,5);
            dynamic parent=args.ContainsKey("layer")?Layer(args.Str("layer")):Resolve(args.Str("group_id"));
            if (args.ContainsKey("group_id") && (int)parent.Type!=7)
                throw new ArgumentException("Expected a group of editable rectangles and text.");
            var boxes=new List<Component>();
            var stories=new List<Component>();
            var other=new List<string>();
            foreach (dynamic s in Walk((object)parent.Shapes))
            {
                if (boxes.Count+stories.Count+other.Count>=500)
                    throw new ArgumentException("Inspect a smaller group of at most 500 objects.");
                int kind=s.Type;
                if (kind==7) continue;
                if (kind!=1 && kind!=6) { other.Add(Id(s)); continue; }
                var part=new Component {Id=Id(s),X=Px(s.LeftX),Y=Py(s.TopY),W=Mm(s.SizeWidth),
                    H=Mm(s.SizeHeight),Details=(Map)Describe(s)};
                (kind==1?boxes:stories).Add(part);
            }
            if (boxes.Count==0)
                throw new ArgumentException("No rectangle cells found. Inspect native or line-only tables as artwork.");
            var rows=Anchors(boxes.Select(b=>b.Y),tolerance);
            var columns=Anchors(boxes.Select(b=>b.X),tolerance);
            var unmatched=new List<string>();
            foreach (var story in stories)
            {
                var hits=boxes.Where(b=>b.Contains(story,tolerance)).Take(2).ToArray();
                if (hits.Length==1) hits[0].Text.Add(story.Details);
                else unmatched.Add(story.Id);
            }
            var cells=boxes.Select(b=>new {
                row=1+Array.FindIndex(rows,v=>Math.Abs(b.Y-v)<=tolerance),
                column=1+Array.FindIndex(columns,v=>Math.Abs(b.X-v)<=tolerance),
                rectangle=b.Details,text=b.Text
            }).OrderBy(c=>c.row).ThenBy(c=>c.column).ToArray();
            return new {inferred=true,row_count=rows.Length,column_count=columns.Length,
                row_tops_mm=rows,column_lefts_mm=columns,cells,unassigned_text_ids=unmatched,
                other_shape_ids=other,overlapping_anchors=cells.GroupBy(c=>new {c.row,c.column}).Any(g=>g.Count()>1)};
        }
    }
}

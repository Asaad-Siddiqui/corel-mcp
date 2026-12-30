using System;
using System.Collections.Generic;
using System.Linq;
using Map = System.Collections.Generic.Dictionary<string,object>;

namespace CorelMcp
{
    // One source for the advertised input schema and argument validation.
    sealed class Tool
    {
        public readonly string Name, Description;
        public readonly Dictionary<string, string> Fields = new Dictionary<string, string>();
        readonly List<string> required = new List<string>();
        public Tool(string name, string description, string parameters = "")
        {
            Name = name;
            Description = description;
            foreach (var field in parameters.Split(new[] {' '}, StringSplitOptions.RemoveEmptyEntries))
            {
                var pair = field.Split(':');
                var key = pair[0].TrimEnd('?');
                if (pair[0] == key) required.Add(key);
                Fields.Add(key, pair.Length == 1 ? "string" : pair[1]);
            }
        }
        public object Schema()
        {
            var fields = new Map();
            foreach (var field in Fields)
            {
                if (field.Value == "families")
                    fields[field.Key]=new {type="array",minItems=1,maxItems=8,items=new {type="string"}};
                else if (field.Value == "array")
                    fields[field.Key] = new { type = "array", minItems = 1, maxItems = 500,
                        items = new { type = "object", properties = new { op = new { type = "string" } }, required = new[] {"op"} } };
                else fields[field.Key] = new { type = field.Value };
            }
            return new { name = Name, description = Description,
                inputSchema = new { type = "object", properties = fields, required, additionalProperties = false } };
        }
        public void Check(Map args)
        {
            foreach (var key in required)
                if (args.Get(key) == null) throw new ArgumentException("Missing " + key);
            foreach (var key in args.Keys)
            {
                string kind;
                if (!Fields.TryGetValue(key, out kind)) throw new ArgumentException("Unexpected argument " + key);
                switch (kind)
                {
                    case "string": args.Str(key,required.Contains(key)?null:""); break;
                    case "integer": args.Int(key); break;
                    case "number": args.Num(key); break;
                    case "boolean": args.Flag(key); break;
                    case "families": case "array": args.List(key); break;
                }
            }
        }
    }

    static class Catalog
    {
        const string Session = "session_id";
        public static readonly Tool[] Tools = {
            new Tool("design_guide","Embedded CorelDRAW skill. Start with overview. Topics: workflow, direction, reconstruction, type, revision, pages, formats, proof.","topic?"),
            new Tool("font_proof","Render one short line locally in up to eight installed font families, at matched font size. Returns a PNG and measured widths.","text families:families bold?:boolean italic?:boolean"),
            new Tool("compare_images","Compare two aligned local PNG or JPEG files. Returns a heatmap, mean error and worst tile. No network.","reference_path proof_path max_edge?:integer"),
            new Tool("apply_operations_file","Apply a local .ops.json array as a revision-checked edit. Useful for large or nested JSON. Same operation rules and limits as apply_operations.",Session+" expected_revision:integer label path"),
            new Tool("corel_status", "Detect registered CorelDRAW versions and the running app. Never launches CorelDRAW."),
            new Tool("launch_coreldraw", "Attach to CorelDRAW or launch a registered version normally. Omit major for Auto. 17=X7, 18=X8, 24=2022 family. Never handles dialogs.", "major?:integer"),
            new Tool("list_open_documents", "List names, paths and active document in the attached application."),
            new Tool("attach_active_document", "Bind the current document. Returns session_id and revision."),
            new Tool("attach_open_document", "Bind an already open document by exact unique name or full path.", "name_or_path"),
            new Tool("open_document", "Open an existing trusted local .cdr file and attach.", "path"),
            new Tool("create_new_document", "Create a blank document and return a session. Launch CorelDRAW first if needed.", "width_mm:number height_mm:number"),
            new Tool("inspect_pages","Read page names and sizes without activating individual pages. 1-based start, up to 100 per request.",Session+" start?:integer limit?:integer"),
            new Tool("close_saved_document","Close only an explicitly requested, saved and unchanged document. Requires its exact absolute CDR path.",Session+" path expected_revision:integer"),
            new Tool("inspect_document", "Refresh revision. Inspect page, layers, IDs, fills, bounds and editable text. Use include_shapes=false for metadata, text_only=true for text. 1-based page_index, 0=active. Use offset to paginate.", Session+" page_index?:integer include_shapes?:boolean text_only?:boolean max_shapes?:integer offset?:integer"),
            new Tool("inspect_table", "Infer rows and columns from aligned rectangle cells and editable text on the active page. Supply one group_id or dedicated layer. Read-only, not a native table API.",Session+" group_id? layer? tolerance_mm?:number"),
            new Tool("inspect_curve", "Read a curve's nodes by ID or name. Coordinates in mm from top left.", Session+" shape_id offset?:integer limit?:integer"),
            new Tool("list_fonts", "List exact font families. source=corel reads the CorelDRAW chooser, windows reads GDI+, auto uses Corel after connection. Filter by substring. Use font_family on text.set_style.", "query? source? offset?:integer limit?:integer"),
            new Tool("get_operation_schema", "Return the design operation reference and an editable example. Optional prefix e.g. text, shape, bitmap.", "prefix?"),
            new Tool("apply_operations", "Apply 1–500 operations to the active page as a CorelDRAW command group. Get operation schema first. Use IDs or unique names. Inspect after errors.", Session+" expected_revision:integer label operations:array"),
            new Tool("validate_design", "Check a .corel.json design without launching CorelDRAW. Does not modify any document.", "path"),
            new Tool("build_design", "Create a NEW document from a local .corel.json design, leaving it editable and unsaved. Use validate_design first. For long work set batch_size=50, then continue_design until complete.", "path batch_size?:integer"),
            new Tool("continue_design","Run the next pending design batch. Check remaining and revision after a timeout. Do not issue edits between batches.", Session+" expected_revision:integer"),
            new Tool("inspect_reference", "Return a scaled image plus pixel dimensions and dominant colors of a local PNG or JPEG for visual reconstruction.", "path width_px?:integer"),
            new Tool("render_preview", "Return the current page as an inline PNG to compare with a reference. Optionally write it to a local .png.", Session+" destination_path? width_px?:integer overwrite?:boolean"),
            new Tool("undo_last_edit", "Undo the latest verified MCP edit for this session only.", Session),
            new Tool("redo_last_edit", "Redo the latest verified MCP undo.", Session),
            new Tool("save_current_document", "Save a previously named CDR in place only when requested.", Session),
            new Tool("save_document_as", "Save a native CDR. Optional older major 17 through installed version. Existing destination requires overwrite=true.", Session+" destination_path overwrite?:boolean major?:integer"),
            new Tool("export_document", "Export active page to png, jpeg, svg, ai, eps or dxf. PDF uses CorelDRAW document PDF settings. Raster DPI defaults to 150.", Session+" format destination_path dpi?:integer overwrite?:boolean"),
            new Tool("detach_document", "Release the session without closing the document.", Session)
        };

        public static readonly Dictionary<string,string> Ops = new Dictionary<string,string>
        {
            {"page.rename","name"}, {"page.append","[width_mm height_mm]"}, {"page.activate","page_index"}, {"page.resize","width_mm height_mm"},
            {"layer.create","name"}, {"layer.activate","name"}, {"layer.set","name [visible printable editable]"},
            {"guide.create","x y x2 y2"},
            {"shape.create_rectangle","bounds [corner_radius]"}, {"shape.create_ellipse","bounds"},
            {"shape.create_polygon","bounds sides [star]"}, {"shape.create_line","x y x2 y2 stroke stroke_mm"},
            {"shape.create_path","path"}, {"shape.import","path [bounds]"},
            {"text.create_artistic","text bounds [style]"}, {"text.create_frame","text bounds [style]"},
            {"text.set_content","shape_id value [expected_text]"}, {"text.set_style","shape_id style [expected_text]"},
            {"text.fit_frame","shape_id"}, {"text.fit_path","shape_id path_id"},
            {"shape.move","shape_id x y"}, {"shape.resize","shape_id width height"},
            {"shape.set_bounds","shape_id bounds"}, {"shape.rename","shape_id name"},
            {"shape.rotate","shape_id angle_degrees"}, {"shape.flip","shape_id axis:horizontal|vertical|both"},
            {"shape.skew","shape_id x_degrees y_degrees"}, {"shape.duplicate","shape_id dx dy [name]"},
            {"shape.delete","shape_id"}, {"shape.lock","shape_id locked"},
            {"shape.order","shape_id order:front|back|forward|backward"}, {"shape.to_layer","shape_id layer"},
            {"shape.to_curves","shape_id"}, {"shape.break_apart","shape_id"}, {"shape.ungroup","shape_id [recursive]"},
            {"shape.group","ids [name]"}, {"shape.combine","ids [name]"}, {"shape.select","ids"},
            {"shape.boolean","ids mode:weld|trim|intersect [keep_originals name]"},
            {"shape.powerclip","shape_id container_id [center]"},
            {"shape.align","ids edge:left|center|right|top|middle|bottom [to_page]"},
            {"shape.distribute","ids axis:horizontal|vertical"},
            {"shape.shadow","shape_id dx dy [opacity feather]"}, {"shape.transparency","shape_id percent"},
            {"fill.set_rgb","shape_id value"}, {"fill.set_cmyk","shape_id value"}, {"fill.none","shape_id"},
            {"fill.gradient","shape_id start end [angle_degrees radial stops offset_x offset_y screen]"},
            {"shape.fade","shape_id start_percent end_percent [angle_degrees radial offset_x offset_y screen]"} , {"outline.set","shape_id stroke stroke_mm"},
            {"outline.none","shape_id"}, {"node.move","shape_id node_index x y"}, {"node.break","shape_id node_index"},
            {"node.delete","shape_id node_index"}, {"bitmap.trace","shape_id [preset:logo|detail|photo|line remove_background]"}
        };

        public static object Reference(string prefix)
        {
            return new {
                operations = Ops.Where(p=>p.Key.StartsWith(prefix, StringComparison.OrdinalIgnoreCase)).ToDictionary(p=>p.Key,p=>p.Value),
                units = "Top-left mm, Y down. bounds={x,y,width,height}. Angles are degrees counterclockwise. Indices start at 1. Page and layer creation activate the result.",
                targets = "shape_id and ids[] use string StaticIDs or unique names on the current page. Boolean: source then target. bitmap.trace keeps its source. Node operations require curves.",
                appearance = "On creation use optional name, fill, stroke, stroke_mm, angle_degrees, transparency (0–100). Colors are #RRGGBB, [r,g,b], [c,m,y,k] in percent or none. Path: absolute SVG M L C Z with spaces, one command per segment. Import local PNG/JPEG/SVG.",
                style = "Style fields go directly on the op: font_family (exact Corel list_fonts name), font_size_pt, bold, italic, alignment (left|center|right|justify), tracking. Artistic text fits bounds. Frame text wraps. text.set_style affects the whole story, including linked frames. Set expected_text to guard it.",
                design = "Use operations OR pages:[{name,operations,width_mm?,height_mm?}] with root width_mm,height_mm. Only layer.create, shape.create_* and text.create_* in designs. Use apply_operations for edits. Nested parameters must be JSON objects.",
                gradient = "On creation: gradient={start,end,angle_degrees?,radial?,stops?:[{position:40,color:'#FFFABB'}],offset_x?,offset_y?,screen?}. On fill.gradient use these fields directly. Ordered stop positions 1–99. Radial starts outside. Offsets are -50 to 50 percent, Y down.",
                example = new {width_mm=180, height_mm=90, operations=new object[]{
                    new {op="layer.create",name="Title"},
                    new {op="text.create_artistic",name="Heading",text="Open day",font_family="Georgia",bold=true,fill="#102A52",bounds=new{x=10,y=10,width=105,height=22}}
                }}
            };
        }
    }
}

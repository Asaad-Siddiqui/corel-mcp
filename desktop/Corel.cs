using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using Microsoft.Win32;
using Map = System.Collections.Generic.Dictionary<string,object>;

namespace CorelMcp
{
    static class Versions
    {
        public const string ProgId="CorelDRAW.Application.";
        public static int[] Installed()
        {
            var versions=new HashSet<int>();
            foreach (var view in new[] {RegistryView.Registry64,RegistryView.Registry32})
            using (var root=RegistryKey.OpenBaseKey(RegistryHive.ClassesRoot,view))
                for (int major=17;major<=26;major++)
                using (var key=root.OpenSubKey(ProgId+major+@"\CLSID"))
                {
                    Guid clsid;
                    if (key!=null && Guid.TryParse(key.GetValue("") as string,out clsid)) versions.Add(major);
                }
            return versions.OrderByDescending(i=>i).ToArray();
        }
        public static string Label(int major)
        {
            if (major==0) return "Auto";
            return "CorelDRAW "+(major<=18?"X"+(major-10):"v"+major);
        }
    }

    // Accessed only from the dedicated single-threaded apartment.
    sealed class Corel
    {
        dynamic app;
        string binding;
        int? WindowHandle()
        {
            try { return (int)app.AppWindow.Handle; }
            catch (COMException) { return null; }
            catch (Microsoft.CSharp.RuntimeBinder.RuntimeBinderException) { return null; }
        }
        public int Preferred;
        public int Connected { get; private set; }
        readonly Dictionary<string,Session> sessions=new Dictionary<string,Session>();

        sealed class Session
        {
            public object Doc;
            public Changes Events;
            int cookie;
            System.Runtime.InteropServices.ComTypes.IConnectionPoint point;
            public void Watch()
            {
                try
                {
                    dynamic d=Doc;
                    if (!d.Application.EventsEnabled) return;
                    var sink=new Changes();
                    Guid guid=typeof(IDocumentChanges).GUID;
                    ((System.Runtime.InteropServices.ComTypes.IConnectionPointContainer)Doc).FindConnectionPoint(ref guid,out point);
                    point.Advise(sink,out cookie);
                    Events=sink;
                }
                catch (COMException) { Events=null; }
                catch (InvalidCastException) { Events=null; }
            }
            public void Release()
            {
                if (Events==null) return;
                try { point.Unadvise(cookie); }
                catch (COMException) { }
                Events=null;
            }
            public string Fingerprint(Canvas canvas)
            {
                if (Events==null || !((dynamic)Doc).Application.EventsEnabled) return canvas.Stamp();
                return canvas.Summary()+"/"+Events.Version;
            }
            public int Revision;
            public string Stamp;
            public bool Undo,Redo;
            public Queue<Map> Pending;
            public int BatchSize;
            public string ResumeStamp;
            public bool Observe(string stamp)
            {
                if (Stamp==stamp) return false;
                Revision++;
                Stamp=stamp;
                Undo=Redo=false;
                return true;
            }
        }
        public bool Connect(int major=0,bool launch=false)
        {
            if (major==0) major=Preferred;
            if (app!=null)
            {
                try
                {
                    Connected=(int)app.VersionMajor;
                    if (major==0 || major==Connected) return true;
                    if (sessions.Count>0) throw new InvalidOperationException("Detach open sessions before switching CorelDRAW versions.");
                }
                catch (COMException ex)
                {
                    if (ex.ErrorCode!=unchecked((int)0x80010108) && ex.ErrorCode!=unchecked((int)0x800706BA) &&
                        ex.ErrorCode!=unchecked((int)0x800401FD)) throw;
                    sessions.Clear();
                }
                app=null;
                Connected=0;
            }
            int[] available=Versions.Installed();
            if (major!=0 && !available.Contains(major)) throw new ArgumentException("Requested CorelDRAW version is not registered.");
            var candidates=available.Where(v=>major==0 || major==v).ToArray();
            foreach (int v in candidates)
            {
                try
                {
                    dynamic running=Marshal.GetActiveObject(Versions.ProgId+v);
                    if ((int)running.VersionMajor!=v) continue;
                    app=running; Connected=v; binding="running_object"; return true;
                }
                catch (COMException ex) { if (ex.ErrorCode!=unchecked((int)0x800401E3)) throw; }
            }
            // Some releases, including 24.5, expose an application
            // factory without a running-object-table entry on the welcome screen.
            int chosen=0;
            int desktop=System.Diagnostics.Process.GetCurrentProcess().SessionId;
            foreach (var process in System.Diagnostics.Process.GetProcessesByName("CorelDRW"))
            using (process)
            {
                if (process.HasExited || process.SessionId!=desktop) continue;
                int v=process.MainModule.FileVersionInfo.FileMajorPart;
                if (!candidates.Contains(v)) continue;
                if (process.MainWindowHandle==IntPtr.Zero || !process.Responding)
                    throw new InvalidOperationException("CorelDRAW is starting or busy. Retry once the workspace is ready.");
                chosen=Math.Max(chosen,v);
            }
            bool starting=chosen==0;
            if (starting && !launch) return false;
            if (candidates.Length==0) throw new InvalidOperationException("No registered CorelDRAW 17–26 installation found.");
            if (starting) chosen=candidates[0];
            dynamic created=Activator.CreateInstance(Type.GetTypeFromProgID(Versions.ProgId+chosen,true));
            if (starting) created.Visible=true;
            if ((int)created.VersionMajor!=chosen) throw new InvalidOperationException("Registered version does not match the application.");
            Connected=chosen;
            binding=starting?"launch":"running_process_factory";
            app=created;
            return true;
        }

        IEnumerable<object> Documents()
        {
            int count=app.Documents.Count;
            for (int i=1;i<=count;i++) yield return app.Documents[i];
        }
        static string Full(dynamic doc)
        {
            return String.IsNullOrEmpty((string)doc.FilePath)?"":(string)doc.FullFileName;
        }
        object Attach(object document,Design pending=null,int batchSize=0)
        {
            if (document==null) throw new InvalidOperationException("No active document.");
            if (sessions.Count>=64) throw new InvalidOperationException("Detach unused sessions first.");
            var id=Guid.NewGuid().ToString("N");
            var canvas=new Canvas(app,document);
            var state=new Session {Doc=document};
            state.Watch();
            try { state.Stamp=state.Fingerprint(canvas); }
            catch { state.Release(); throw; }
            sessions.Add(id,state);
            if (pending!=null)
            {
                state.Pending=new Queue<Map>(pending.Operations);
                state.BatchSize=batchSize;
                state.ResumeStamp=state.Stamp;
                return Continue(id,state,canvas);
            }
            return new {session_id=id,revision=state.Revision,tracking=state.Events==null?"snapshot":"events",name=((dynamic)document).Name,width_mm=canvas.Width,height_mm=canvas.Height};
        }

        object Continue(string id,Session state,Canvas canvas)
        {
            if (state.Pending==null || state.Pending.Count==0) throw new InvalidOperationException("No pending design in this session.");
            if (state.ResumeStamp!=state.Stamp) throw new InvalidOperationException("Document changed. Inspect before continuing manually.");
            var chunk=state.Pending.Take(state.BatchSize).ToArray();
            state.Undo=state.Redo=false;
            InvalidateOthers(state);
            try { canvas.Apply("Build editable design",chunk); }
            catch
            {
                state.Pending=null;
                throw;
            }
            foreach (var item in chunk) state.Pending.Dequeue();
            state.Stamp=state.Fingerprint(new Canvas(app,state.Doc));
            state.ResumeStamp=state.Stamp;
            state.Revision++;
            int remaining=state.Pending.Count;
            if (remaining==0) state.Pending=null;
            return new {session_id=id,revision=state.Revision,completed_in_batch=chunk.Length,remaining,complete=remaining==0,
                next=remaining==0?"render_preview":"continue_design"};
        }
        dynamic Blank(double width,double height)
        {
            dynamic doc=app.CreateDocument();
            doc.ActivePage.SetSize(doc.ToUnits(width,3),doc.ToUnits(height,3));
            return doc;
        }
        void InvalidateOthers(Session current)
        {
            foreach (var other in sessions.Values)
                if (other!=current && Object.ReferenceEquals(other.Doc,current.Doc))
                    other.Stamp=null;
        }

        public object Call(string tool,Map args)
        {
            switch (tool)
            {
                case "get_operation_schema": return Catalog.Reference(args.Str("prefix",""));
                case "design_guide": return Guide.Read(String.IsNullOrEmpty(args.Str("topic",""))?"overview":args.Str("topic"));
                case "font_proof": return Proof.Fonts(args);
                case "compare_images": return Proof.Compare(args);
                case "validate_design":
                    var design=new Design(args.Str("path"));
                    return new {valid=true,width_mm=design.Width,height_mm=design.Height,pages=design.PageCount,operations=design.Operations.Count(),
                        layers=design.Operations.Count(op=>op.Str("op")=="layer.create"),
                        texts=design.Operations.Count(op=>op.Str("op").StartsWith("text."))};
                case "inspect_reference": return Picture.Reference(args);
                case "list_fonts":
                    string sourceName=args.Str("source","auto");
                    if (!new[]{"auto","corel","windows"}.Contains(sourceName))
                        throw new ArgumentException("Use source auto, corel or windows.");
                    if (sourceName!="windows" && (sourceName=="corel" || app!=null) && Connect())
                        return Fonts.Search((object)app,args);
                    if (sourceName=="corel") throw new InvalidOperationException("Connect to CorelDRAW first.");
                    return Fonts.Search(null,args);
                case "launch_coreldraw":
                    int chosen=args.Int("major",0);
                    Connect(chosen,true);
                    if (chosen!=0) Preferred=chosen;
                    return new {connected=true,major=Connected,version=app.Version};
                case "corel_status":
                    bool connected=Connect();
                    return new {installed=Versions.Installed(),connected,major=Connected,version=connected?(string)app.Version:null,
                        prog_id=connected?Versions.ProgId+Connected:null,connection_method=connected?binding:null,
                        window_handle=connected?WindowHandle():null,documents=connected?(int)app.Documents.Count:0,operations=Catalog.Ops.Count};
                case "detach_document":
                    Session old;
                    if (sessions.TryGetValue(args.Str("session_id"),out old)) old.Release();
                    return new {detached=sessions.Remove(args.Str("session_id"))};
            }
            if (!Connect()) throw new InvalidOperationException("CorelDRAW is not running. Call launch_coreldraw first.");
            switch (tool)
            {
                case "list_open_documents":
                    var docs=new List<object>();
                    foreach (dynamic d in Documents()) docs.Add(new {name=d.Name,path=Full(d),dirty=d.Dirty,document_unit=Canvas.UnitName((int)d.Unit),active=Object.ReferenceEquals(d,app.ActiveDocument)});
                    return new {documents=docs};
                case "attach_open_document":
                    string key=args.Str("name_or_path");
                    var matches=Documents().Where(d=>String.Equals((string)((dynamic)d).Name,key,StringComparison.OrdinalIgnoreCase) ||
                        String.Equals(Full(d),key,StringComparison.OrdinalIgnoreCase)).ToArray();
                    if (matches.Length!=1) throw new ArgumentException("No unique document matches. Use list_open_documents.");
                    ((dynamic)matches[0]).Activate();
                    return Attach(matches[0]);
                case "attach_active_document": return Attach(app.ActiveDocument);
                case "open_document":
                    string source=Files.Input(args.Str("path"),".cdr");
                    if (Documents().Any(d=>String.Equals(Full(d),source,StringComparison.OrdinalIgnoreCase)))
                        throw new InvalidOperationException("Already open. Use attach_open_document with name_or_path.");
                    return Attach(app.OpenDocument(source));
                case "create_new_document": return Attach(Blank(args.Num("width_mm",null,.1,45000),args.Num("height_mm",null,.1,45000)));
                case "build_design":
                    var plan=new Design(args.Str("path"));
                    int batchSize=args.ContainsKey("batch_size")?args.Int("batch_size",null,1,500):0;
                    if (sessions.Count>=64) throw new InvalidOperationException("Detach unused sessions first.");
                    Fonts.Check((object)app,plan.Operations);
                    object fresh=Blank(plan.Width,plan.Height);
                    if (batchSize>0) return Attach(fresh,plan,batchSize);
                    int number=0;
                    foreach (var batch in plan.Batches)
                    {
                        try { new Canvas(app,fresh).Apply("Build page "+(++number),batch); }
                        catch(Exception e) { throw new InvalidOperationException("New document remains open. Check page "+number+". "+e.Message,e); }
                    }
                    return Attach(fresh);
            }
            Session session;
            string id=args.Str("session_id");
            if (!sessions.TryGetValue(id,out session)) throw new ArgumentException("Unknown session. Attach again.");
            dynamic doc=session.Doc;
            if (!Documents().Any(d=>Object.ReferenceEquals(d,session.Doc))) { sessions.Remove(id); throw new InvalidOperationException("Document closed."); }
            if (!Object.ReferenceEquals(doc,app.ActiveDocument)) doc.Activate();
            var canvas=new Canvas(app,session.Doc);
            if (tool=="render_preview") return Picture.Export(doc,args,true);
            if (tool=="inspect_curve") return canvas.Nodes(args);
            bool changed=session.Observe(session.Fingerprint(canvas));
            if (tool=="inspect_table")
                return new {session_id=id,revision=session.Revision,table=canvas.Table(args)};
            if (tool=="inspect_pages")
            {
                int start=args.Int("start",1,1),limit=args.Int("limit",50,1,100),total=doc.Pages.Count;
                var pages=new List<object>();
                for(int i=start;i<=total && i<(long)start+limit;i++)
                {
                    dynamic p=doc.Pages[i];
                    pages.Add(new {index=i,name=p.Name,width_mm=doc.FromUnits(p.SizeWidth,3),height_mm=doc.FromUnits(p.SizeHeight,3)});
                }
                return new {session_id=id,revision=session.Revision,total,active_page=doc.ActivePage.Index,pages};
            }
            if (tool=="inspect_document")
            {
                int index=args.Int("page_index",0);
                var page=index==0?canvas:new Canvas(app,session.Doc,index);
                return new {session_id=id,revision=session.Revision,remaining=session.Pending==null?0:session.Pending.Count,document=page.Inspect(args.Int("offset",0),args.Int("max_shapes",500,1,3000),args.Flag("include_shapes",true),args.Flag("text_only"))};
            }
            if (changed || ((tool.StartsWith("apply_operations") || tool=="continue_design") && args.Int("expected_revision")!=session.Revision))
                throw new InvalidOperationException("Stale revision. Call inspect_document and review the changes.");
            switch (tool)
            {
                case "continue_design": return Continue(id,session,canvas);
                case "apply_operations_file":
                case "apply_operations":
                    var ops=tool=="apply_operations_file"?Design.EditFile(args.Str("path")):Design.Validate(args.List("operations"));
                    Fonts.Check((object)app,ops);
                    session.Undo=session.Redo=false;
                    session.Pending=null;
                    InvalidateOthers(session);
                    object[] edits=canvas.Apply(args.Str("label"),ops);
                    bool modified=session.Observe(session.Fingerprint(new Canvas(app,session.Doc)));
                    if (!modified) session.Revision++;
                    session.Undo=modified && ops.Any(o=>!new[]{"shape.select","page.activate","layer.activate"}.Contains(o.Str("op")));
                    return new {session_id=id,revision=session.Revision,results=edits};
                case "undo_last_edit": case "redo_last_edit":
                    bool undo=tool=="undo_last_edit";
                    if (!(undo?session.Undo:session.Redo)) throw new InvalidOperationException("No verified edit to undo or redo.");
                    InvalidateOthers(session);
                    if (undo) doc.Undo(1); else doc.Redo(1);
                    if (!session.Observe(session.Fingerprint(new Canvas(app,session.Doc)))) session.Revision++;
                    session.Undo=!undo; session.Redo=undo;
                    return new {revision=session.Revision};
                case "close_saved_document":
                    string requested=Files.Input(args.Str("path"),".cdr");
                    if (session.Pending!=null || session.Revision!=args.Int("expected_revision") || doc.Dirty ||
                        !String.Equals(Full(doc),requested,StringComparison.OrdinalIgnoreCase))
                        throw new InvalidOperationException("Path, state, or revision changed. Leave this document open.");
                    foreach (var pair in sessions.Where(p=>Object.ReferenceEquals(p.Value.Doc,session.Doc)).ToArray())
                    {
                        pair.Value.Release();
                        sessions.Remove(pair.Key);
                    }
                    doc.Close();
                    return new {closed=requested};
                case "export_document": return Picture.Export(doc,args,false);
                case "save_current_document":
                    string existing=Files.Output(Full(doc),".cdr",true);
                    doc.Save();
                    session.Stamp=session.Fingerprint(canvas);
                    if (session.Pending!=null) session.ResumeStamp=session.Stamp;
                    return Files.Verify(existing);
                case "save_document_as":
                    string path=Files.Output(args.Str("destination_path"),".cdr",args.Flag("overwrite"));
                    if (Documents().Any(d=>!Object.ReferenceEquals(d,session.Doc) && String.Equals(Full(d),path,StringComparison.OrdinalIgnoreCase)))
                        throw new IOException("This destination belongs to another open document.");
                    dynamic options=app.CreateStructSaveAsOptions();
                    options.Overwrite=args.Flag("overwrite");
                    options.Filter=1795;
                    if (args.ContainsKey("major")) options.Version=args.Int("major",null,17,Connected);
                    if (!args.Flag("overwrite") && File.Exists(path)) throw new IOException("Destination exists.");
                    doc.SaveAs(path,options);
                    if (!String.Equals(Full(doc),path,StringComparison.OrdinalIgnoreCase))
                        throw new IOException("Unexpected Save As path. Verify the open document before continuing.");
                    session.Stamp=session.Fingerprint(new Canvas(app,session.Doc));
                    if (session.Pending!=null) session.ResumeStamp=session.Stamp;
                    return Files.Verify(path);
                default: throw new ArgumentException("Unknown tool.");
            }
        }
    }
}

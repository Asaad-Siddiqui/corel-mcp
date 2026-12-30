using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Windows.Threading;
using Map = System.Collections.Generic.Dictionary<string,object>;

namespace CorelMcp
{
    sealed class Host
    {
        public readonly Corel Editor=new Corel();
        readonly Dispatcher dispatcher;
        public volatile bool Paused;
        public Action<string> Activity=delegate {};
        public Host()
        {
            Dispatcher owner=null;
            using (var ready=new ManualResetEvent(false))
            {
                var thread=new Thread(delegate() {
                    owner=Dispatcher.CurrentDispatcher;
                    ready.Set();
                    Dispatcher.Run();
                });
                thread.IsBackground=true;
                thread.SetApartmentState(ApartmentState.STA);
                thread.Start();
                ready.WaitOne();
            }
            dispatcher=owner;
        }
        public object Invoke(string name,Map args,bool local=false)
        {
            var tool=Catalog.Tools.SingleOrDefault(t=>t.Name==name);
            if (tool==null) throw new ArgumentException("Unknown tool.");
            tool.Check(args);
            return dispatcher.Invoke(new Func<object>(delegate {
                if (!local && Paused) throw new InvalidOperationException("MCP is paused in the desktop app.");
                try
                {
                    var result=Editor.Call(name,args);
                    Activity(name);
                    return result;
                }
                catch { Activity(name+" failed"); throw; }
            }));
        }
        public void Prefer(int major)
        {
            dispatcher.BeginInvoke(new Action(()=>Editor.Preferred=major));
        }
    }

    sealed class Protocol
    {
        readonly Host host;
        bool initialized;
        public Protocol(Host service) { host=service; }

        static string Error(object id,int code,string message)
        {
            return Json.Encode(new {jsonrpc="2.0",id,error=new {code,message}});
        }
        static object Content(object value,bool isError)
        {
            var pic=value as Picture;
            var data=pic==null?value:pic.Info;
            var content=new List<object> {new {type="text",text=data as string ?? Json.Encode(data)}};
            if (pic!=null) content.Add(new {type="image",data=pic.Data,mimeType="image/png"});
            return new {content,isError};
        }
        public string Reply(string line)
        {
            Map req;
            try { req=Json.Parse(line); }
            catch { return Error(null,-32700,"Invalid JSON"); }
            object id=req.Get("id");
            if (!Equals(req.Get("jsonrpc"),"2.0") || !(req.Get("method") is string))
                return Error(id,-32600,"Invalid Request");
            string method=req.Str("method","");
            if (id==null) return "";
            if (!initialized && method!="initialize" && method!="ping") return Error(id,-32002,"Initialize first");
            try
            {
                var args=(req.Get("params")??new Map()).MapValue();
                object result;
                switch (method)
                {
                    case "initialize":
                        string v=args.Str("protocolVersion");
                        if (!new[]{"2024-11-05","2025-03-26","2025-06-18","2025-11-25"}.Contains(v)) v="2025-11-25";
                        result=new {protocolVersion=v,capabilities=new {tools=new {listChanged=false},resources=new {listChanged=false,subscribe=false},prompts=new {listChanged=false}},
                            serverInfo=new {name="corel-mcp",version="1.0.0-preview.3"},
                            instructions=Guide.Instructions+"\n\n"+Guide.Read("overview")};
                        initialized=true;
                        break;
                    case "ping": result=new Map(); break;
                    case "resources/list": result=Guide.Resources(); break;
                    case "resources/templates/list": result=new {resourceTemplates=new object[0]}; break;
                    case "resources/read": result=Guide.Resource(args.Str("uri")); break;
                    case "prompts/list": result=new {prompts=new[]{new {name="coreldraw-design",description="Design and proof editable CorelDRAW artwork",arguments=new object[0]}}}; break;
                    case "prompts/get":
                        if (args.Str("name")!="coreldraw-design") return Error(id,-32602,"Unknown prompt");
                        result=new {messages=new[]{new {role="user",content=new {type="text",text=Guide.Read("overview")}}}};
                        break;
                    case "tools/list": result=new {tools=Catalog.Tools.Select(t=>t.Schema()).ToArray()}; break;
                    case "tools/call":
                        string name=args.Str("name");
                        if (!Catalog.Tools.Any(t=>t.Name==name)) return Error(id,-32602,"Unknown tool");
                        try { result=Content(host.Invoke(name,(args.Get("arguments")??new Map()).MapValue()),false); }
                        catch (Exception ex)
                        {
                            while (ex is System.Reflection.TargetInvocationException && ex.InnerException!=null) ex=ex.InnerException;
                            result=Content(new {error=ex.Message},true);
                        }
                        break;
                    default: return Error(id,-32601,"Method not found");
                }
                return Json.Encode(new {jsonrpc="2.0",id,result});
            }
            catch (Exception ex) { return Error(id,-32602,ex.Message); }
        }
    }
}

using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Collections.Generic;

namespace CorelMcp
{
    static class Guide
    {
        public const string BaseUri="corel://design/";
        public const string Instructions="Use Corel MCP for editable CorelDRAW work. Read design_guide once (topic overview), then only the relevant topic: workflow, direction, reconstruction, type, revision, pages, formats or proof. Start Corel work with corel_status. For original work without a reference ask whether to use supplied, web or brief-only direction before searching. Use list_fonts with source=corel after connection. Apply text.set_style and inspect the actual family and overflow. Obtain permission before downloads. Use native shapes, fountain stops and editable type. Inspect before edits. Verify actual page previews. Never replay a timed-out mutation without checking.";
        public static readonly string[] Topics={"overview","workflow","direction","reconstruction","type","revision","pages","formats","proof"};
        public static string Read(string topic)
        {
            if (!Topics.Contains(topic)) throw new ArgumentException("Available topics: "+String.Join(", ",Topics));
            using (var reader=new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("guide."+topic)))
                return reader.ReadToEnd();
        }
        public static object Resources()
        {
            return new {resources=Topics.Select(t=>new {name="CorelDRAW "+t,uri=BaseUri+t,mimeType="text/markdown"}).ToArray()};
        }
        public static object Resource(string uri)
        {
            if (!uri.StartsWith(BaseUri,StringComparison.Ordinal)) throw new ArgumentException("Unknown guide resource.");
            return new {contents=new[]{new {uri,mimeType="text/markdown",text=Read(uri.Substring(BaseUri.Length))}}};
        }
    }
}

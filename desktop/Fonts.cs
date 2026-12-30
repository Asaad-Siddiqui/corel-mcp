using System;
using System.Collections.Generic;
using System.Drawing.Text;
using System.Linq;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using Map = System.Collections.Generic.Dictionary<string,object>;

namespace CorelMcp
{
    static class Fonts
    {
        // Corel's automation catalogue can differ from Windows GDI+ (Font Manager,
        // family aliases and named weights). Read it on the application's STA.
        public static string[] Corel(object application)
        {
            dynamic list=((dynamic)application).FontList;
            var names=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            int count=list.Count;
            if (count==0) return new string[0];
            if (count<0 || count>100000) throw new InvalidOperationException("Invalid CorelDRAW font count.");
            var values=new object[count];
            bool read=false;
            try
            {
                // Invoke DISPID_NEWENUM and unwrap the framework adapter. Next(count)
                // crosses the process boundary once for the entire font list.
                object collection=list;
                object enumerator=collection.GetType().InvokeMember("[DISPID=-4]",
                    System.Reflection.BindingFlags.GetProperty,null,collection,null);
                var adapter=enumerator as ICustomAdapter;
                var iterator=(IEnumVARIANT)(adapter==null?enumerator:adapter.GetUnderlyingObject());
                IntPtr fetched=Marshal.AllocCoTaskMem(sizeof(int));
                try { read=iterator.Next(count,values,fetched)==0 && Marshal.ReadInt32(fetched)==count; }
                finally { Marshal.FreeCoTaskMem(fetched); }
            }
            catch (COMException) { }
            catch (InvalidCastException) { }
            catch (MissingMethodException) { }
            catch (System.Reflection.TargetInvocationException) { }
            if (!read) for (int i=0;i<count;i++) values[i]=list[i+1];
            foreach (string name in values)
                if (!String.IsNullOrWhiteSpace(name)) names.Add(name);
            return names.ToArray();
        }

        public static object Search(object application,Map args)
        {
            string query=args.Str("query","");
            string[] families;
            if (application!=null) families=Corel(application);
            else using (var installed=new InstalledFontCollection())
                families=installed.Families.Select(f=>f.Name).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
            var matches=families.Where(n=>n.IndexOf(query,StringComparison.OrdinalIgnoreCase)>=0)
                .OrderBy(n=>n,StringComparer.OrdinalIgnoreCase).ToArray();
            int offset=args.Int("offset",0),limit=args.Int("limit",Int32.MaxValue,1);
            var fonts=matches.Skip(offset).Take(limit).ToArray();
            return new {source=application==null?"windows":"corel",fonts,total=matches.Length,offset,
                truncated=(long)offset+fonts.Length<matches.Length};
        }

        public static void Check(object application,IEnumerable<Map> ops)
        {
            var requested=ops.Where(op=>op.ContainsKey("font_family")).Select(op=>op.Str("font_family"))
                .Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
            if (requested.Length==0) return;
            var missing=requested.Except(Corel(application),StringComparer.OrdinalIgnoreCase).ToArray();
            if (missing.Length!=0)
                throw new ArgumentException("Unavailable in CorelDRAW: "+String.Join(", ",missing)+
                    ". Use list_fonts with source=corel and choose an available family.");
        }
    }
}

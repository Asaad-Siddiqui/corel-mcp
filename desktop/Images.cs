using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using Map = System.Collections.Generic.Dictionary<string,object>;

namespace CorelMcp
{
    sealed class Picture
    {
        public object Info;
        public string Data;
        public static Picture Reference(Map args)
        {
            string path=Files.Input(args.Str("path"),".png .jpeg .jpg");
            if (new FileInfo(path).Length>64000000) throw new ArgumentException("Reference exceeds 64 MB.");
            int width=args.Int("width_px",1200,64,2048);
            using (var source=Image.FromFile(path))
            {
                if ((long)source.Width*source.Height>64000000) throw new ArgumentException("Reference exceeds 64 megapixels.");
                double scale=Math.Min(1.0, Math.Min((double)width/source.Width,2048.0/source.Height));
                using (var image=new Bitmap(Math.Max(1,(int)(source.Width*scale)),Math.Max(1,(int)(source.Height*scale))))
                using (var stream=new MemoryStream())
                {
                    using (var g=Graphics.FromImage(image))
                    {
                        g.InterpolationMode=InterpolationMode.HighQualityBicubic;
                        g.DrawImage(source,0,0,image.Width,image.Height);
                    }
                    var bins=new Dictionary<int,int[]>();
                    int step=Math.Max(1,Math.Max(image.Width,image.Height)/200);
                    for (int y=0;y<image.Height;y+=step)
                        for (int x=0;x<image.Width;x+=step)
                        {
                            Color c=image.GetPixel(x,y);
                            if (c.A<100) continue;
                            int key=c.ToArgb()&0xf0f0f0;
                            if (!bins.ContainsKey(key)) bins[key]=new int[4];
                            var bin=bins[key];
                            bin[0]++; bin[1]+=c.R; bin[2]+=c.G; bin[3]+=c.B;
                        }
                    var palette=bins.Values.OrderByDescending(b=>b[0]).Take(10)
                        .Select(b=>String.Format("#{0:X2}{1:X2}{2:X2}",b[1]/b[0],b[2]/b[0],b[3]/b[0])).ToArray();
                    image.Save(stream,ImageFormat.Png);
                    return new Picture {Info=new {width=source.Width,height=source.Height,palette},Data=Convert.ToBase64String(stream.ToArray())};
                }
            }
        }
        public static object Export(dynamic doc,Map args,bool preview)
        {
            var filters=new Dictionary<string,int> {{"png",802},{"jpeg",774},{"jpg",774},{"svg",1345},{"ai",1305},{"eps",1289},{"dxf",1296},{"pdf",1333}};
            string fmt=preview?"png":args.Str("format").ToLowerInvariant();
            if (!filters.ContainsKey(fmt)) throw new ArgumentException("Unknown format.");
            bool temporary=preview && !args.ContainsKey("destination_path");
            string path=temporary ? Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString("N")+".png") :
                Files.Output(args.Str("destination_path"),filters[fmt]==774?".jpg .jpeg":"."+fmt,args.Flag("overwrite"));
            try
            {
                if (fmt=="pdf") doc.PublishToPDF(path);
                else if (fmt=="png" || fmt=="jpeg" || fmt=="jpg")
                {
                    int dpi=args.Int("dpi",150,10,1200);
                    double w=doc.FromUnits(doc.ActivePage.SizeWidth,3), h=doc.FromUnits(doc.ActivePage.SizeHeight,3);
                    double width=preview?args.Int("width_px",1000,64,2048):w*dpi/25.4, height=width*h/w;
                    if (preview && height>2048) { width*=2048/height; height=2048; }
                    if (width*height>64000000 || Math.Max(width,height)>30000) throw new ArgumentException("Reduce DPI. Maximum 64 megapixels, 30000 px per edge.");
                    dynamic filter=doc.ExportBitmap(path,filters[fmt],1,4,Math.Max(1,(int)Math.Round(width)),Math.Max(1,(int)Math.Round(height)),dpi,dpi,1,false,false,true,false,0,doc.Application.CreateStructPaletteOptions(),doc.ActivePage.BoundingBox);
                    filter.Finish();
                }
                else {
                    dynamic options=doc.Application.CreateStructExportOptions();
                    options.Overwrite=args.Flag("overwrite");
                    doc.Export(path,filters[fmt],1,options,doc.Application.CreateStructPaletteOptions());
                }
                object info=Files.Verify(path);
                if (!preview) return info;
                byte[] data=File.ReadAllBytes(path);
                return new Picture {Info=new {path=temporary?null:path,bytes=data.Length},Data=Convert.ToBase64String(data)};
            }
            finally { if (temporary && File.Exists(path)) File.Delete(path); }
        }
    }
}

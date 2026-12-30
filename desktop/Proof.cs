using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using Map = System.Collections.Generic.Dictionary<string,object>;

namespace CorelMcp
{
    static class Proof
    {
        static Picture Result(Bitmap bitmap,object info)
        {
            using (var stream=new MemoryStream())
            {
                bitmap.Save(stream,ImageFormat.Png);
                return new Picture {Info=info,Data=Convert.ToBase64String(stream.ToArray())};
            }
        }

        public static Picture Fonts(Map args)
        {
            var families=args.List("families");
            string text=args.Str("text");
            if (families.Length<1 || families.Length>8 || text.Length>80 || text.IndexOfAny(new[]{'\r','\n'})>=0)
                throw new ArgumentException("Use 1–8 installed families and one line of at most 80 characters.");
            var style=(args.Flag("bold")?FontStyle.Bold:FontStyle.Regular)|(args.Flag("italic")?FontStyle.Italic:FontStyle.Regular);
            using (var fonts=new InstalledFontCollection())
            using (var bitmap=new Bitmap(1240,families.Length*130))
            using (var g=Graphics.FromImage(bitmap))
            using (var label=new Font("Segoe UI",17,GraphicsUnit.Pixel))
            {
                g.Clear(Color.White);
                g.TextRenderingHint=TextRenderingHint.AntiAliasGridFit;
                var metrics=new List<object>();
                for (int i=0;i<families.Length;i++)
                {
                    var name=families[i] as string;
                    var family=fonts.Families.FirstOrDefault(f=>String.Equals(f.Name,name,StringComparison.OrdinalIgnoreCase));
                    if (family==null || !family.IsStyleAvailable(style))
                        throw new ArgumentException("Missing family or requested style: "+name+". Check list_fonts with source=windows. Corel-only fonts require a Corel render.");
                    using (var font=new Font(family,66,style,GraphicsUnit.Pixel))
                    {
                        int y=130*i;
                        SizeF size=g.MeasureString(text,font,Int32.MaxValue,StringFormat.GenericTypographic);
                        metrics.Add(new {family=family.Name,width_at_66px=size.Width,height_at_66px=size.Height});
                        g.DrawString(family.Name,label,Brushes.SlateGray,15,y+4);
                        var state=g.Save();
                        g.TranslateTransform(15,y+29);
                        float factor=Math.Min(1f,Math.Min(1200f/Math.Max(1,size.Width),92f/Math.Max(1,size.Height)));
                        g.ScaleTransform(factor,factor);
                        g.DrawString(text,font,Brushes.Black,0,0,StringFormat.GenericTypographic);
                        g.Restore(state);
                        g.DrawLine(Pens.Gainsboro,0,y+129,1240,y+129);
                    }
                }
                return Result(bitmap,new {metrics,note="Windows sample, scaled to fit. Confirm glyphs and line breaks in CorelDRAW."});
            }
        }

        static Bitmap Load(string path,int width,int height)
        {
            using (var original=Image.FromFile(Files.Input(path,".png .jpeg .jpg")))
            {
                if ((long)original.Width*original.Height>64000000) throw new ArgumentException("Image exceeds 64 megapixels.");
                if (height==0)
                {
                    double scale=Math.Min(1.0,(double)width/Math.Max(original.Width,original.Height));
                    width=Math.Max(1,(int)Math.Round(original.Width*scale));
                    height=Math.Max(1,(int)Math.Round(original.Height*scale));
                }
                else if (Math.Abs((double)original.Width*height/(original.Height*width)-1)>.012)
                    throw new ArgumentException("Crops have different aspect ratios. Align and crop before comparing.");
                var image=new Bitmap(width,height,PixelFormat.Format24bppRgb);
                using (var g=Graphics.FromImage(image))
                {
                    g.Clear(Color.White);
                    g.InterpolationMode=InterpolationMode.HighQualityBicubic;
                    g.DrawImage(original,new Rectangle(0,0,width,height),0,0,original.Width,original.Height,GraphicsUnit.Pixel);
                }
                return image;
            }
        }

        // Compare visible pixels in memory. Report the strongest local mismatch
        // as well as the average so a tiny logo on white cannot hide in the mean.
        public static Picture Compare(Map args)
        {
            using (var source=Load(args.Str("reference_path"),args.Int("max_edge",1200,128,2048),0))
            using (var proof=Load(args.Str("proof_path"),source.Width,source.Height))
            {
                int w=source.Width,h=source.Height;
                var rect=new Rectangle(0,0,w,h);
                var a=source.LockBits(rect,ImageLockMode.ReadWrite,source.PixelFormat);
                var b=proof.LockBits(rect,ImageLockMode.ReadOnly,proof.PixelFormat);
                long sum=0,changed=0;
                var heat=new long[64];
                var counts=new int[64];
                try
                {
                    var p=new byte[3*w]; var q=new byte[3*w];
                    for (int y=0;y<h;y++)
                    {
                        System.Runtime.InteropServices.Marshal.Copy(a.Scan0+a.Stride*y,p,0,p.Length);
                        System.Runtime.InteropServices.Marshal.Copy(b.Scan0+b.Stride*y,q,0,q.Length);
                        for (int x=0;x<w;x++)
                        {
                            int i=x*3,tile=y*8/h*8+x*8/w;
                            int delta=Math.Abs(p[i]-q[i])+Math.Abs(p[i+1]-q[i+1])+Math.Abs(p[i+2]-q[i+2]);
                            sum+=delta; heat[tile]+=delta; counts[tile]++;
                            if (delta>48) changed++;
                            p[i]=(byte)Math.Max(0,24-delta/3);
                            p[i+1]=(byte)Math.Min(235,delta/3+8);
                            p[i+2]=(byte)Math.Min(255,delta+9);
                        }
                        System.Runtime.InteropServices.Marshal.Copy(p,0,a.Scan0+a.Stride*y,p.Length);
                    }
                }
                finally { source.UnlockBits(a); proof.UnlockBits(b); }
                int k=Enumerable.Range(0,64).OrderByDescending(t=>(double)heat[t]/Math.Max(1,counts[t])).First();
                return Result(source,new {width=w,height=h,mean_absolute_rgb_error=Math.Round((double)sum/(w*h*3),3),
                    pixels_over_mean_delta_16=changed,worst_tile=sum==0?null:new {row=k/8+1,column=k%8+1},
                    note="8 by 8 grid from top left. Bright pixels differ. Composited on white. Inspect copy, curves and fine details separately."});
            }
        }
    }
}

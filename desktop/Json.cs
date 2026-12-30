using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Globalization;
using System.Web.Script.Serialization;
using Map = System.Collections.Generic.Dictionary<string,object>;

namespace CorelMcp
{
    static class Json
    {
        public static readonly CultureInfo Inv = CultureInfo.InvariantCulture;
        public static string Encode(object value)
        {
            return new JavaScriptSerializer { MaxJsonLength = 16000000, RecursionLimit = 64 }.Serialize(value);
        }

        public static Map Parse(string json)
        {
            if (json.Length > 8000000) throw new ArgumentException("Request exceeds 8 million characters.");
            return new JavaScriptSerializer { MaxJsonLength = 8000000, RecursionLimit = 64 }
                .DeserializeObject(json).MapValue();
        }

        public static Map MapValue(this object value)
        {
            var map = value as Map;
            if (map == null) throw new ArgumentException("Expected a JSON object.");
            return map;
        }
        public static object Get(this Map map, string key)
        {
            object value;
            return map.TryGetValue(key, out value) ? value : null;
        }
        public static string Str(this Map map, string key, string fallback = null)
        {
            var value = map.Get(key);
            if (value == null && fallback != null) return fallback;
            if (!(value is string) || (fallback == null && String.IsNullOrWhiteSpace((string)value)))
                throw new ArgumentException("Expected a string for " + key);
            return (string)value;
        }
        public static bool Flag(this Map map, string key, bool fallback = false)
        {
            var value = map.Get(key);
            if (value == null) return fallback;
            if (!(value is bool)) throw new ArgumentException("Expected a boolean for " + key);
            return (bool)value;
        }
        public static double Number(object value, string key, double min = -100000, double max = 100000)
        {
            if (!(value is double || value is int || value is decimal || value is long))
                throw new ArgumentException("Expected a number for " + key);
            double n = Convert.ToDouble(value, Inv);
            if (!(n >= min && n <= max)) throw new ArgumentException(key + " outside allowed range " + min + " to " + max);
            return n;
        }
        public static double Num(this Map map, string key, double? fallback = null, double min = -100000, double max = 100000)
        {
            return Number(map.Get(key) ?? (object)fallback, key, min, max);
        }
        public static int Int(this Map map, string key, int? fallback = null, int min = 0, int max = Int32.MaxValue)
        {
            double n = map.Num(key, fallback, min, max);
            if (n != Math.Truncate(n)) throw new ArgumentException("Expected an integer for " + key);
            return (int)n;
        }
        public static object[] List(this Map map, string key)
        {
            return ArrayValue(map.Get(key), key);
        }
        public static object[] ArrayValue(object value, string key)
        {
            var result = value as object[];
            if (result == null) throw new ArgumentException("Expected an array for " + key);
            return result;
        }
    }

    static class Files
    {
        public static string Local(string name, string extensions)
        {
            if (name.Length < 4 || !Char.IsLetter(name[0]) || name[1] != ':' ||
                (name[2] != '\\' && name[2] != '/') || name.IndexOf(':', 2) >= 0)
                throw new ArgumentException("Use an absolute path on a local drive.");
            string path = Path.GetFullPath(name);
            if (!extensions.Split(' ').Contains(Path.GetExtension(path).ToLowerInvariant()))
                throw new ArgumentException("Expected extension " + extensions);
            var drive = new DriveInfo(Path.GetPathRoot(path));
            if (drive.DriveType != DriveType.Fixed && drive.DriveType != DriveType.Removable)
                throw new ArgumentException("Local drives only.");
            for (var d = Directory.GetParent(path); d != null; d = d.Parent)
                if (!d.Exists || (d.Attributes & FileAttributes.ReparsePoint) != 0)
                    throw new ArgumentException("Use an existing local folder without junctions.");
            if (File.Exists(path) && (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                throw new ArgumentException("File links are not supported.");
            return path;
        }

        public static string Input(string path, string ext)
        {
            path = Local(path, ext);
            if (!File.Exists(path)) throw new FileNotFoundException("Input file not found.", path);
            return path;
        }

        public static string Output(string path, string ext, bool overwrite)
        {
            path = Local(path, ext);
            string root = Environment.GetEnvironmentVariable("COREL_OUTPUT_ROOT");
            if (!String.IsNullOrWhiteSpace(root) &&
                !path.StartsWith(Path.GetFullPath(root).TrimEnd('\\') + "\\", StringComparison.OrdinalIgnoreCase))
                throw new ArgumentException("Destination is outside COREL_OUTPUT_ROOT.");
            if (!overwrite && File.Exists(path)) throw new IOException("Destination exists. Request overwrite only with permission.");
            return path;
        }

        public static object Verify(string path)
        {
            var file = new FileInfo(path);
            if (!file.Exists || file.Length == 0) throw new IOException("CorelDRAW did not write a non-empty file.");
            return new { path, bytes = file.Length };
        }
    }
}

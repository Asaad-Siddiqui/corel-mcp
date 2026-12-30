using System;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Reflection;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Text;
using System.Threading;
using System.Windows;

[assembly: AssemblyTitle("Corel MCP")]
[assembly: AssemblyCopyright("Copyright 2026 Asaad-Siddiqui")]
[assembly: AssemblyCompany("Asaad-Siddiqui")]
[assembly: AssemblyProduct("Corel MCP")]

namespace CorelMcp
{
    static class Program
    {
        static readonly Encoding Utf8=new UTF8Encoding(false);
        static readonly SecurityIdentifier Owner=WindowsIdentity.GetCurrent().User;
        static readonly string Key="CorelMcp.3."+Owner.Value+"."+Process.GetCurrentProcess().SessionId;
        public static readonly string Version=Assembly.GetExecutingAssembly()
            .GetCustomAttribute<AssemblyInformationalVersionAttribute>().InformationalVersion;
        public static readonly string Exe=Assembly.GetExecutingAssembly().Location;

        static void Serve(Stream input,Stream output,Func<string,string> reply,bool relay=false)
        {
            var reader=new StreamReader(input,Utf8);
            var writer=new StreamWriter(output,Utf8){AutoFlush=true,NewLine="\n"};
            string line;
            while ((line=reader.ReadLine())!=null)
            {
                if (line.Length>8000000) throw new IOException("Request too large.");
                string message=reply(line);
                if (message==null) break;
                if (relay || message.Length!=0) writer.WriteLine(message);
            }
        }
        public static void Listen(Host host)
        {
            var security=new PipeSecurity();
            security.SetAccessRuleProtection(true,false);
            security.AddAccessRule(new PipeAccessRule(new SecurityIdentifier(WellKnownSidType.NetworkSid,null),PipeAccessRights.FullControl,AccessControlType.Deny));
            security.AddAccessRule(new PipeAccessRule(Owner,PipeAccessRights.FullControl,AccessControlType.Allow));
            var listener=new Thread(delegate() {
                while (true)
                {
                    try
                    {
                        var pipe=new NamedPipeServerStream(Key,PipeDirection.InOut,16,PipeTransmissionMode.Byte,PipeOptions.None,0,0,security);
                        pipe.WaitForConnection();
                        ThreadPool.QueueUserWorkItem(delegate {
                            using (pipe)
                            {
                                host.Activity("+");
                                try { Serve(pipe,pipe,new Protocol(host).Reply,true); }
                                catch (IOException) { }
                                catch (ObjectDisposedException) { }
                                finally { host.Activity("-"); }
                            }
                        });
                    }
                    catch(IOException) { Thread.Sleep(500); }
                }
            });
            listener.IsBackground=true;
            listener.Start();
        }
        [DllImport("kernel32.dll",SetLastError=true)]
        static extern bool PeekNamedPipe(SafePipeHandle pipe,IntPtr buffer,uint length,IntPtr read,IntPtr available,IntPtr remaining);

        // Retire an idle relay when the desktop exits. Let the client establish
        // a fresh session instead of losing the next request on a broken pipe.
        static void Relay()
        {
            using (var pipe=new NamedPipeClientStream(".",Key,PipeDirection.InOut,PipeOptions.None,TokenImpersonationLevel.Identification))
            {
                try { pipe.Connect(300); }
                catch (TimeoutException)
                {
                    Process.Start(new ProcessStartInfo(Exe){UseShellExecute=true});
                    pipe.Connect(12000);
                }
                var input=new StreamReader(pipe,Utf8);
                var output=new StreamWriter(pipe,Utf8){AutoFlush=true,NewLine="\n"};
                var stdin=new StreamReader(Console.OpenStandardInput(),Utf8);
                var stdout=new StreamWriter(Console.OpenStandardOutput(),Utf8){AutoFlush=true,NewLine="\n"};
                while(true)
                {
                    var pending=stdin.ReadLineAsync();
                    while(!pending.Wait(1500))
                        if (!PeekNamedPipe(pipe.SafePipeHandle,IntPtr.Zero,0,IntPtr.Zero,IntPtr.Zero,IntPtr.Zero)) return;
                    string line=pending.Result;
                    if (line==null || line.Length>8000000) return;
                    output.WriteLine(line);
                    string answer=input.ReadLine();
                    if (answer==null) return;
                    if (answer.Length>0) stdout.WriteLine(answer);
                }
            }
        }
        [STAThread]
        public static int Main(string[] args)
        {
            try
            {
                if (args.Length==1 && args[0]=="--stdio") { Relay(); return 0; }
                if (args.Length==1 && args[0]=="--direct")
                {
                    Serve(Console.OpenStandardInput(),Console.OpenStandardOutput(),new Protocol(new Host()).Reply);
                    return 0;
                }
                if (args.Length!=0) return 2;
                bool first;
                using (var mutex=new Mutex(true,@"Local\"+Key,out first))
                {
                    if (!first) return 0;
                    var application=new Application();
                    var host=new Host();
                    var window=new Desk(host);
                    Listen(host);
                    return application.Run(window);
                }
            }
            catch(Exception ex)
            {
                if (args.Length==0) MessageBox.Show(ex.Message,"Corel MCP",MessageBoxButton.OK,MessageBoxImage.Error);
                else Console.Error.WriteLine(ex.Message);
                return 1;
            }
        }
    }
}

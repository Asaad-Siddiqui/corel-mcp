using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Media;
using Microsoft.Win32;
using Map = System.Collections.Generic.Dictionary<string,object>;

namespace CorelMcp
{
    sealed class Desk : Window
    {
        readonly Host host;
        readonly Grid root;
        readonly ComboBox versions,client;
        readonly Button open,build,pause,refresh;
        readonly TextBlock connection,log;
        int[] choices;
        int clients;
        bool loading;
        T Part<T>(string name) where T:class { return (T)root.FindName(name); }

        public Desk(Host service)
        {
            host=service;
            Title="Corel MCP";
            WindowStartupLocation=WindowStartupLocation.CenterScreen;
            Width=690; Height=Math.Min(680,SystemParameters.WorkArea.Height);
            MinWidth=620; MinHeight=Math.Min(586,Height);
            UseLayoutRounding=true;
            TextOptions.SetTextFormattingMode(this,TextFormattingMode.Display);
            using (var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("Desk.xaml"))
                Content=root=(Grid)XamlReader.Load(stream);
            Part<TextBlock>("BuildVersion").Text=Program.Version.Replace(".0-preview."," preview ");
            versions=Part<ComboBox>("Version"); client=Part<ComboBox>("Client");
            open=Part<Button>("Open"); build=Part<Button>("Build"); pause=Part<Button>("Pause"); refresh=Part<Button>("Refresh");
            connection=Part<TextBlock>("Connection"); log=Part<TextBlock>("Log");
            host.Activity=message=>Dispatcher.BeginInvoke(new Action(()=>Activity(message)));
            client.SelectionChanged+=(s,e)=>Config();
            client.SelectedIndex=0;
            Part<Button>("Guide").Click+=(s,e)=>ShowGuide();
            Part<Button>("Copy").Click+=(s,e)=>{
                try { Clipboard.SetText(Part<TextBox>("Code").Text); Activity("Copied connection settings"); }
                catch (Exception err) { Activity(err.Message); }
            };
            pause.Click+=(s,e)=>{
                host.Paused=!host.Paused;
                pause.Content=host.Paused?"Resume server":"Pause server";
                Part<TextBlock>("State").Text=host.Paused?"Server paused":"Server online";
                Part<System.Windows.Shapes.Ellipse>("Dot").Fill=host.Paused?Brushes.DarkOrange:Brushes.SeaGreen;
                Activity(host.Paused?"New AI calls are paused":"Accepting AI calls");
            };
            versions.SelectionChanged+=(s,e)=>{
                if (loading || versions.SelectedIndex<0) return;
                host.Prefer(choices[versions.SelectedIndex]);
                Run("corel_status",new Map());
            };
            refresh.Click+=(s,e)=>Scan();
            open.Click+=(s,e)=>Run("launch_coreldraw",new Map());
            build.Click+=(s,e)=>{
                var dialog=new OpenFileDialog {Title="Build an editable design",Filter="Corel MCP design (*.corel.json)|*.corel.json"};
                if (dialog.ShowDialog(this)==true) Run("build_design",new Map{{"path",dialog.FileName}});
            };
            Loaded+=(s,e)=>Scan();
        }

        void ShowGuide()
        {
            var panel=new DockPanel {Margin=new Thickness(20)};
            var topics=new ComboBox {ItemsSource=Guide.Topics,Height=34,Margin=new Thickness(0,0,0,12)};
            var body=new TextBox {IsReadOnly=true,TextWrapping=TextWrapping.Wrap,FontFamily=new FontFamily("Segoe UI"),
                FontSize=15,Padding=new Thickness(10),BorderThickness=new Thickness(0),VerticalScrollBarVisibility=ScrollBarVisibility.Auto};
            DockPanel.SetDock(topics,Dock.Top);
            panel.Children.Add(topics);
            panel.Children.Add(body);
            topics.SelectionChanged+=(s,e)=>{ body.Text=Guide.Read((string)topics.SelectedItem); body.ScrollToHome(); };
            topics.SelectedIndex=0;
            new Window {Title="CorelDRAW design guide · Included with MCP",Owner=this,Width=660,Height=620,
                WindowStartupLocation=WindowStartupLocation.CenterOwner,Content=panel}.Show();
        }

        void Scan()
        {
            loading=true;
            int selected=versions.SelectedIndex<0?0:choices[versions.SelectedIndex];
            choices=new[]{0}.Concat(Versions.Installed()).ToArray();
            versions.ItemsSource=choices.Select(i=>i==0 && choices.Length>1?"Auto  ·  "+Versions.Label(choices[1]):Versions.Label(i)).ToArray();
            versions.SelectedIndex=Math.Max(0,Array.IndexOf(choices,selected));
            host.Prefer(choices[versions.SelectedIndex]);
            loading=false;
            Run("corel_status",new Map());
        }

        void Config()
        {
            int i=client.SelectedIndex;
            string path=Json.Encode(Program.Exe);
            string key=i==3?"servers":"mcpServers";
            Part<TextBox>("Code").Text=i==4?
                "[mcp_servers.corel_desktop]\r\ncommand = "+path+"\r\nargs = [\"--stdio\"]":
                "{ \""+key+"\": {\r\n  \"corel-desktop\": {\r\n    \"command\": "+path+",\r\n    \"args\": [\"--stdio\"]\r\n  }\r\n}}";
            Part<TextBlock>("Hint").Text=new[]{
                "Merge this entry into your client’s MCP settings, then reconnect.",
                "Add the entry to claude_desktop_config.json, then restart Claude Desktop.",
                "Add the entry to .cursor/mcp.json, then enable it in Cursor.",
                "Add the entry to .vscode/mcp.json, then start the server in VS Code.",
                "Place this section after top-level settings in config.toml, then reconnect Codex."
            }[i];
        }

        async void Run(string tool,Map args)
        {
            refresh.IsEnabled=open.IsEnabled=build.IsEnabled=versions.IsEnabled=false;
            connection.Text=tool=="launch_coreldraw"?"Opening CorelDRAW…":tool=="build_design"?"Drawing…":"Checking…";
            try
            {
                await Task.Run(delegate {
                    object result=host.Invoke(tool,args,true);
                    if (tool=="build_design")
                    {
                        string id=Json.Parse(Json.Encode(result)).Str("session_id");
                        host.Invoke("detach_document",new Map{{"session_id",id}},true);
                    }
                });
                if (tool=="build_design") Activity("New editable document created. Save it in CorelDRAW.");
            }
            catch (Exception err)
            {
                string message=err.GetBaseException().Message;
                Activity(message);
                if (tool!="corel_status") MessageBox.Show(this,message,"Corel MCP",MessageBoxButton.OK,MessageBoxImage.Information);
            }
            finally
            {
                refresh.IsEnabled=versions.IsEnabled=true;
                open.IsEnabled=choices.Length>1;
                Update();
            }
        }
        void Update()
        {
            int major=host.Editor.Connected;
            connection.Text=major>0?"Connected  ·  v"+major:choices.Length>1?"Installed  ·  Not connected":"No installation detected";
            open.Content=major>0?"Reconnect":"Open CorelDRAW";
            build.IsEnabled=major>0 && refresh.IsEnabled;
        }

        void Activity(string message)
        {
            if (message=="+" || message=="-")
            {
                clients+=message=="+"?1:-1;
                Part<TextBlock>("Clients").Text="Local only   ·   "+(clients==0?"Waiting for an AI client":clients==1?"1 client connected":clients+" clients connected");
                message=message=="+"?"Client connected":"Client disconnected";
            }
            if (choices!=null && refresh.IsEnabled) Update();
            log.Text=DateTime.Now.ToString("HH:mm:ss")+"    "+message.Replace('_',' ');
            log.ToolTip=message;
        }
    }
}

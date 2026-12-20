using System;
using System.IO;
using System.Diagnostics;
using System.Drawing;
using System.Windows.Forms;
using System.Reflection;
using System.Runtime.InteropServices;
using System.ComponentModel;
[assembly: AssemblyTitle("Lyra Beta")]
[assembly: AssemblyProduct("Lyra")]
[assembly: AssemblyVersion("0.5.7.0")]

class Portable : Form {
    static bool Windows10(){
        int build;
        string raw=Convert.ToString(Microsoft.Win32.Registry.GetValue(@"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion","CurrentBuildNumber",""));
        return !Int32.TryParse(raw,out build)||build>=10240;
    }
    static readonly string home=AppDomain.CurrentDomain.BaseDirectory;
    static readonly string app=Path.Combine(home,"app");
    static readonly string desktop=Path.Combine(app,@"desktop\Lyra.Study.exe");
    static readonly string python=Path.Combine(home,@"runtime\python.exe");
    readonly Label title=new Label(), detail=new Label();
    readonly Button browser=new Button(), quit=new Button();
    readonly Timer timer=new Timer();
    readonly Stopwatch clock=new Stopwatch();
    Process service, window;
    string url;
    bool browserMode, loaded, closing, failed;
    static ProcessStartInfo Prepare(bool check) {
        if(!Environment.Is64BitOperatingSystem)throw new NotSupportedException("L01  需要 64 位 Windows 电脑。");
        foreach(var rel in new[]{@"app\app.py",@"app\ui.js",@"app\index.html",@"app\study.js",@"app\providers.py",
                                @"runtime\python.exe",@"runtime\python314.dll",@"runtime\python314.zip",@"runtime\python314._pth"}){
            if(!File.Exists(Path.Combine(home,rel)))throw new FileNotFoundException("L02  找不到 "+rel+"。\r\n请重新运行安装包，保留 app 和 runtime 文件夹，勿单独移动 Lyra.exe。");
        }
        string tmp=Directory.CreateDirectory(Path.Combine(home,"work","tmp")).FullName;
        Directory.CreateDirectory(Path.Combine(home,"data"));
        var p=new ProcessStartInfo(python,"-I -B -X utf8 app.py "+(check?"--check":"--managed"));
        p.WorkingDirectory=app;p.UseShellExecute=false;p.CreateNoWindow=true;
        p.RedirectStandardInput=p.RedirectStandardOutput=p.RedirectStandardError=!check;
        p.EnvironmentVariables["TEMP"]=p.EnvironmentVariables["TMP"]=tmp;
        p.EnvironmentVariables.Remove("PYTHONHOME");p.EnvironmentVariables.Remove("PYTHONPATH");
        return p;
    }
    Portable(bool useBrowser) {
        browserMode=useBrowser;
        Text="Lyra · 0.5.7";Font=new Font("Microsoft YaHei UI",10);AutoScaleMode=AutoScaleMode.Dpi;
        StartPosition=FormStartPosition.CenterScreen;ClientSize=new Size(535,244);
        FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=false;
        BackColor=Color.FromArgb(25,25,28);ForeColor=Color.WhiteSmoke;
        title.Bounds=new Rectangle(25,20,486,41);title.Font=new Font(Font.FontFamily,16,FontStyle.Bold);
        title.Text="正在启动 Lyra";
        detail.Bounds=new Rectangle(27,73,482,102);detail.ForeColor=Color.Gainsboro;
        detail.Text="正在检查程序文件与本机服务…";
        browser.Bounds=new Rectangle(25,183,194,38);browser.Text="用浏览器打开";browser.Enabled=false;
        quit.Bounds=new Rectangle(399,183,108,38);quit.Text="退出";
        foreach(Button b in new[]{browser,quit}){b.FlatStyle=FlatStyle.Flat;b.FlatAppearance.BorderColor=Color.DimGray;}
        Controls.AddRange(new Control[]{title,detail,browser,quit});
        quit.Click+=(s,e)=>Close();browser.Click+=(s,e)=>OpenBrowser();
        timer.Interval=300;timer.Tick+=(s,e)=>Tick();
        Shown+=(s,e)=>BeginInvoke(new Action(Start));
        FormClosing+=(s,e)=>{
            closing=true;timer.Stop();
            if(window!=null&&!window.HasExited)try{window.CloseMainWindow();}catch{}
            if(service!=null)try{service.StandardInput.Close();}catch{}
        };
    }
    void Report(string heading, string message, bool canBrowse) {
        title.Text=heading;detail.Text=message;browser.Enabled=canBrowse;
        if(!Visible){Show();Activate();}
    }
    void Start() {
        try{
            var info=Prepare(false);
            service=new Process{StartInfo=info};
            service.OutputDataReceived+=(s,e)=>{
                string line=e.Data;
                if(closing||line==null||(!line.StartsWith("LYRA_PORT ")&&line!="LYRA_PAGE"))return;
                try{BeginInvoke(new Action(()=>Signal(line)));}catch(InvalidOperationException){}
            };
            // Drain errors without persisting paths, keys or page data.
            service.ErrorDataReceived+=(s,e)=>{};
            service.Start();service.BeginOutputReadLine();service.BeginErrorReadLine();
            clock.Start();timer.Start();
        }catch(UnauthorizedAccessException){Report("没有写入权限","L03  请将完整文件夹解压到自己可写的位置，例如「文档」下的新文件夹。",false);}
        catch(FileNotFoundException ex){Report("程序文件不完整",ex.Message,false);}
        catch(NotSupportedException ex){Report("无法启动",ex.Message,false);}
        catch(Win32Exception ex){Report("启动本机服务失败","L04  Windows 错误 "+ex.NativeErrorCode+"。请检查系统提示与程序文件是否完整。",false);}
        catch(Exception ex){Report("启动失败","L05  "+ex.GetType().Name+"。请检查可写权限、磁盘空间及解压路径。",false);}
    }
    void Signal(string line) {
        if(closing||failed)return;
        if(line=="LYRA_PAGE"){
            loaded=true;
            // Wait for a visible main window as well as the UI acknowledgement.
            return;
        }
        int port;
        if(url!=null||!Int32.TryParse(line.Substring(10),out port)||port<1||port>65535)return;
        url="http://127.0.0.1:"+port+"/";
        if(browserMode){OpenBrowser();return;}
        title.Text="正在打开学习窗口";detail.Text="本机服务已就绪，正在加载桌面界面…";
        clock.Restart();
        try{
            if(!File.Exists(desktop))throw new FileNotFoundException();
            window=Process.Start(new ProcessStartInfo(desktop,url){WorkingDirectory=Path.GetDirectoryName(desktop),UseShellExecute=false});
        }catch(Exception ex){
            Report("桌面窗口无法启动","L11  "+ex.GetType().Name+"。请检查 app\\desktop 是否完整。可以先用浏览器打开。",true);
        }
    }
    void OpenBrowser(){
        if(url==null||failed)return;
        browserMode=true;browser.Text="重新打开浏览器";
        Report("Lyra 浏览器模式","请保留这个窗口，点「退出」会停止本机服务。网页课可在浏览器里用「跟随窗口」，也可打开本地视频。\r\n本机地址  "+url,true);
        try{Process.Start(new ProcessStartInfo(url){UseShellExecute=true});}
        catch{title.Text="请在浏览器中打开下方本机地址";}
    }
    bool HasWindow(){
        try{window.Refresh();return window.MainWindowHandle!=IntPtr.Zero;}
        catch(InvalidOperationException){return false;}
    }
    void Tick(){
        if(closing||failed)return;
        if(service.HasExited){
            failed=true;timer.Stop();
            Report("本机服务已停止","L06  退出码 0x"+service.ExitCode.ToString("X8")+"。请重新安装到新的可写文件夹。如果仍失败，请拍下此窗口。",false);
            return;
        }
        if(browserMode&&url!=null)return;
        if(window!=null&&window.HasExited){
            int code=window.ExitCode;window.Dispose();window=null;
            if(code==0&&loaded){Close();return;}
            string reason=code==12?"找不到 Microsoft Edge WebView2 运行时。":
                          code==13?"桌面窗口未能载入本机页面。":"请检查 WebView2 运行时和 app\\desktop 文件夹。";
            Report("桌面窗口未能打开","L12  退出码 0x"+code.ToString("X8")+"。"+reason+"\r\n本机服务正常，可以先用浏览器打开。",true);
        }else if(loaded&&window!=null&&Visible&&HasWindow()){
            Hide();
        }else if(Visible&&clock.Elapsed.TotalSeconds>12){
            if(url==null)detail.Text="L07  本机服务仍在启动。如果一直没有进展，请拍下此窗口。";
            else if(window!=null)Report("桌面窗口仍在加载","L13  等待时间较长，可以先用浏览器打开。",true);
        }
    }
    [STAThread] static int Main(string[] args){
        if(args.Length==1&&args[0]=="--check"){
            try{using(var p=Process.Start(Prepare(true))){p.WaitForExit();return p.ExitCode;}}catch{return 1;}
        }
        try{
            if(!Windows10()){
                MessageBox.Show("当前桌面包需要 Windows 10 或 11 x64。\r\nWindows 7、8 和 8.1 请在浏览器中打开 Lyra 网页版 HTML 文件。","Lyra · L00");
                return 1;
            }
            Application.EnableVisualStyles();
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
            Application.Run(new Portable(args.Length==1&&args[0]=="--browser"));
        }catch(Exception ex){
            MessageBox.Show("L08  启动失败 · "+ex.GetType().Name+"\r\n请拍下该提示，也可以改用 Lyra 网页版 HTML 文件。","Lyra");
            return 1;
        }
        return 0;
    }
}

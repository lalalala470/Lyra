using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Diagnostics;
using System.Windows.Forms;
using System.Drawing;
using System.Threading.Tasks;
[assembly: AssemblyTitle("Lyra 轻量安装")]
[assembly: AssemblyProduct("Lyra Beta")]
[assembly: AssemblyVersion("0.5.7.0")]
class LiteSetup:Form{
    TextBox target=new TextBox();
    Button browse=new Button(),install=new Button();
    Label hint=new Label();
    ProgressBar bar=new ProgressBar();
    bool busy;
    static string DefaultFolder(){
        string drive=Directory.Exists(@"D:\")?@"D:\":Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        return Path.Combine(drive,"Lyra-Beta");
    }
    LiteSetup(){
        Text="Lyra · 轻量版"; Font=new Font("Microsoft YaHei UI",10);
        AutoScaleMode=AutoScaleMode.Dpi; FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=false;
        StartPosition=FormStartPosition.CenterScreen;ClientSize=new Size(528,308);BackColor=Color.WhiteSmoke;
        var title=new Label{Text="安装 Lyra",AutoSize=true,Font=new Font(Font.FontFamily,18,FontStyle.Bold),Location=new Point(24,18)};
        var note=new Label{Text="适用于 Windows 10 / 11 x64   ·   Beta 0.5.7\r\n首次打开后可选本机模型或自己的 API。安装时不下载模型。",Bounds=new Rectangle(26,66,475,49)};
        target.Text=DefaultFolder();target.Bounds=new Rectangle(28,126,377,32);
        browse.Text="更改";browse.Bounds=new Rectangle(413,123,86,34);
        browse.Click+=(s,e)=>{using(var f=new FolderBrowserDialog()){f.Description="选择安装位置，将新建 Lyra-Beta 文件夹";if(f.ShowDialog()==DialogResult.OK)target.Text=Path.Combine(f.SelectedPath,"Lyra-Beta");}};
        hint.Text="请选择个人可写的位置，程序和学习资料保存在所选目录。";hint.Bounds=new Rectangle(26,168,480,49);
        bar.Bounds=new Rectangle(28,216,469,5);
        install.Text="安装并打开";install.Bounds=new Rectangle(358,241,141,42);
        install.Click+=async (s,e)=>{
           try{
              string path=Path.GetFullPath(target.Text.Trim());
              busy=true;target.Enabled=browse.Enabled=install.Enabled=false;
              hint.Text="正在解压程序文件…";
              var feed=new Progress<int>(v=>{if(!IsDisposed)bar.Value=v;}); await Task.Run(()=>Extract(path,feed));
              Process.Start(new ProcessStartInfo(Path.Combine(path,"Lyra.exe")){WorkingDirectory=path,UseShellExecute=false});
              busy=false;Close();
           }catch(Exception ex){hint.Text=ex.Message;busy=false;target.Enabled=browse.Enabled=install.Enabled=true;}
        };
        Controls.AddRange(new Control[]{title,note,target,browse,hint,bar,install});
        FormClosing+=(s,e)=>{if(busy)e.Cancel=true;};
    }
    static void Extract(string path,IProgress<int> progress){
        if(File.Exists(path)||Directory.Exists(path))throw new IOException("目标位置已存在。请选择新位置，原文件不会被覆盖。");
        string tmp=path+".install-"+Guid.NewGuid().ToString("N");
        using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("bundle.zip"))
        using(var z=new ZipArchive(stream,ZipArchiveMode.Read)){
           int n=0;
           foreach(var e in z.Entries){
              if(!e.FullName.StartsWith("Lyra-Beta/",StringComparison.Ordinal))throw new InvalidDataException();
              string file=Path.GetFullPath(Path.Combine(tmp,e.FullName.Substring(10)));
              if(!file.StartsWith(tmp+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new InvalidDataException();
              Directory.CreateDirectory(Path.GetDirectoryName(file));
              using(var src=e.Open())using(var dst=new FileStream(file,FileMode.CreateNew,FileAccess.Write))src.CopyTo(dst);
              if(progress!=null&&++n%15==0)progress.Report(n*100/z.Entries.Count);
           }
        }
        if(!File.Exists(Path.Combine(tmp,"Lyra.exe")))throw new InvalidDataException();
        Directory.Move(tmp,path);
    }
    [STAThread] static int Main(string[] args){
        if(args.Length==1 && args[0]=="--check"){
           try{Extract(Path.Combine(Path.GetTempPath(),"Lyra-test-"+Guid.NewGuid().ToString("N")),null);return 0;}catch{return 1;}
        }
        Application.EnableVisualStyles();Application.Run(new LiteSetup());return 0;
    }
}

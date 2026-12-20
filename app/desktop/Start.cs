using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;

class StartLyra {
    [STAThread]
    static int Main(string[] args){
        bool check=args.Length==1 && args[0]=="--check";
        string root=AppDomain.CurrentDomain.BaseDirectory;
        try{
            var info=new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"cmd.exe"),
              "/d /c app\\run-python.cmd app.py "+(check?"--check":"--desktop"));
            info.WorkingDirectory=root;
            info.UseShellExecute=false;
            info.CreateNoWindow=true;
            info.WindowStyle=ProcessWindowStyle.Hidden;
            using(var child=Process.Start(info)){
                child.WaitForExit();
                if(child.ExitCode==0)return 0;
            }
        }catch(Exception){}
        if(!check)MessageBox.Show("无法启动 Lyra。可运行同一文件夹中的 Lyra.cmd 查看详情，或用 Browser.cmd 打开浏览器版。","Lyra",MessageBoxButtons.OK,MessageBoxIcon.Warning);
        return 1;
    }
}

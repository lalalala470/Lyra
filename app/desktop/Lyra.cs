using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
using System.Web.Script.Serialization;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using Microsoft.Web.WebView2.WinForms;
using Microsoft.Web.WebView2.Core;
using System.Collections.Generic;

class Lyra : Form {
  [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
  readonly JavaScriptSerializer json=new JavaScriptSerializer(){MaxJsonLength=12000000};
  readonly string home,root;
  WebView2 ui,site;
  bool testing,following,authorized,frameBusy,webOpen,mini;
  FormWindowState previousState;
  Rectangle previousBounds;
  System.Threading.Mutex playerLock;
  bool ownsPlayer;
  string courseFolder;
  void Mini(bool value,double scale){
    if(mini==value||webOpen)return;
    mini=value;
    if(value){
      previousState=WindowState;previousBounds=WindowState==FormWindowState.Normal?Bounds:RestoreBounds;
      var space=Screen.FromControl(this).WorkingArea;
      WindowState=FormWindowState.Normal;
      MinimumSize=new Size(330,380);
      int w=Math.Min(space.Width,(int)(393*scale)),h=Math.Min(space.Height,(int)(645*scale));
      Bounds=new Rectangle(space.Right-w-12,space.Top+(space.Height-h)/2,w,h);
      TopMost=true;
    }else{
      TopMost=false;MinimumSize=new Size(970,660);
      Bounds=previousBounds;WindowState=previousState;
    }
  }
  int epoch;
  LessonSound sound;
  void StopSound(){if(sound!=null)sound.Stop();sound=null;}
  string log,origin="";
  Rectangle area;
  bool shown;
  static string StringOf(Dictionary<string,object> d,string key){return d.ContainsKey(key)?Convert.ToString(d[key]):"";}
  static int Num(Dictionary<string,object>d,string key){return Convert.ToInt32(d[key]);}
  [STAThread] static int Main(string[] args){
    if(args.Length==0){
      string folder=Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,@"..\.."));
      string exe=Path.Combine(folder,"Lyra.exe");
      if(File.Exists(exe)&&File.Exists(Path.Combine(folder,@"app\app.py"))){
        if(MessageBox.Show("这是课程窗口组件。请打开主目录中的 Lyra.exe。\r\n现在定位主程序吗？","Lyra",MessageBoxButtons.YesNo,MessageBoxIcon.Information)==DialogResult.Yes){
          try{System.Diagnostics.Process.Start(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),"explorer.exe"),"/select,\""+exe+"\"");}
          catch{MessageBox.Show("请回到 Lyra-Beta 文件夹，双击 Lyra.exe。","Lyra");}
        }
      }else MessageBox.Show("请完整解压 ZIP，再打开 Lyra-Beta 文件夹中的 Lyra.exe。","Lyra");
      return 1;
    }
    Uri address;
    if(args.Length<1||!Uri.TryCreate(args[0],UriKind.Absolute,out address)||address.Host!="127.0.0.1"||address.Scheme!="http"||address.AbsolutePath!="/")return 1;
    SetProcessDPIAware();Application.EnableVisualStyles();
    Application.SetCompatibleTextRenderingDefault(false);
    var win=new Lyra(address.AbsoluteUri,args.Length>1&&args[1]=="--self-test");
    Application.Run(win);
    return win.ExitStatus;
  }
  public int ExitStatus=0;
  Lyra(string url,bool test){
    home=url;testing=test;
    root=Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,@"..\.."));
    log=Path.Combine(root,@"work\desktop-test.txt");
    playerLock=new System.Threading.Mutex(true,testing?"Local\\LyraPlayerTest":"Local\\LyraPlayerMain",out ownsPlayer);
    courseFolder=testing?@"work\test-player":@"data\course-browser";
    if(!ownsPlayer)courseFolder+="-"+System.Diagnostics.Process.GetCurrentProcess().Id;
    Text="Lyra";BackColor=Color.FromArgb(10,10,11);Width=1430;Height=930;
    StartPosition=FormStartPosition.CenterScreen;MinimumSize=new Size(970,660);
    if(testing){ShowInTaskbar=false;Opacity=0;Width=1200;Height=820;File.WriteAllText(log,"");}
    else WindowState=FormWindowState.Maximized;
    ui=new WebView2(){Dock=DockStyle.Fill,DefaultBackgroundColor=BackColor};
    Controls.Add(ui);
    Shown+=async (s,e)=>{try{await Init();}catch(Exception ex){Fail(ex);}};
    FormClosed+=(s,e)=>{StopSound();if(site!=null)site.Dispose();ui.Dispose();if(ownsPlayer)playerLock.ReleaseMutex();playerLock.Dispose();};
  }
  void Fail(Exception ex){
    ExitStatus=ex is WebView2RuntimeNotFoundException?12:ex.Message.StartsWith("UI load error ")?13:2;
    if(testing)File.AppendAllText(log,ex.ToString());
    Close();
  }
  void Send(object data){
    if(!IsDisposed&&ui.CoreWebView2!=null&&ui.Source!=null&&ui.Source.AbsoluteUri==home)
      ui.CoreWebView2.PostWebMessageAsJson(json.Serialize(data));
  }
  async Task Init(){
    var folder=Path.Combine(root,testing?@"work\test-shell":@"data\shell");
    await ui.EnsureCoreWebView2Async(await CoreWebView2Environment.CreateAsync(null,folder));
    if(testing)ui.CoreWebView2.IsMuted=true;
    try{
      var downloads=Directory.CreateDirectory(Path.Combine(root,testing?@"work\test-downloads":"Downloads"));
      ui.CoreWebView2.Profile.DefaultDownloadFolderPath=downloads.FullName;
    }catch(NotImplementedException){}
    ui.CoreWebView2.Settings.AreDevToolsEnabled=false;
    ui.CoreWebView2.Settings.IsZoomControlEnabled=false;
    ui.CoreWebView2.NavigationStarting+=(s,e)=>{if(e.Uri!=home)e.Cancel=true;else if(webOpen)Reset();};
    ui.CoreWebView2.NewWindowRequested+=(s,e)=>{
      e.Handled=true;Uri pdf;
      if(e.IsUserInitiated && e.Uri=="https://github.com/lalalala470/Lyra/issues/new"){
        try{System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(e.Uri){UseShellExecute=true});}catch{}
        return;
      }
      if(e.IsUserInitiated&&Uri.TryCreate(e.Uri,UriKind.Absolute,out pdf)&&pdf.Scheme=="https"&&pdf.Host=="ocw.mit.edu"&&pdf.UserInfo==""&&pdf.AbsolutePath.StartsWith("/courses/")&&pdf.AbsolutePath.EndsWith(".pdf"))
        try{System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(pdf.AbsoluteUri){UseShellExecute=true});}catch{ }
    };
    ui.CoreWebView2.WebMessageReceived+=Message;
    ui.CoreWebView2.NavigationCompleted+=async (s,e)=>{
      if(!e.IsSuccess){Fail(new Exception("UI load error "+e.WebErrorStatus));return;}
      if(testing){
        try{
          await Task.Delay(900);
          await ui.ExecuteScriptAsync(File.ReadAllText(Path.Combine(root,@"work\v04\desktop-test.js")));
        }catch(Exception ex){Fail(ex);}
      }
    };
    ui.Source=new Uri(home);
  }
  bool Allowed(string value){
    Uri u;
    if(!Uri.TryCreate(value,UriKind.Absolute,out u))return false;
    if(testing)return value.StartsWith(home+"fixture");
    return u.Scheme=="https"&&!u.IsLoopback&&u.UserInfo.Length==0;
  }
  static string PageKey(Uri u){
    // Ignore tracking-only changes made by the page, keep course and part IDs.
    var parts=new List<string>();
    foreach(string item in u.Query.TrimStart('?').Split('&')){
      if(item.Length==0)continue;
      var key=item.Split('=')[0].ToLowerInvariant();
      if(key.StartsWith("utm_")||key=="spm_id_from"||key=="vd_source"||key=="spm")continue;
      parts.Add(item);
    }
    return u.GetLeftPart(UriPartial.Path)+"?"+String.Join("&",parts);
  }
  static string PageFailure(int code,string error){
    if(code==401||code==403)return "网站要求登录或拒绝了访问（HTTP "+code+"），请检查课程权限。";
    if(code==404)return "未找到课程（HTTP 404），请检查链接。";
    if(code>=400)return "课程网站返回 HTTP "+code+"。";
    switch(error){
      case "HostNameNotResolved":return "无法找到课程网站，请检查网址和网络。";
      case "Timeout":return "课程网站响应超时。";
      case "ConnectionAborted":case "ConnectionReset":case "Disconnected":return "到课程网站的连接中断。";
      case "OperationCanceled":return "页面跳转已取消。";
    }
    if(error.Contains("Certificate"))return "网站证书验证失败，已停止连接。";
    return "课程页面未能打开（"+error+"）。";
  }
  void Reset(){
    StopSound();authorized=false;following=false;webOpen=false;epoch++;origin="";
    if(site!=null){Controls.Remove(site);site.Dispose();site=null;}
  }
  void LayoutSite(){
    if(site==null||site.IsDisposed)return;
    site.Bounds=area;site.Visible=shown&&webOpen&&area.Width>40&&area.Height>40;
    if(site.Visible)site.BringToFront();
  }
  async Task Open(string url){
    if(!Allowed(url)){Send(new{kind="error",text="请输入完整的 HTTPS 课程网址。"});return;}
    Reset();webOpen=true;int ticket=epoch;
    var view=site=new WebView2(){DefaultBackgroundColor=Color.FromArgb(12,12,14),Visible=false};
    Controls.Add(view);LayoutSite();
    var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(root,courseFolder));
    if(ticket!=epoch)return;
    await view.EnsureCoreWebView2Async(env);
    if(ticket!=epoch)return;
    var browser=view.CoreWebView2;
    browser.Settings.AreHostObjectsAllowed=false;
    browser.Settings.IsWebMessageEnabled=false;
    browser.Settings.AreDevToolsEnabled=false;
    browser.PermissionRequested+=(s,e)=>{e.State=CoreWebView2PermissionState.Deny;};
    ulong currentNav=0;
    browser.NewWindowRequested+=(s,e)=>{e.Handled=true;if(view==site&&e.IsUserInitiated&&Allowed(e.Uri))browser.Navigate(e.Uri);};
    browser.NavigationStarting+=(s,e)=>{
      if(view!=site||!Allowed(e.Uri)){
        e.Cancel=true;
        if(view==site&&e.NavigationId==currentNav&&e.IsRedirected){
          currentNav=0;Send(new{kind="failed",text="该链接跳转到不支持的地址，请使用 HTTPS 课程链接。"});
        }
        return;
      }
      currentNav=e.NavigationId;
      if(authorized){StopSound();authorized=following=false;epoch++;Send(new{kind="left"});}
      Send(new{kind="loading"});
    };
    browser.SourceChanged+=(s,e)=>{
      Uri dest;
      if(view!=site||!Uri.TryCreate(browser.Source,UriKind.Absolute,out dest)||!Allowed(browser.Source))return;
      var location=PageKey(dest);
      if(authorized&&origin!=location){StopSound();authorized=following=false;epoch++;Send(new{kind="left"});}
      origin=location;
      Send(new{kind="address",host=dest.Host});
    };
    browser.NavigationCompleted+=(s,e)=>{
      // A cancelled deep link or an older superseded request is not a page failure.
      if(view!=site||currentNav==0||e.NavigationId!=currentNav)return;
      currentNav=0;
      if(!e.IsSuccess||e.HttpStatusCode>=400){
        StopSound();authorized=following=false;epoch++;
        Send(new{kind="failed",text=PageFailure(e.HttpStatusCode,e.WebErrorStatus.ToString())});
      }else Send(new{kind="ready"});
    };
    browser.DownloadStarting+=(s,e)=>e.Cancel=true;
    view.ZoomFactor=0.82;
    browser.Navigate(url);
  }
  const string CoverTest=@"(()=>{
    const visible=n=>{const r=n.getBoundingClientRect(),s=getComputedStyle(n);return r.width>22&&r.height>12&&r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth&&s.visibility!=='hidden'&&s.display!=='none'&&s.opacity!=='0'};
    return Array.from(document.querySelectorAll('input[type=password],input[autocomplete=one-time-code],dialog[open],[aria-modal=true],[role=dialog],.bili-mini-mask,.bili-mini-login,.bili-login-panel,.ytp-ad-player-overlay,.ad-showing,[class*=login-dialog],[class*=login-modal],[class*=captcha],iframe[src*=passport],iframe[src*=captcha]')).some(visible);
  })()";
  async Task Snapshot(int ticket){
    if(frameBusy||!following||site==null||site.CoreWebView2==null||!site.Visible)return;
    frameBusy=true;
    try{
      if(await site.ExecuteScriptAsync(CoverTest)=="true"){
        if(following&&ticket==epoch)Send(new{kind="covered"});return;
      }
      if(!following||ticket!=epoch)return;
      string areaRaw=await site.ExecuteScriptAsync(@"(()=>{
        const w=innerWidth,h=innerHeight;
        return Array.from(document.querySelectorAll('video,bwp-video')).map(t=>t.getBoundingClientRect()).map(r=>[Math.max(0,r.left)/w,Math.max(0,r.top)/h,Math.min(w,r.right)/w,Math.min(h,r.bottom)/h]).filter(b=>b[2]-b[0]>.08&&b[3]-b[1]>.08).sort((a,b)=>(b[2]-b[0])*(b[3]-b[1])-(a[2]-a[0])*(a[3]-a[1]))[0]||null;
      })()");
      if(!following||ticket!=epoch)return;
      if(areaRaw=="null"||areaRaw.Length>160){Send(new{kind="noframe"});return;}
      using(var ms=new MemoryStream()){
        await site.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Jpeg,ms);
        if(following&&ticket==epoch&&ms.Length<4000000)
          Send(new{kind="image",box=json.DeserializeObject(areaRaw),data=Convert.ToBase64String(ms.ToArray())});
      }
    } finally {frameBusy=false;}
  }
  async void Message(object sender,CoreWebView2WebMessageReceivedEventArgs args){
    if(args.Source!=home)return;
    try{
      var msg=json.Deserialize<Dictionary<string,object>>(args.WebMessageAsJson);
      var kind=StringOf(msg,"kind");
      if(testing&&kind=="test"){
        File.AppendAllText(log,StringOf(msg,"text")+"\n");
        if(StringOf(msg,"end")=="yes"){ExitStatus=StringOf(msg,"text")=="PASS"?0:3;Close();}return;
      }
      if(kind=="mini"){Mini((bool)msg["value"],Math.Max(1,Math.Min(4,Convert.ToDouble(msg["scale"]))));return;}
      if(kind=="rect"){
        area=new Rectangle(Num(msg,"x"),Num(msg,"y"),Math.Max(0,Num(msg,"w")),Math.Max(0,Num(msg,"h")));
        shown=(bool)msg["visible"]; LayoutSite();return;
      }
      if(kind=="open"){
        try{await Open(StringOf(msg,"url"));}
        catch{if(webOpen&&site!=null&&site.CoreWebView2==null)Send(new{kind="failed",text="内置浏览器启动失败，请重试。"});}
        return;
      }
      if(kind=="close"){Reset();return;}
      if(site==null||site.CoreWebView2==null)return;
      if(kind=="sound"){
        StopSound();
        int pid=(int)site.CoreWebView2.BrowserProcessId;
        if(following&&(bool)msg["value"]&&pid>0&&pid!=ui.CoreWebView2.BrowserProcessId){
          int active=epoch;
          LessonSound source=null;
          source=new LessonSound(pid,(chunk)=>{
            if(IsDisposed||Disposing)return;
            try{BeginInvoke(new Action(()=>{
              if(following&&active==epoch&&sound==source){
                if(testing)File.AppendAllText(log,"audio: "+(chunk.Length>30?"packet":chunk)+"\n");
                Send(new{kind="sound",data=chunk});
              }
            }));}catch(InvalidOperationException){}
          });
          sound=source;sound.Start();
        }
        return;
      }
      if(kind=="follow"){StopSound();following=(bool)msg["value"];authorized=following||msg.ContainsKey("pause")&&(bool)msg["pause"];epoch++;return;}
      if(kind=="frame"){await Snapshot(epoch);return;}
      if(kind=="back"){if(site.CanGoBack)site.GoBack();return;}
      if(kind=="reload"){site.Reload();return;}
      var operation=StringOf(msg,"op");
      if(kind!="player"||(!following&&(operation=="read"||operation=="ahead")))return;
      string cmd;
      switch(operation){
        case "play":cmd="if(v.paused)v.play().catch(()=>{});else v.pause();";break;
        case "rewind":cmd="v.currentTime=Math.max(0,v.currentTime-10);";break;
        case "forward":cmd="v.currentTime+=10;";break;
        case "speed":int speed=Num(msg,"speed");if(speed<50||speed>300)return;cmd="v.playbackRate="+speed+"/100;";break;
        case "focus":cmd="v.scrollIntoView({block:'center'});";break;
        case "read":cmd="";break;
        case "ahead":cmd=@"const index=Math.floor(v.currentTime/45),rows=[];
          const t=Array.from(v.textTracks||[]).find(t=>t.mode==='showing'&&['captions','subtitles'].includes(t.kind)&&t.cues);
          if(t){
            const cues=t.cues;
            let l=0,h=cues.length;
            while(l<h){let m=(l+h)>>1;if(cues[m].startTime<index*45)l=m+1;else h=m}
            for(let i=l;i<cues.length&&rows.length<120&&cues[i].startTime<(index+2)*45;i++){
              const c=cues[i];if(typeof c.text==='string')rows.push({start:c.startTime,end:c.endTime,text:c.text.slice(0,440)});
            }
          }
          return {index,rows,track:t?(t.language+'|'+t.label):'',mediaId:location.pathname+'|'+(new URLSearchParams(location.search).get('p')||'')+'|'+(v.duration||0).toFixed(0)};";break;
        default:return;
      }
      int stamp=epoch;
      if((operation=="read"||operation=="ahead")&&await site.ExecuteScriptAsync(CoverTest)=="true"){
        if(following&&stamp==epoch)Send(new{kind="covered"});return;
      }
      if(stamp!=epoch)return;
      string code=@"(()=>{const v=Array.from(document.querySelectorAll('video,bwp-video')).filter(t=>t.clientWidth>80&&typeof t.currentTime==='number').sort((a,b)=>b.clientWidth*b.clientHeight-a.clientWidth*a.clientHeight)[0];if(!v)return null;"+cmd+(following?"":"return true;")+
      @"let caption='';for(const t of (v.textTracks||[]))if(t.mode==='showing'&&t.activeCues)caption+=Array.from(t.activeCues,c=>c.text).join(' ');
      if(!caption)caption=Array.from(document.querySelectorAll('.bpx-player-subtitle-panel-text,.bilibili-player-video-subtitle-content-text,.ytp-caption-segment'),n=>n.getClientRects().length?n.innerText:'').join(' ');
      const r=v.getBoundingClientRect(), w=innerWidth,h=innerHeight;
      const box=[r.left/w,r.top/h,r.right/w,r.bottom/h];
      return {mediaId:location.pathname+'|'+(new URLSearchParams(location.search).get('p')||'')+'|'+(v.duration||0).toFixed(0),time:v.currentTime,playing:!v.paused,caption:caption.slice(0,1500),box};})()";
      string raw=await site.ExecuteScriptAsync(code);
      if(stamp!=epoch)return;
      if(operation=="ahead"){
        if(following&&raw!="null"&&raw.Length<100000)Send(new{kind="ahead",data=json.DeserializeObject(raw)});
        return;
      }
      if(raw=="null"){if(operation=="read"&&following)Send(new{kind="covered"});else if(operation!="read")Send(new{kind="error",text="此页面没有可直接控制的视频，请用网页自带播放器。"});return;}
      if(following&&raw.Length<4096)Send(new{kind="progress",data=json.DeserializeObject(raw)});
    }catch(Exception ex){
      if(testing)File.AppendAllText(log,ex.ToString()+"\n");
      if(!IsDisposed)Send(new{kind="error",text="网页操作暂时不可用，请使用播放器自带控件。"});
    }
  }
}

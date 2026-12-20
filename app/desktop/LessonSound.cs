using System;
using System.Runtime.InteropServices;
using System.Threading;

[ComImport, Guid("72A22D78-CDE4-431D-B8CC-843A71199B6D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface ActivationTask {
    [PreserveSig] int GetActivateResult(out int hr,[MarshalAs(UnmanagedType.IUnknown)]out object obj);
}
[Guid("41D949AB-9862-444A-80F6-C261334DA5EB"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown), ComVisible(true)]
public interface Activated {
    [PreserveSig] int ActivateCompleted([MarshalAs(UnmanagedType.Interface)]ActivationTask op);
}
[StructLayout(LayoutKind.Sequential,Pack=2)]
struct AudioFormat {
    public ushort format,channels;
    public uint rate,bytes;
    public ushort align,bits,extra;
}
[ComImport,Guid("1CB9AD4C-DBFA-4C32-B178-C2F568A703B2"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface WaveClient {
    void Initialize(int mode,uint flags,long length,long interval,ref AudioFormat format,IntPtr session);
    void GetBufferSize(out uint frames);
    void GetStreamLatency(out long time);
    void GetCurrentPadding(out uint frames);
    void IsFormatSupported();
    void GetMixFormat();
    void GetDevicePeriod();
    void Start();
    void Stop();
    void Reset();
    void SetEventHandle(IntPtr handle);
    void GetService(ref Guid id,[MarshalAs(UnmanagedType.IUnknown)]out object obj);
}
[ComImport,Guid("C8ADBD64-E71E-48A0-A4DE-185C395CD317"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface Reader {
    void GetBuffer(out IntPtr ptr,out uint n,out uint flags,IntPtr pos,IntPtr qpc);
    void ReleaseBuffer(uint n);
    void GetNextPacketSize(out uint size);
}
// Restrict capture to the separately created course browser process tree. Never use a system-wide fallback.
[Guid("94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown),ComVisible(true)]
public interface IAgileObject {}
[ComVisible(true),ClassInterface(ClassInterfaceType.None)]
public sealed class LessonSound:Activated, IAgileObject {
    [StructLayout(LayoutKind.Explicit,Size=24)]
    struct Param {
        [FieldOffset(0)] public ushort type;
        [FieldOffset(8)] public int length;
        [FieldOffset(16)] public IntPtr data;
    }
    [DllImport("Mmdevapi.dll",CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern int ActivateAudioInterfaceAsync(string path,ref Guid id,ref Param args,Activated cb,out ActivationTask request);
    readonly ManualResetEvent complete=new ManualResetEvent(false);
    WaveClient client;
    int result=-1;
    volatile bool cancelled;
    readonly int process;
    readonly Action<string> report;
    public LessonSound(int pid,Action<string> send){process=pid;report=send;}
    public void Start(){new Thread(Work){IsBackground=true,Priority=ThreadPriority.BelowNormal}.Start();}
    public void Stop(){cancelled=true;}
    public int ActivateCompleted(ActivationTask op){
        try{
            object obj;
            Marshal.ThrowExceptionForHR(op.GetActivateResult(out result,out obj));
            if(result>=0)client=(WaveClient)obj;
        }catch(Exception e){result=e.HResult;}
        complete.Set();return 0;
    }
    void Work(){
        IntPtr ptr=Marshal.AllocHGlobal(12);
        ActivationTask pending=null;
        bool started=false;string stage="activate";
        try{
            if(process<=0)throw new InvalidOperationException();
            Marshal.Copy(new int[]{1,process,0},0,ptr,3);
            var p=new Param{type=65,length=12,data=ptr};Guid id=typeof(WaveClient).GUID;
            Marshal.ThrowExceptionForHR(ActivateAudioInterfaceAsync(@"VAD\Process_Loopback",ref id,ref p,this,out pending));
            stage="complete";if(!complete.WaitOne(7000))throw new TimeoutException();
            Marshal.ThrowExceptionForHR(result);
            if(cancelled)return;
            var format=new AudioFormat{format=1,channels=1,rate=16000,bytes=32000,align=2,bits=16};
            using(var ready=new AutoResetEvent(false)){
                stage="init";client.Initialize(0,0x80060000u,1000000,0,ref format,IntPtr.Zero);
                stage="event";client.SetEventHandle(ready.SafeWaitHandle.DangerousGetHandle());
                id=typeof(Reader).GUID;object raw;stage="service";client.GetService(ref id,out raw);
                var reader=(Reader)raw;
                stage="start";client.Start();started=true;report("ready");
                var data=new short[96000];int used=0,loud=0,quiet=0;
                while(!cancelled){
                    ready.WaitOne(100);
                    uint n; reader.GetNextPacketSize(out n);
                    while(n>0&&!cancelled){
                        IntPtr buffer;uint flags;
                        reader.GetBuffer(out buffer,out n,out flags,IntPtr.Zero,IntPtr.Zero);
                        try{
                            int take=Math.Min((int)n,data.Length-used);
                            if((flags&2)!=0||buffer==IntPtr.Zero)Array.Clear(data,used,take);
                            else Marshal.Copy(buffer,data,used,take);
                            for(int j=used;j<used+take;j++)if(Math.Abs((int)data[j])>235){loud++;quiet=0;}else quiet++;
                            used+=take;
                            if(used==data.Length||(used>48000&&quiet>4600)){
                                if(loud>1200&&!cancelled){
                                    var bytes=new byte[used*2];Buffer.BlockCopy(data,0,bytes,0,bytes.Length);
                                    report(Convert.ToBase64String(bytes));
                                }
                                used=0;loud=0;quiet=0;
                            }
                        }finally{reader.ReleaseBuffer(n);}
                        reader.GetNextPacketSize(out n);
                    }
                }
            }
        }catch(Exception ex){if(!cancelled)report("error:"+stage+ex.HResult.ToString("X"));}
        finally{
            if(started)try{client.Stop();}catch{}
            if(client!=null)Marshal.ReleaseComObject(client);
            if(pending!=null)Marshal.ReleaseComObject(pending);
            Marshal.FreeHGlobal(ptr);
        }
    }
}

"""Optional Windows CPU inference. No requests beyond loopback, no recorded media files."""
import atexit
import base64
import ctypes
import http.client
import io
import json
import os
import secrets
import socket
import subprocess
import threading
import time
import wave
from pathlib import Path
from setup_local import ROOT, ITEMS

ASR=ROOT/'asr'/'whisper-cli.exe'
SERVER=ROOT/'vision'/'llama-server.exe'
AUDIO,PROJECTOR,WEIGHTS=[ROOT/x[0].split('/')[-1] for x in ITEMS[2:]]
VAULT=ROOT.parent/'data'/'study.dat'
_guard=threading.Lock()
_model_lock=threading.Lock()
_audio_lock=threading.Lock()
_process=None
_port=None
_key=None
_job=None
HIDE=getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0)

def capabilities():
    return dict(vision=SERVER.is_file() and WEIGHTS.is_file() and PROJECTOR.is_file(),
                audio=ASR.is_file() and AUDIO.is_file(),vault=os.name=='nt')

def _track_process(child):
    # A Windows job ensures the private inference server exits even on console close.
    global _job
    if os.name!='nt':return
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.CreateJobObjectW.restype=ctypes.c_void_p
    if not _job:
        handle=ctypes.c_void_p(kernel.CreateJobObjectW(None,None))
        limits=ctypes.create_string_buffer(144 if ctypes.sizeof(ctypes.c_void_p)==8 else 112)
        ctypes.c_uint32.from_buffer(limits,16).value=0x2000
        if not handle or not kernel.SetInformationJobObject(handle,9,limits,len(limits)):
            raise OSError('job')
        _job=handle
    if not kernel.AssignProcessToJobObject(_job,ctypes.c_void_p(int(child._handle))):
        raise OSError('assign')

def shutdown():
    global _process
    if _process and _process.poll() is None:
        _process.terminate()
        try:_process.wait(4)
        except subprocess.TimeoutExpired:_process.kill()
    _process=None
atexit.register(shutdown)

def ensure_server():
    global _process,_port,_key
    with _model_lock:
        if not capabilities()['vision']:raise ValueError('未安装本地视觉模型。')
        if _process and _process.poll() is None:return
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            _port=sock.getsockname()[1]
        _key=secrets.token_hex(28)
        args=[str(SERVER),'-m',str(WEIGHTS),'--mmproj',str(PROJECTOR),'-a','lyra',
              '--host','127.0.0.1','--port',str(_port),'--api-key',_key,
              '--no-ui','--no-agent','--no-warmup','--parallel','1','--cache-ram','0',
              '-t','4','-tb','5','--poll','0','--poll-batch','0','-c','8192','--image-max-tokens','224','--log-disable']
        _process=subprocess.Popen(args,cwd=SERVER.parent,stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=HIDE)
        try:
            _track_process(_process)
            deadline=time.monotonic()+45
            while time.monotonic()<deadline and _process.poll() is None:
                c=http.client.HTTPConnection('127.0.0.1',_port,timeout=1)
                try:
                    c.request('GET','/health',headers={'Authorization':'Bearer '+_key})
                    if c.getresponse().status==200:return
                except (OSError,http.client.HTTPException):pass
                finally:c.close()
                time.sleep(.25)
        except Exception:
            shutdown()
            raise ValueError('无法启动独立的本地模型进程。')
        shutdown()
        raise ValueError('本地模型启动超时，请检查内存和模型文件。')

def target():
    ensure_server()
    return f'http://127.0.0.1:{_port}/v1/chat/completions',_key

def transcribe(data):
    if not capabilities()['audio']:raise ValueError('未安装本地语音模型。')
    language=data.get('lang','auto')
    if language not in ('auto','zh','en','ja','ko','es','fr','de'):raise ValueError('不支持该语言。')
    raw=base64.b64decode(data['pcm'],validate=True)
    if not 3200<=len(raw)<=16000*2*16 or len(raw)%2:raise ValueError('无效的声音片段。')
    if not any(raw):return ''
    wav=io.BytesIO()
    with wave.open(wav,'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(16000);f.writeframes(raw)
    args=[str(ASR),'-m',os.path.relpath(AUDIO,ASR.parent),'-f','-','-l',language,'-of','lyra-pipe','-nt','-np','-ng','-nf','-t','3','-bs','2']
    with _audio_lock:
        p=subprocess.run(args,input=wav.getvalue(),capture_output=True,cwd=ASR.parent,
                         creationflags=HIDE,timeout=28)
    if p.returncode:raise ValueError('本地语音识别失败。')
    return ' '.join(p.stdout.decode('utf-8','replace').strip().split())[:650]

class Blob(ctypes.Structure):
    _fields_=[('size',ctypes.c_uint32),('data',ctypes.c_void_p)]

def protect(data,decrypt=False):
    source=ctypes.create_string_buffer(data)
    b=Blob(len(data),ctypes.cast(source,ctypes.c_void_p))
    result=Blob()
    api=ctypes.windll.crypt32
    op=api.CryptUnprotectData if decrypt else api.CryptProtectData
    if not op(ctypes.byref(b),None,None,None,None,1,ctypes.byref(result)):
        raise ValueError('无法读取或保存本机学习记忆。')
    try:return ctypes.string_at(result.data,result.size)
    finally:ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(result.data))

def vault(data):
    if os.name!='nt':raise ValueError('当前系统不支持 Windows 本机记忆。')
    with _guard:
        old=VAULT.read_bytes() if VAULT.exists() else None
        record=json.loads(protect(old,True)) if old else {'revision':'','profile':None}
        if data.get('op')=='load':return record
        if data.get('revision')!=record['revision']:raise ValueError('另一窗口已更新记忆，请重新打开后再操作。')
        if data.get('op')=='clear':
            VAULT.unlink(missing_ok=True)
            return {'revision':''}
        profile=data.get('profile')
        if data.get('op')!='save' or not isinstance(profile,dict) or set(profile)!={'prefs','notes','events'}:
            raise ValueError('无效的学习记忆。')
        rev=secrets.token_hex(16)
        raw=json.dumps(dict(revision=rev,profile=profile),ensure_ascii=False).encode()
        if len(raw)>2000000:raise ValueError('记忆容量已满，请先导出并精简。')
        VAULT.parent.mkdir(exist_ok=True,parents=True)
        tmp=VAULT.with_suffix('.tmp')
        tmp.write_bytes(protect(raw))
        tmp.replace(VAULT)
        return {'revision':rev}

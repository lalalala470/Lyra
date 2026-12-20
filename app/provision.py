"""Opt-in local model provisioning. Only the pinned manifest can supply files."""
import hashlib, os, shutil, threading, time, zipfile, urllib.request, urllib.error
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from setup_local import ROOT, ITEMS

class Paused(Exception):pass
class Problem(Exception):pass
class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,url):
        if not url.lower().startswith('https://'):
            raise Problem('下载地址不安全，已停止。')
        return super().redirect_request(req,fp,code,msg,headers,url)

def name(item):return item[0].rsplit('/',1)[1]
def size(path):return path.stat().st_size if path.is_file() else 0
def part(path):return path.with_suffix(path.suffix+'.part')

class Installer:
    def __init__(self,root,items):
        self.root=root
        self.items=items
        self.lock=threading.RLock()
        self.stop=threading.Event()
        self.total=sum(i[1] for i in items)
        self.counts={}
        self.thread=None
        self.phase='idle'
        self.message=''
    def inspect(self):
        for item in self.items:
            path=self.root/name(item)
            self.counts[name(item)]=item[1] if size(path)==item[1] else min(size(part(path)),item[1])
    def handle(self,op):
        with self.lock:
            if self.phase=='idle':
                self.inspect()
                if (self.root/'installed.v1').exists() and sum(self.counts.values())==self.total:self.phase='ready'
                elif sum(self.counts.values())>0:self.phase='paused'
            if op=='start' and self.phase!='ready' and not (self.thread and self.thread.is_alive()):
                self.stop.clear()
                self.phase='running'
                self.message='正在检查本机文件…'
                self.thread=threading.Thread(target=self.run,daemon=True)
                self.thread.start()
            elif op=='pause' and self.phase=='running':
                self.stop.set()
                self.phase='pausing'
                self.message='正在保存下载进度…'
            elif op not in ('status','start','pause'):
                raise ValueError('未知操作。')
            return dict(phase=self.phase,message=self.message,done=sum(self.counts.values()),total=self.total)
    def update(self,path,n):
        with self.lock:self.counts[path.name]=n
    def check(self):
        if self.stop.is_set():raise Paused()
    def valid(self,path,item):
        if size(path)!=item[1]:return False
        h=hashlib.sha256()
        with path.open('rb') as source:
            while block:=source.read(1024*1024):
                self.check()
                h.update(block)
        return h.hexdigest()==item[2]
    def get(self,item):
        url,length,digest,folder=item
        path=self.root/name(item)
        tmp=part(path)
        self.check()
        if self.valid(path,item):
            self.update(path,length)
            return
        net=urllib.request.build_opener(SafeRedirect())
        if size(tmp)>length:tmp.write_bytes(b'')
        attempts=0
        while size(tmp)<length:
            self.check()
            offset=size(tmp)
            self.update(path,offset)
            end=min(offset+32*1024**2,length)-1
            req=urllib.request.Request(url,headers={'User-Agent':'Lyra/0.5.1','Range':f'bytes={offset}-{end}','Accept-Encoding':'identity'})
            try:
                with net.open(req,timeout=22) as res:
                    if res.status==206:
                        if res.headers.get('Content-Range')!=f'bytes {offset}-{end}/{length}':
                            raise Problem('下载源返回了错误的文件范围，请稍后重试。')
                    elif res.status==200 and res.headers.get('Content-Length')==str(length):
                        offset=0
                        end=length-1
                    else:raise Problem('下载源未返回预期文件，请检查网络后重试。')
                    self.check()
                    with tmp.open('ab' if offset else 'wb') as f:
                        while offset<=end:
                            self.check()
                            block=res.read(min(256*1024,end+1-offset))
                            if not block:raise OSError('short read')
                            f.write(block)
                            offset+=len(block)
                            self.update(path,offset)
                attempts=0
            except Problem:raise
            except Paused:raise
            except Exception as exc:
                if getattr(exc,'errno',None) in (13,28):raise
                attempts+=1
                if attempts>=4:
                    site='GitHub' if folder in ('asr','vision') else 'PyPI' if folder=='translate' else 'Hugging Face'
                    raise Problem('暂时无法从 '+site+' 下载。已保留进度，请检查网络后继续。') from exc
                self.stop.wait(attempts*1.2)
        self.check()
        if not self.valid(tmp,item):
            tmp.write_bytes(b'')
            self.update(path,0)
            raise Problem(path.name+' 校验未通过，未启用。请重新下载该文件。')
        tmp.replace(path)
        self.update(path,length)
    def unpack(self,item):
        if item[3]=='mt':return
        if item[3]=='translate':
            # Only extract the three fixed, verified wheels into the language engine.
            with zipfile.ZipFile(self.root/name(item)) as pack:
                for m in pack.infolist():
                    if m.is_dir():continue
                    self.check()
                    out=(self.root/m.filename).resolve()
                    if not out.is_relative_to(self.root.resolve()):raise Problem('组件路径异常。')
                    out.parent.mkdir(exist_ok=True,parents=True)
                    tmp=part(out)
                    with pack.open(m) as src,tmp.open('wb') as dst:shutil.copyfileobj(src,dst)
                    tmp.replace(out)
            return
        if not item[3]:return
        dest=self.root/item[3]
        dest.mkdir(exist_ok=True)
        with zipfile.ZipFile(self.root/name(item)) as pack:
            for m in pack.infolist():
                self.check()
                leaf=Path(m.filename).name
                if not (leaf.endswith('.dll') or leaf in ('llama-server.exe','whisper-cli.exe') or 'license' in leaf.lower()):continue
                out=dest/leaf
                tmp=part(out)
                with pack.open(m) as src,tmp.open('wb') as f:shutil.copyfileobj(src,f)
                tmp.replace(out)
    def run(self):
        phase='ready'
        message='已完成文件校验，本机模型可以使用了。'
        try:
            self.root.mkdir(parents=True,exist_ok=True)
            with (self.root/'install.lock').open('a+b') as gate:
                if os.name=='nt':
                    import msvcrt
                    gate.seek(0)
                    try:msvcrt.locking(gate.fileno(),msvcrt.LK_NBLCK,1)
                    except OSError:raise Problem('另一个 Lyra 窗口正在安装，请稍后再试。')
                with self.lock:
                    self.inspect()
                    need=self.total-sum(self.counts.values())+160*1024**2
                    if shutil.disk_usage(self.root).free<need:
                        raise Problem('安装目录所在磁盘空间不足，请预留约 %.2f GB。'%(need/1e9))
                    self.message='正在下载并校验文件…'
                with ThreadPoolExecutor(max_workers=4) as pool:
                    jobs=[pool.submit(self.get,i) for i in self.items]
                    try:
                        for job in as_completed(jobs):job.result()
                    except BaseException:
                        self.stop.set()
                        raise
                self.check()
                with self.lock:self.message='校验通过，正在安装本机组件…'
                for item in self.items:self.unpack(item)
                (self.root/'installed.v1').write_bytes(b'1')
        except Paused:phase,message='paused','下载已暂停，稍后可以继续。'
        except Problem as e:phase,message='error',str(e)
        except OSError as e:
            phase='error'
            message='本机磁盘空间不足。' if e.errno==28 else '无法写入安装目录。请检查目录权限，关闭其他 Lyra 窗口后重试。'
        except Exception:phase,message='error','组件安装未完成，请重试。'
        finally:
            with self.lock:
                self.phase,self.message=phase,message

installer=Installer(ROOT,ITEMS)

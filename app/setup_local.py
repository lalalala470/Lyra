"""Download pinned optional Windows models and tools into a separate Lyra directory."""
from pathlib import Path
import hashlib, zipfile, shutil, sys, time, concurrent.futures, urllib.request
ROOT=Path(__file__).resolve().parent.parent/'models'
HF='https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/resolve/main/'
ITEMS=[
('https://github.com/ggml-org/whisper.cpp/releases/download/v1.8.2/whisper-bin-x64.zip',3832432,'b1514ebc099765e39fa37eb780b92a140a94c86bb0b3b3d98226b38825979732','asr'),
('https://github.com/ggml-org/llama.cpp/releases/download/b13494/llama-b13494-bin-win-cpu-x64.zip',27699250,'60d3182c9ef369847771545e47a28904823e3309ca5c36044f1ab503c00acf9f','vision'),
('https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin',147951465,'60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe',''),
(HF+'mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf',445053216,'f9a68fabba69c3b81e153367b2c7521030b0fa8bb0de400c9599c8e6725f9c82',''),
(HF+'Qwen3VL-2B-Instruct-Q4_K_M.gguf',1107409952,'089d75c52f4b7ffc56ba998ffc50aae89fcafc755f9e7208aacca281dca6c2ae','')]
def sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda:f.read(1024*1024),b''):digest.update(data)
    return digest.hexdigest()
def get(item):
    url,size,checksum,folder=item
    path=ROOT/url.split('/')[-1]
    tmp=path.with_suffix(path.suffix+'.part')
    if not path.exists() or sha(path)!=checksum:
        print('Downloading',path.name,flush=True)
        n=tmp.stat().st_size if tmp.exists() else 0
        if size>400_000_000 and n<size:
            def chunk(offset):
                end=min(size-1,offset+8*1024*1024-1)
                for trial in range(5):
                    try:
                        request=urllib.request.Request(url,headers={'Range':f'bytes={offset}-{end}'})
                        with urllib.request.urlopen(request,timeout=60) as r:
                            if r.headers.get('Content-Range')!=f'bytes {offset}-{end}/{size}':raise IOError('range not supported')
                            block=r.read()
                            if len(block)!=end-offset+1:raise IOError('incomplete')
                        return block
                    except Exception:
                        if trial==4:raise
                        time.sleep(2+trial)
            try:
                with concurrent.futures.ThreadPoolExecutor(5) as pool,tmp.open('ab') as f:
                    for block in pool.map(chunk,range(n,size,8*1024*1024),buffersize=6) if sys.version_info>=(3,14) else pool.map(chunk,range(n,size,8*1024*1024)):
                        f.write(block)
                        n+=len(block)
                        if n%(128*1024*1024)==0:print(path.name,n,'/',size,flush=True)
            except Exception:
                n=tmp.stat().st_size
        while n<size:
            end=min(size-1,n+8*1024*1024-1)
            for trial in range(5):
                try:
                    req=urllib.request.Request(url,headers={'Range':f'bytes={n}-{end}'})
                    with urllib.request.urlopen(req,timeout=50) as r:
                        if r.status==200 and n==0:
                            with tmp.open('wb') as f:shutil.copyfileobj(r,f,1024*1024)
                            n=tmp.stat().st_size
                            break
                        if r.headers.get('Content-Range')!=f'bytes {n}-{end}/{size}':
                            raise IOError(str(r.headers.get('Content-Range')))
                        data=r.read()
                        if len(data)!=end-n+1:raise IOError('incomplete')
                    with tmp.open('ab') as f:f.write(data)
                    n=end+1
                    if n%(128*1024*1024)==0:print(path.name,n,'/',size,flush=True)
                    break
                except Exception as e:
                    print(path.name,trial,n,str(e)[:120],flush=True)
                    if trial==4:raise
                    time.sleep(2+trial)
        if n!=size or sha(tmp)!=checksum:
            tmp.unlink(missing_ok=True)
            raise IOError('Checksum mismatch '+path.name)
        tmp.replace(path)
    if folder:
        dest=ROOT/folder
        dest.mkdir(exist_ok=True)
        with zipfile.ZipFile(path) as z:
            for member in z.infolist():
                name=Path(member.filename).name
                if name.endswith('.dll') or name in ('llama-server.exe','whisper-cli.exe') or 'license' in name.lower():
                    with z.open(member) as f,(dest/name).open('wb') as out:shutil.copyfileobj(f,out)
    print('Verified',path.name,flush=True)
if __name__=='__main__':
    ROOT.mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        list(pool.map(get,ITEMS))

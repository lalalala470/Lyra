"""Lyra local host. Only the user-selected API can receive course context."""
import local_engine, slide
import provision, bilingual, providers
import subprocess
import http.client
import json
import re
import secrets
import socket
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
TOKEN = secrets.token_urlsafe(32)
ASSETS = {"/": "index.html", "/ui.js": "ui.js", "/ui.css": "ui.css", "/pcm.js":"pcm.js","/history.js":"history.js","/bank.js":"bank.js", "/appearance.js":"appearance.js"}
ASSETS["/study.js"]="study.js"
APPEARANCE = ROOT.parent / "data" / "appearance.txt"
THEME_LOCK = threading.Lock()

def theme():
    try:
        return b"light" if APPEARANCE.read_bytes()==b"light" else b"dark"
    except OSError:
        return b"dark"

LIMIT = 6 * 1024 * 1024

# Short-lived local preview; never write it to the learning journal.
_preview={}
_preview_lock=threading.Lock()

def preview_key(data):
    token=data.get('ticket')
    return token if isinstance(token,str) and re.fullmatch(r'[0-9a-f-]{36}',token) else None

def streamed_lesson(res,ticket=None):
    """Stop local decoding once a supported, unambiguous concept is identified."""
    text=''
    for raw in res:
        if not raw.startswith(b'data:'):continue
        data=raw[5:].strip()
        if data==b'[DONE]':break
        choices=json.loads(data).get('choices')
        if not choices:continue
        text+=choices[0].get('delta',{}).get('content') or ''
        if ticket and '"background"' in text and '"why"' in text and len(text)<1700:
            try:partial=json.loads(text.rsplit('"why"',1)[0].strip().rstrip(',')+'}')
            except ValueError:partial={}
            if partial.get('action')=='explain':
                cue=partial.get('cue','')
                note=partial.get('background','')
                if isinstance(note,str) and isinstance(cue,str) and 8<=len(note)<=230 and re.search('[一-龥]',note) and not re.search('视频选集|推荐视频|点击登录|原文关键短语',cue+note):
                    with _preview_lock:_preview[ticket]={'cue':cue[:160],'background':note}
                ticket=None
        if len(text)>24000:raise ValueError('本机输出异常。')
        if '"text"' in text and len(text)<650:
            # Decode complete JSON string values, not substrings supplied in a cue.
            try:head=json.loads(text.rsplit('"text"',1)[0].strip().rstrip(',')+'}')
            except ValueError:continue
            label=str(head.get('cue',''))+' '+str(head.get('title',''))
            if head.get('action')!='explain' or not head.get('title') or not head.get('cue'):continue
            if re.search(r'条件概率|conditional probability|P\s*\(\s*A\s*[|｜]\s*B\s*\)',label,re.I) and re.search(r'定义|竖线|分母|条件概率是什么|如何理解条件概率|P\s*\(\s*A\s*[|｜]\s*B\s*\)',label,re.I) and not re.search(r'全概率|独立|条件概率密度|连续型|条件分布|反向推断|后验|先验',label):
                head.update(text=head['cue'],localExample=True)
                return json.dumps(head,ensure_ascii=False)
            if not re.search(r'特征向量|特征值|eigen\s*(?:value|vector)',label,re.I):continue
            basic=re.search(r'什么是|是什么|定义|特征值和特征向量|特征值与特征向量|eigenvalues?\s*[,，/&]\s*eigenvectors?',label,re.I)
            symmetric=re.search(r'实对称|对称矩阵|正交对角化|symmetric matri',label,re.I)
            if (basic or symmetric) and not re.search(r'协方差|重数|主成分|特征方程|特征多项式|行列式|determinant|Jordan|polynomial|特征空间',label,re.I):
                head['text']=head['cue']
                head['localExample']=True
                return json.dumps(head,ensure_ascii=False)
    try:json.loads(text)
    except ValueError:
        # Never present a cut-off equation or proof to a student.
        return json.dumps({'action':'explain','title':'材料','cue':'原文关键短语','text':'未完成'},ensure_ascii=False)
    return text

def ask(data,usage=None):
    if data.get("vision") is False and data.get("images"):
        raise ValueError("仅文字模式不能发送画面。")
    if data.get("provider","custom") != "custom":
        return providers.ask(data,usage)
    builtin=data.get('endpoint')=='lyra:local'
    if builtin:
        endpoint,key=local_engine.target()
        data={**data,'endpoint':endpoint,'key':key,'model':'lyra'}
    target = urlsplit(data["endpoint"])
    host = target.hostname
    if not host or target.username is not None or target.query or target.fragment:
        raise ValueError("请填写不含密码和查询参数的完整接口地址。")
    local = host in ("localhost", "127.0.0.1", "::1")
    if target.scheme != "https" and not (local and target.scheme == "http"):
        raise ValueError("远程服务必须用 HTTPS。")
    if not local and data.get("remote") is not True:
        raise ValueError("尚未允许远程请求。")
    if not target.path.endswith("/chat/completions"):
        raise ValueError("地址应以 /chat/completions 结束。")
    model = data["model"].strip()
    if not model:
        raise ValueError("请填写模型名称。")
    content = [{"type":"text", "text":data["prompt"]}]
    images = data["images"]
    if len(images) > 2:
        raise ValueError("一次最多两张画面。")
    for image in images:
        if not image.startswith("data:image/jpeg;base64,"):
            raise ValueError("不支持的画面格式。")
        content.append({"type":"image_url","image_url":{"url":image}})
    payload = {"model":model, "messages":[{"role":"user","content":content if images else data["prompt"]}],"stream":False}
    if builtin:
        if data.get('guide') and images:
            payload["messages"][0]["content"]=content[1:]+content[:1]
        payload.update(temperature=0.13,max_tokens=(1150 if data.get("detail") else 510) if data.get("guide") else 900)
        if data.get("guide"):
            payload["repeat_penalty"]=1.1
            payload["stream"]=bool(data.get('teach') and not data.get('detail'))
            def variant(action,fields):
                return {"type":"object","properties":{"action":{"const":action},
                  **{key:{"type":"string"} for key in fields}},
                  "required":["action",*fields],"additionalProperties":False}
            schema={"oneOf":[variant("quiet",["topic"]),variant("explain",["cue","title","text","background","why","example"] if data.get("teach") else ["cue","title","text"])]}
            if data.get("detail"):
                form=schema["oneOf"][1]
                form["properties"]["concepts"]={"type":"array","minItems":1,"maxItems":8,"items":{
                  "type":"object","properties":{k:{"type":"string"} for k in ["quote","term","detail"]},
                  "required":["quote","term","detail"],"additionalProperties":False}}
                form["required"].append("concepts")
            if data.get("review"):
                schema={"type":"object","properties":{"check":{"type":"string"},"pass":{"type":"boolean"}},
                        "required":["check","pass"],"additionalProperties":False}
            payload["response_format"]={"type":"json_schema","json_schema":{"name":"lesson","strict":True,"schema":schema}}
        elif data.get('translate'):
            payload['temperature']=0
            number=min(6,max(1,int(data.get('lineCount',1))))
            payload["response_format"]={"type":"json_schema","json_schema":{"name":"subtitles","strict":True,
                "schema":{"type":"array","items":{"type":"string"},"minItems":number,"maxItems":number}}}
    headers = {"Content-Type":"application/json"}
    if data.get("key"):
        headers["Authorization"] = "Bearer " + data["key"]
    conn_cls = http.client.HTTPSConnection if target.scheme == "https" else http.client.HTTPConnection
    if host == "localhost" and target.scheme == "http":
        host = "127.0.0.1"
    conn = conn_cls(host, target.port, timeout=75)
    try:
        conn.request("POST",target.path,json.dumps(payload,ensure_ascii=False).encode(),headers)
        res = conn.getresponse()
        if res.status != 200:
            hint = {400:"检查模型是否支持图片，或切换为纯文本。",401:"请检查密钥。",403:"请检查接口权限。",
                    404:"请检查接口地址与模型名。",429:"请检查额度或稍后再试。"}.get(res.status,"请检查模型服务。")
            raise ValueError(f"模型返回 HTTP {res.status}。{hint}")
        if payload['stream'] and 'text/event-stream' in res.getheader('Content-Type',''):
            ticket=preview_key(data)
            try:return streamed_lesson(res,ticket)
            finally:
                with _preview_lock:_preview.pop(ticket,None)
        result = json.loads(res.read(2000000))
        text = result["choices"][0]["message"]["content"]
        if not isinstance(text,str) or not text.strip():
            raise ValueError("模型没有返回可显示的文字。")
        # Only forward nonnegative provider usage numbers, never the full provider response.
        raw=result.get('usage')
        if isinstance(raw,dict) and usage is not None:
            def count(value):
                return value if type(value)==int and 0<=value<2**53 else None
            incoming=count(raw.get('prompt_tokens'))
            outgoing=count(raw.get('completion_tokens'))
            total=count(raw.get('total_tokens'))
            details=raw.get('prompt_tokens_details')
            cached=count(details.get('cached_tokens')) if isinstance(details,dict) else None
            if total is None and None not in (incoming,outgoing):total=incoming+outgoing
            if total is not None:usage.update(total=total,input=incoming,output=outgoing,cached=cached)
        return text.strip()
    finally:
        conn.close()

class App(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send_data(self,status,content,typ="application/json"):
        if isinstance(content,dict):
            content=json.dumps(content,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type",typ+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(content)))
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")
        try:
            self.end_headers()
            self.wfile.write(content)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Pause, seek, navigation or stop can discard an in-flight response.
            self.close_connection=True

    def do_GET(self):
        path = self.path.split('?')[0]
        if self.headers.get("Host") != self.server.expected or path not in ASSETS:
            return self.send_data(404,{})
        asset = ROOT / ASSETS[path]
        raw = asset.read_bytes()
        if path=="/":
            raw=raw.replace(b"LOCAL_SESSION_TOKEN",TOKEN.encode()).replace(b'LYRA_THEME', theme())
        self.send_data(200,raw,{".html":"text/html",".css":"text/css",".js":"text/javascript",".jpg":"image/jpeg"}[asset.suffix])


    def do_POST(self):
        if (self.path not in ("/ask","/speech","/profile","/features","/materials","/bank","/appearance","/provision","/translate","/lesson-progress","/ui-ready","/read-slide") or self.headers.get("Host")!=self.server.expected or
                self.headers.get("Origin")!="http://"+self.server.expected or
                self.headers.get("X-Study-Session")!=TOKEN or
                self.headers.get_content_type()!="application/json"):
            return self.send_data(403,{"error":"会话已失效，请刷新。"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0 < n <= (46*1024**2 if self.path in ('/bank','/materials') else LIMIT):
                raise ValueError("请求过大，请减少附加内容。")
            data=json.loads(self.rfile.read(n))
            if not isinstance(data,dict):raise ValueError('无效请求。')
            if self.path=='/ui-ready':
                if getattr(self.server,'managed',False):
                    print('LYRA_PAGE',flush=True)
                out={'ok':True}
            elif self.path=='/lesson-progress':
                with _preview_lock:out=_preview.get(preview_key(data),{})
            elif self.path=='/provision':
                engine=bilingual.installer if data.get('kind')=='mt' else provision.installer
                out=engine.handle(data.get('op'))
            elif self.path=='/read-slide':out=slide.read(data)
            elif self.path=='/translate':
                out={'lines':bilingual.translate(data['lines'])}
            elif self.path=='/appearance':
                choice=data.get('theme')
                if choice not in ('dark','light'):raise ValueError('请选择深色或浅色。')
                with THEME_LOCK:
                    APPEARANCE.parent.mkdir(exist_ok=True)
                    tmp=APPEARANCE.with_suffix('.tmp')
                    tmp.write_bytes(choice.encode('ascii'))
                    tmp.replace(APPEARANCE)
                out={'theme':choice}
            elif self.path=='/materials':
                import grounding
                out=grounding.run(data)
            elif self.path=='/bank':
                import question_bank
                out=question_bank.run(data)
            elif self.path=='/features':out=dict(**local_engine.capabilities(),materials=True,translation=bilingual.ready(),ocr=slide.helper.is_file())
            elif self.path=='/speech':out={'text':local_engine.transcribe(data)}
            elif self.path=='/profile':out=local_engine.vault(data)
            else:
                usage={}
                out={"answer":ask(data,usage),"usage":usage}
        except (TimeoutError, socket.timeout):
            out={"error":"服务响应超时。请检查模型是否正在运行。"}
        except (json.JSONDecodeError, UnicodeError, TypeError, IndexError, KeyError, AttributeError):
            out={"error":"请求或响应格式不匹配。请核对服务商和模型 ID。"}
        except ValueError as exc:
            out={"error":str(exc)[:160]}
        except Exception:
            out={"error":"无法连接。请检查服务地址、网络及模型是否已启动。"}
        self.send_data(200,out)

def serve(port=18764):
    s=ThreadingHTTPServer(("127.0.0.1",port),App)
    s.expected="127.0.0.1:"+str(s.server_port)
    return s

def startup_check():
    """Verify the real HTTP routes on an ephemeral port without opening a browser."""
    import sys
    server=serve(0)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        for route in ASSETS:
            connection=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                connection.request('GET',route)
                response=connection.getresponse()
                contents=response.read()
                if response.status!=200 or not contents or (route=='/' and TOKEN.encode() not in contents):
                    raise RuntimeError('Failed to load '+route)
            finally:
                connection.close()
        print('Lyra OK | Python',sys.version.split()[0],sys.executable)
        print('HTTP OK |',local_engine.capabilities())
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)

if __name__=="__main__":
    import sys
    if sys.argv[1:]==['--check']:
        startup_check()
        sys.exit(0)
    if sys.argv[1:]==['--managed']:
        server=serve(0)
        server.managed=True
        def watch_launcher():
            try:
                sys.stdin.buffer.readline()
            finally:
                server.shutdown()
        threading.Thread(target=watch_launcher,daemon=True).start()
        try:
            print('LYRA_PORT',server.server_port,flush=True)
            server.serve_forever(poll_interval=0.15)
        finally:
            server.server_close()
            provision.installer.stop.set()
            bilingual.installer.stop.set()
            local_engine.shutdown()
        sys.exit(0)
    try:
        server=serve()
    except OSError:
        server=serve(0)
    url="http://"+server.expected+"/"
    print("Lyra 已启动  "+url+"\n关闭这个窗口即可停止本地服务。")
    desktop=ROOT/'desktop'/'Lyra.Study.exe'
    failed=threading.Event()
    def launch():
        if desktop.exists() and '--browser' not in sys.argv:
            try:
                proc=subprocess.Popen([str(desktop),url],cwd=desktop.parent)
                if proc.wait()==0:
                    server.shutdown()
                    return
            except OSError:
                pass
        if "--desktop" in sys.argv:
            failed.set()
            server.shutdown()
            return
        webbrowser.open(url)
    threading.Thread(target=launch,daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        provision.installer.stop.set()
        bilingual.installer.stop.set()
        local_engine.shutdown()
    if failed.is_set():
        sys.exit(1)

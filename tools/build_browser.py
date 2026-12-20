"""Build the self-contained desktop browser edition from the shared UI."""
import base64, json, hashlib, re
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
here=Path(__file__).resolve().parent
root=here.parent
src=root/'app'
out=root/'dist'
out.mkdir(exist_ok=True)
def read(n):return (src/n).read_text('utf8')
def region(s,x,y,new):
 a=s.index(x);b=s.index(y,a)
 return s[:a]+new+s[b:]
def encode(blob):return base64.b64encode(blob).decode()
html=read('index.html').replace('LYRA_THEME','dark')
html=region(html,'<link rel="stylesheet"','</head>','__STYLE__\n')
html=html.replace('</svg>Lyra</div>','</svg>Lyra <small>网页版 · 0.5.7</small></div>')
html=html.replace('<body>',"""<body>
<div id="startHelp">正在打开 Lyra… 如果一直停在这里，请把 HTML 保存到电脑，用 Chrome、Edge 或新版 Safari 打开。微信预览和 Internet Explorer 无法运行。</div>""")
html=html.replace('将视频拖到这里，或选择打开方式','拖入视频，或在浏览器播放网课后选择跟随窗口')
html=html.replace('连接视觉模型','连接 AI 模型').replace('体验示例','体验示例')
html=html.replace('仅发送文字，使用字幕或本机转写','仅发送文字，需要加载字幕')
html=html.replace('外部调用可能收费。测试只发送「请回复 OK」。应用设置会结束当前分析。','仅限允许浏览器直连的接口。密钥仅在此页使用，请在受信任且仍有安全更新的设备上操作。测试只发送「请回复 OK」，可能计费。切换设置会结束分析。')
html=html.replace('确认导入后由 Windows 账户加密保存','支持 CSV、JSON，关页后清除').replace('.pdf,.xlsx,.xls,.csv,.json','.csv,.json').replace('原卷或题库 · 每份不超过 32 MB','CSV 或 JSON 题库 · 每份不超过 32 MB').replace('允许本机保存并匹配','允许本页暂存并匹配')
html=html.replace('保存学习记忆</button>','本页保存</button>').replace('导出包含偏好','关页后本页记忆清空。导出包含偏好')
html=html.replace('中英对照</strong>','字幕回看</strong>')
html=html.replace('<div class="between line">','''<div id="compatInfo">本页可直接体验示例。加载视频和 SRT / VTT 字幕后可匹配部分离线知识卡。其他课程的 AI 讲解需连接模型。</div>
  <div class="between line">''',1)
import html as escape_html
credit=(root/'LICENSE.md').read_text('utf8')
html=html.replace('</footer>','</footer><details class="browserCredit"><summary>网页版说明与许可</summary><p>离线知识卡只匹配部分主题，不生成任意课程的讲解。网页版无本机语音识别和离线翻译。可加载双语字幕或单独授权所选模型翻译。题库和记忆仅本页有效，关页前可加密导出记忆。请勿在停止安全更新的设备上填写密钥或导入私人聊天。</p><pre>'+escape_html.escape(credit)+'</pre></details>')
ui=read('ui.js')

ui=region(ui,'const served=', 'const tasks=',"const served=true;\n")
ui=region(ui,'async function localCall(', 'function profileObject(','''function localCall(path,data={},signal){return browserCall(path,data,signal)}
''')
ui=region(ui,"    const res=await fetch('/ask'",'    const data=await res.json()',"""    const res=await browserAsk(body,ac.signal);
""")
ui=region(ui,"    const r=await fetch('/ask'",'    const data=await r.json()',"""    const r=await browserAsk(body,ac.signal);
""")
ui=ui.replace('const shell=window.chrome?.webview;','const shell=null;')
ui=region(ui,"    const link=w.document.createElement('link');","    w.document.title=","    w.document.head.append(document.querySelector('style').cloneNode(true));\n")
ui=ui.replace("if(!config){el('settingsBtn').onclick();return}","if(!config&&player?.subs?.length)config=subtitleGuide; if(!config){el('settingsBtn').onclick();return}")
ui=ui.replace("if(!a.target.builtin)return null;","if(!a.target.builtin)return null;")
ui=ui.replace("set('approve',stream?", "set('approve',config.offline?'开始本页匹配':stream?")
ui=ui.replace("if(config.vision===false){\n    set('scopeText'", "if(config.vision!==false&&!player)set('scopeText','所选窗口的课程画面、近期主题与反馈将发送给所选模型。请避免窗口中出现个人信息。');\n  if(config.vision===false){\n    set('scopeText'")

ui=ui.replace("""  const note=a.book?'':backgroundNote(a,words);""","""
  if(a.target.offline)return suggestOffline(a,words);
  const note=a.book?'':backgroundNote(a,words);""")
ui=ui.replace("function schedule(a,ms=2000){","function schedule(a,ms=2000){\n  if(a?.target?.offline)return;")
ui=ui.replace("p.subs=items;p.captioned=true;", "if(!config)config=subtitleGuide;\n    p.subs=items;p.captioned=true;")
ui=ui.replace("  stream=null;paused=false;demo=false;", "  if(config?.offline)config=null;\n  stream=null;paused=false;demo=false;")
ui=ui.replace("set('autoToggle',active?'结束分析':config?", "set('autoToggle',active?'结束分析':config?.offline?'开启离线讲解':config?")
ui=ui.replace("  if(active&&live.target.vision===false){", """  if(active&&live.target.offline){
    set('autoInfo','离线知识卡 · 仅本页匹配');set('tip','仅根据字幕匹配，不联网。');
    set('waitText','字幕中出现可匹配的知识点时，将显示对应的知识卡。更多内容请连接 AI 模型。');
    return;
  }
  if(active&&live.target.vision===false){""")
ui=ui.replace("  show('textRequirement',false);","""  for(const control of [el('budget'),document.querySelector('label[for=budget]'),el('costNote')])control.hidden=!!config.offline;
  if(config.offline)set('scopeText','用已加载的字幕匹配内置知识卡，例如条件概率、特征值和导数。不调用 AI，不发出网络请求。');
  show('textRequirement',false);""")
ui=ui.replace("show('send',draft.demo?freeDemo:!!config)","show('send',draft.demo?freeDemo:!!config&&!config.offline)").replace("):config?'发往 '+config.host","):config?.offline?'离线知识卡模式。可复制问题或在模型设置中连接 AI。':config?'发往 '+config.host")
ui=ui.replace("restore&&!config?.builtin?", "restore&&!config?.builtin&&!config?.offline?")
ui=ui.replace("仅发送文字，使用字幕或本机转写","仅发送文字，需要已加载的字幕").replace('仅使用字幕或本机转写','仅使用已加载的字幕')
ui=ui.replace("当前没有可读取的文字。请加载字幕、启用带音频的本机转写，或在模型设置中开启识图。","请先为本地视频加载 SRT / VTT 字幕。跟随外部窗口需要使用识图模型。").replace('字幕或本机转写','字幕').replace('、获准的本机转写文字','').replace('、启用本机转写','')
ui=ui.replace("  if(!navigator.mediaDevices?.getDisplayMedia)return issue('当前环境不支持共享。请用桌面版 Edge 或 Chrome 打开本地服务。');","  if(!navigator.mediaDevices?.getDisplayMedia)return issue('此浏览器不能共享窗口。可直接打开本地视频，或用电脑版 Chrome / Edge 打开本页。');")
ui=ui.replace("此窗口无法读取。可用项目中的 Browser.cmd 从浏览器跟随。","此窗口无法读取。")
ui=ui.replace("new Worker('/history.js')","new Worker(historyReaderURL)")
ui=ui.replace('无法打开本机读取器，请用新版 Lyra.exe 启动。','当前浏览器无法打开本地读取器。请改用新版浏览器。')
ui=ui.replace(r"(value||'').trim().split(/(?<=[。！？\n])/)",r"((value||'').trim().match(/[^。！？\n]+[。！？\n]?/g)||[])")
ui=ui.replace('  if(!config){el(\'settingsBtn\').onclick();return}',"  if(!config){el('settingsBtn').onclick();return}")
study=read('study.js')
study=region(study," const steps=el('firstSteps')",' const feed=el(',''' el('connect').onclick=()=>el('settingsBtn').click();
''')
bank=read('bank.js').replace('请关闭旧版并用 Lyra.exe 重新打开。','请刷新本页。').replace('本机题库','本页题库')
worker="const historyReaderURL=URL.createObjectURL(new Blob(["+json.dumps(read('history.js'),ensure_ascii=False)+"],{type:'text/javascript'}));"
scripts=[worker,(here/'browser.js').read_text('utf8'),ui,bank,read('appearance.js'),study,"el('startHelp').remove();"]
css=read('ui.css')
css+="""
.browserCredit{margin:2px auto 24px;width:90%;color:var(--muted);font-size:13px}.browserCredit pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}.browserCredit summary{cursor:pointer}
#startHelp{padding:15px;background:#fff4d6;color:#27271f}
#compatInfo{font-size:13px;margin:12px 0 6px;line-height:1.7;color:var(--muted)}
#settings .localActions{display:none} .brand small{font-size:12px;letter-spacing:0}
"""
csp="default-src 'none';style-src 'unsafe-inline';script-src "+' '.join("'sha256-"+encode(hashlib.sha256(s.encode()).digest())+"'" for s in scripts)+";worker-src blob:;img-src data: blob:;media-src blob:;connect-src https: http://localhost:* http://127.0.0.1:* http://[::1]:*;base-uri 'none';form-action 'none'"
html=html.replace('__STYLE__','<meta http-equiv="Content-Security-Policy" content="'+csp+'"><style>'+css+'</style>')
assert not any('</script' in s.lower() for s in scripts)
html=html.replace('</body>', ''.join('<script>'+s+'</script>' for s in scripts)+'</body>')
browser=out/'Lyra.html'
browser.write_text(html,'utf8',newline='\n')
notes="""Lyra 0.5.7 · 电脑浏览器版
加载本地视频和 SRT / VTT 字幕后，可在连接模型并授权时勾选「提前备课」。按播放进度预读字幕，关闭课程后清空。

在电脑上解压后，用 Chrome、Edge 或近期版本的 Safari 打开 Lyra.html。无法在微信预览中运行。无需安装 EXE 或 Python。
先点「体验示例」试用。播放本地课程可加载 SRT / VTT 字幕，点「开启离线讲解」，匹配部分内置知识卡。
网页版无本机语音转写和离线翻译，支持双语字幕或单独授权模型翻译。
要使用在线讲解，请在仍受安全更新的电脑上使用自己信任的接口，授权后先测试连接。服务需允许浏览器跨域调用，可能收费。不要关闭浏览器安全设置。
未在旧 Windows 或 macOS 实机上验证。旧系统建议仅试用离线功能。
"""
z=out/'Lyra-0.5.7-Browser.zip'
with ZipFile(z,'w',ZIP_DEFLATED) as bundle:
 bundle.write(browser,browser.name)
 bundle.write(root/'LICENSE.md','LICENSE.md')
 bundle.write(root/'THIRD_PARTY.md','THIRD_PARTY.md')
 bundle.writestr('README.txt',notes.encode('utf-8-sig'))
with ZipFile(z) as bundle:
 assert bundle.testzip() is None and bundle.read('Lyra.html')==browser.read_bytes()
checksum=out/'SHA256SUMS.txt'
lines=[]
for f in (browser,z):
 lines.append(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.name)
 print(f,f.stat().st_size)
checksum.write_text('\n'.join(lines)+'\n','ascii')

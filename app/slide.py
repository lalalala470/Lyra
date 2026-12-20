"""On-device reading of the selected video crop. No media files or logs."""
import subprocess, re, json, base64, threading
from pathlib import Path
helper=Path(__file__).parent/'desktop'/'SlideRead.exe'
lock=threading.Lock()
def classify(lines):
    def clean(t):
        t=re.sub(r'(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff。，！？])','',t)
        return t.strip()
    text=[(clean(row['text']),row['y']) for row in lines]
    merged=re.sub(r'\s','',' '.join(x for x,y in text)).lower()
    if re.search(r'扫码登录|二维码登录|密码登录|输入密码|请输入账号|短信登录|验证码|扫描二维码|用户协议和隐私|forgotpassword|signintocontinue|logintocontinue|跳过广告|广告剩余|支付密码|确认支付|视频选集|相关推荐',merged) or ('账号' in merged and '密码' in merged):
        return {'blocked':True}
    usable=[(x,y) for x,y in text if (len(re.findall(r'[a-zA-Z一-龥ぁ-ヿ가-힣]',x))>=3 or re.search(r'[∫∑=+λ]',x)) and not re.search(r'\d\s*[:：]\s*\d.*[/／]',x) and not re.search(r'免费|高清视|扫码|登录|哔哩|试看|bilibili|discovery|点击|订阅|一键三连|download app|关注我|弹幕|客户端',x,re.I)]
    bottom=[(x,y) for x,y in usable if y>=.76 and (len(re.findall(r'[一-龥ぁ-んァ-ヶ가-힣]',x))>=5 or len(x.split())>=4)]
    # A dense slide can extend to the bottom. Preserve its lines as slide material.
    if len(bottom)>3 or (len(usable)>7 and not any(y>.91 for x,y in bottom)):bottom=[]
    board='\n'.join(x for x,y in usable if (x,y) not in bottom and y>.04)[:1100]
    return {'caption':'\n'.join(x for x,y in sorted(bottom,key=lambda r:r[1]))[:600], 'board':board}
def read(data):
    img=data.get('image','')
    if not img.startswith('data:image/jpeg;base64,') or len(img)>4500000:raise ValueError('请使用课程视频画面。')
    b64=img.split(',',1)[1]
    if not base64.b64decode(b64,validate=True).startswith(b'\xff\xd8'):raise ValueError('无效画面。')
    with lock:
        r=subprocess.run([str(helper)],input=b64.encode()+b'\n',capture_output=True,timeout=6,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if r.returncode:raise ValueError('本机文字识别不可用，请加载字幕或开启声音。')
    return classify(json.loads(r.stdout))

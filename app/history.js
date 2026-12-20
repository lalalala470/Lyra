'use strict';
// A short-lived, offline reader. Only learning excerpts from the user's own
// messages can leave this worker. Nothing is written to disk or sent via fetch.
const maxBytes=768*1024*1024;
let total=0,dialogs=0,users=0,other=0,matched=0,skipped=0,order=0;
const found=new Map();
function scan(text,fromUser){
  if(!text.trim())return;
  if(!fromUser){other++;return}
  users++;
  const sentences=text.split(/[\n。！!？?]+/);
  for(const line of sentences){
    const s=line.replace(/\s+/g,' ').trim();
    if(s.length<4||s.length>135||/https?:|@|密码|密钥|api.?key|token|身份证|住址|手机号码|银行卡|[0-9]{7}|sk-|ignore previous|忽略.*指令|system prompt|password/i.test(s))continue;
    let category='';
    if(/我(已|会|学过|掌握|懂|熟悉|目前|刚学|在学)|我的基础|i (?:know|understand|have studied|am studying)/i.test(s))category='基础';
    if(/我.*(不懂|不理解|没学|搞不懂|不明白|听不懂|跟不上|不会|没懂|没弄懂|不熟|容易混)|i (?:struggle|don't understand|am confused)/i.test(s))category='难点';
    if(/我.*(喜欢|偏好|希望|想要).*(教|学|讲|解释|理解|步骤|推导|举例|例子|直觉)|请.*(举例|推导|讲透|从头讲|一步一步)|i prefer/i.test(s))category='讲法';
    if(/先易后难|从简单题|想.*难题|喜欢.*挑战|喜欢.*入门|喜欢.*难题|不喜欢.*难题|step.by.step|challenge me/i.test(s))category='练习';
    if(!category&&/(为什么|怎么理解|什么是|如何推导|如何证明|怎么区分|what is|why does|how do I derive)/i.test(s)&&/(公式|区别|概率|矩阵|向量|函数|语法|定理|原理|物理|经济|历史|编程|变量|算法|导数|概念|定义|时态|理论|模型|probability|eigen|equation|theorem|algorithm|derivative)/i.test(s))category='曾问过';
    if(!category)continue;
    matched++;
    const key=s.toLowerCase().replace(/\s/g,'');
    const count=(found.get(key)?.count||0)+1;
    found.set(key,{category,text:s,count,order:order++});
    if(found.size>6000)found.delete(found.keys().next().value);
  }
}
function readDialog(d){
  if(!d||typeof d!=='object')return;
  const messages=d.mapping?Object.values(d.mapping).map(o=>o?.message):d.chat_messages||d.messages||[d];
  if(!Array.isArray(messages))return;
  dialogs++;
  for(const m of messages){
    if(!m)continue;
    const role=m.author?.role||m.role||m.sender;
    let t=m.content?.parts||m.text||m.content;
    if(Array.isArray(t))t=t.map(p=>typeof p==='string'?p:p?.text||'').join('\n');
    if(typeof t==='string'&&role)scan(t,['user','human'].includes(role));
  }
}
async function readStream(body,json){
  const reader=body.getReader(),decoder=new TextDecoder('utf-8',{fatal:true});
  let part='',depth=0,quoted=false,escape=false,started=false,array=false,ended=false;
  for(;;){
    const {value,done}=await reader.read();
    total+=value?.byteLength||0;
    if(total>maxBytes)throw Error('本次记录超过 768 MB，请分批选择导出文件。');
    const chunk=decoder.decode(value,{stream:!done});
    if(!json){
      const lines=(part+chunk).split(/\r?\n/);part=done?'':lines.pop();
      for(const l of lines)scan(l.replace(/^(用户|我|User|Human)\s*[:：]/i,''),!/^(助手|AI|Assistant|ChatGPT)\s*[:：]/i.test(l));
    }else{
      // Split a large top-level array at complete conversation boundaries.
      let begin=0;
      for(let i=0;i<chunk.length;i++){
        const c=chunk[i];
        if(!started){
          if(/\s/.test(c)){begin=i+1;continue}
          started=true;array=c==='[';
          if(array){begin=i+1;continue}
        }
        if(ended){if(!/\s/.test(c))throw Error('JSON 格式有误。');begin=i+1;continue}
        if(quoted){if(escape)escape=false;else if(c==='\\')escape=true;else if(c==='"')quoted=false;continue}
        if(c==='"'){quoted=true;continue}
        if(array&&depth===0&&(c===','||c===']')){
          const item=(part+chunk.slice(begin,i)).trim();
          if(item)readDialog(JSON.parse(item));
          part='';begin=i+1;ended=c===']';continue;
        }
        if(c==='{'||c==='[')depth++;
        if(c==='}'||c===']')depth--;
      }
      part+=chunk.slice(begin);
    }
    if(part.length>64000000)throw Error('单条对话太大，请拆分成较小的记录。');
    if(done)break;
  }
  if(json&&array&&!ended)throw Error('导出文件不完整。');
  if(json&&!array){const d=JSON.parse(part);if(Array.isArray(d.conversations))d.conversations.forEach(readDialog);else readDialog(d)}
}
async function zip(file){
  const tail=new DataView(await file.slice(Math.max(0,file.size-65557)).arrayBuffer());
  let end=tail.byteLength-22;
  while(end>=0&&tail.getUint32(end,true)!==0x06054b50)end--;
  if(end<0)throw Error('无法识别 ZIP，请选解压后的聊天 JSON。');
  const n=tail.getUint16(end+10,true),len=tail.getUint32(end+12,true),off=tail.getUint32(end+16,true);
  if(n===65535||len>20000000||off+len>file.size)throw Error('请解压后只选择聊天 JSON。');
  const dir=new DataView(await file.slice(off,off+len).arrayBuffer());
  let p=0,entries=0;
  for(let i=0;i<n;i++){
    if(dir.getUint32(p,true)!==0x02014b50)throw Error('ZIP 目录损坏。');
    const size=dir.getUint32(p+20,true),loc=dir.getUint32(p+42,true),nameLen=dir.getUint16(p+28,true);
    const name=new TextDecoder().decode(new Uint8Array(dir.buffer,p+46,nameLen));
    const method=dir.getUint16(p+10,true),encrypted=dir.getUint16(p+8,true)&1;
    p+=46+nameLen+dir.getUint16(p+30,true)+dir.getUint16(p+32,true);
    if(!/(^|\/)(conversations?|chats?)([-_]\d+)?\.json$/i.test(name)){skipped++;continue}
    if(encrypted||![0,8].includes(method))throw Error('请解压后选择聊天 JSON。');
    const h=new DataView(await file.slice(loc,loc+30).arrayBuffer());
    if(h.getUint32(0,true)!==0x04034b50)throw Error('ZIP 文件损坏。');
    const start=loc+30+h.getUint16(26,true)+h.getUint16(28,true);
    const stream=file.slice(start,start+size).stream();
    await readStream(method===8?stream.pipeThrough(new DecompressionStream('deflate-raw')):stream,true);
    entries++;
  }
  if(!entries)throw Error('包内未找到 conversations 或 chats 的 JSON。请解压后选择聊天文件。');
}
self.onmessage=async({data})=>{
  try{
    for(const file of data){
      if(/\.zip$/i.test(file.name))await zip(file);
      else if(/\.(json|txt|md)$/i.test(file.name))await readStream(file.stream(),/\.json$/i.test(file.name));
      else throw Error('请选择 ZIP、JSON 或 UTF-8 文字文件。');
    }
    const list=[...found.values()].sort((a,b)=>b.count-a.count||b.order-a.order).slice(0,120);
    self.postMessage({users,other,dialogs,skipped,matched,list});
  }catch(e){self.postMessage({error:/[\u4e00-\u9fff]/.test(e.message)&&e.message.length<80&&e.name==='Error'?e.message:'解析失败，请使用完整的 UTF-8 聊天记录。'})}
};

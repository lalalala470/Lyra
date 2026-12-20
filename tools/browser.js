'use strict';
// Single-file build. All application routes stay in memory except explicitly authorized model calls.
const subtitleGuide=Object.freeze({host:'本页 · 字幕匹配',model:'离线知识卡',local:true,vision:false,offline:true});
const sessionBank={rows:[],revision:''};
function sheetRows(s){
 const lines=[],sep=s.split(/\r?\n/,1)[0].includes('\t')?'\t':',';
 let quote=false,field='',row=[];
 for(let i=0;i<=s.length;i++){
  const c=s[i]||'\n';
  if(c==='"'){
    if(quote&&s[i+1]==='"'){field+='"';i++}else quote=!quote;
  }else if(!quote&&(c===sep||c==='\n')){
    row.push(field.trim());field='';
    if(c==='\n'){if(row.some(Boolean))lines.push(row);row=[]}
  }else field+=c;
  if(lines.length>5001||row.length>500)throw Error('请分批导入，每次最多 5000 题。');
 }
 if(quote)throw Error('CSV 引号未闭合。');
 const head=lines.shift()||[];
 return lines.map(r=>Object.fromEntries(head.map((k,i)=>[k,r[i]||''])));
}
function readSheet(data){
 if(!['json','csv'].includes(data.ext))throw Error('浏览器版支持 CSV 和 JSON。');
 let text=new TextDecoder().decode(bytes(data.bytes));
 const parsed=data.ext==='csv'?sheetRows(text):JSON.parse(text);
 const raw=Array.isArray(parsed)?parsed:parsed.questions||[parsed];
 if(!Array.isArray(raw)||raw.length>5000)throw Error('每次可导入最多 5000 道题。');
 const names={exam:'考试|考试名称',course:'科目|课程|学科',year:'年份|学期',number:'题号|编号',tags:'考点|关键词|标签',level:'难度',source:'出处|来源|原卷链接',q:'题干|题目|question',answer:'答案|参考答案',why:'解析|解答',hint:'提示'};
 const rows=raw.map(r=>Object.fromEntries(Object.entries(names).map(([k,labels])=>{
   const v=[k,...labels.split('|')].map(name=>r?.[name]).find(x=>x!=null);
   return [k,(Array.isArray(v)?v.join('|'):String(v??'')).trim()];
 }))).filter(r=>r.q);
 if(!rows.length)throw Error('未识别题干，请参照模板中的列名。');
 return {rows};
}
async function browserCall(path,data,signal){
 if(path==='/features')return {audio:false,vision:false,translation:false,vault:false};
 if(path==='/appearance')return {};
 if(path==='/bank'){
   if(data.op==='load')return sessionBank;
   if(data.op==='parse')return readSheet(data);
   if(data.op==='save'&&data.revision===sessionBank.revision){
     if(data.rows.length>10000)throw Error('本页最多保留一万题。');
     sessionBank.rows=data.rows;sessionBank.revision+='.';return {revision:sessionBank.revision};
   }
 }
 if(path==='/ask')return requestModel(data,signal);
 throw Error('此功能需要新版 Windows 桌面端。');
}
async function requestModel(d,signal){
 const id=d.provider,model=d.model;
 if(!Object.hasOwn(services,id)||!model||d.images.length>2||d.images.some(x=>!x.startsWith('data:image/jpeg;base64,'))||(!d.vision&&d.images.length))throw Error('请检查模型设置与画面授权。');
 const url=new URL(d.endpoint);
 const local=['localhost','127.0.0.1','[::1]'].includes(url.hostname);
 if((!local&&(!d.remote||url.protocol!=='https:'))||(!['http:','https:'].includes(url.protocol))||url.username||url.password||url.hash||url.search)throw Error('请重新授权模型地址。');
 if(id!=='custom'&&(!d.key||url.href!==services[id].url.replace('{model}',model)))throw Error('请检查服务商和密钥。');
 const headers={'Content-Type':'application/json'};
 let body;const prompt=d.prompt,images=d.images;
 if(id==='claude'){
   headers['x-api-key']=d.key;headers['anthropic-version']='2026-10-21';
   headers['anthropic-dangerous-direct-browser-access']='true';
   const content=images.map(x=>({type:'image',source:{type:'base64',media_type:'image/jpeg',data:x.split(',')[1]}}));
   content.push({type:'text',text:prompt});body={model,max_tokens:d.guide?1600:3072,messages:[{role:'user',content}]};
 }else if(id==='gemini'){
   headers['x-goog-api-key']=d.key;
   const parts=images.map(x=>({inlineData:{mimeType:'image/jpeg',data:x.split(',')[1]}}));
   parts.push({text:prompt});body={contents:[{role:'user',parts}]};
   if(d.guide)body.generationConfig={responseMimeType:'application/json'};
 }else{
   if(d.key)headers.Authorization='Bearer '+d.key;
   const content=images.map(url=>({type:'image_url',image_url:{url}}));content.push({type:'text',text:prompt});
   body={model,messages:[{role:'user',content:images.length?content:prompt}],stream:false};
   if(d.guide&&id==='deepseek')body.thinking={type:'disabled'};
   if(d.guide&&['deepseek','openai'].includes(id))body.response_format={type:'json_object'};
 }
 let result;
 try{
   const r=await fetch(url.href,{method:'POST',mode:'cors',credentials:'omit',referrerPolicy:'no-referrer',cache:'no-store',redirect:'error',headers,body:JSON.stringify(body),signal});
   if(!r.ok)throw Error('HTTP '+r.status);
   result=await r.json();
 }catch(err){
   if(signal?.aborted)throw err;
   if(/^HTTP \d+$/.test(err.message))throw Error('模型接口返回 '+err.message+'，请检查密钥、模型 ID 和额度。');
   throw Error('接口未响应，可能不允许浏览器直连。请检查网络或选择允许跨域的服务。');
 }
 const answer=id==='gemini'?result.candidates?.[0]?.content?.parts?.filter(p=>!p.thought).map(p=>p.text).join(''):
   id==='claude'?result.content?.filter(p=>p.type==='text').map(p=>p.text).join(''):result.choices?.[0]?.message?.content;
 if(typeof answer!=='string'||!answer.trim())throw Error('模型没有返回文字。');
 const u=result.usageMetadata||result.usage||{};
 const input=u.prompt_tokens??u.promptTokenCount??(u.input_tokens+(u.cache_read_input_tokens||0)+(u.cache_creation_input_tokens||0));
 const output=u.completion_tokens??u.output_tokens??(u.candidatesTokenCount+(u.thoughtsTokenCount||0));
 const total=u.total_tokens??u.totalTokenCount??(input+output);
 return {answer:answer.trim(),usage:{input,output,total,cached:u.cachedContentTokenCount??u.cache_read_input_tokens??u.prompt_tokens_details?.cached_tokens}};
}
async function browserAsk(body,signal){
 try{const value=await requestModel(body,signal);return {ok:true,json:async()=>value}}
 catch(e){return {ok:false,json:async()=>({error:e.message})}}
}
function suggestOffline(a,words){
 const cue=words.slice(0,160);
 const title=/LU\s*(decomposition|分解)/i.test(cue)?'LU 分解':/条件概率|conditional probability/i.test(cue)?'如何理解条件概率':cue;
 const context={...a,target:{builtin:true}};
 const card=workedExample({cue,title},context);
 if(card&&a.feedback.get(card.title)!=='已理解'&&!alreadyKnown(a.memory,card)){
   card.background=backgroundNote(a,cue);card.at=Date.now();
   if(addCard(card))set('origin','离线知识卡 · 字幕匹配');
 }
}

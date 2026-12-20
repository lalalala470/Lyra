'use strict';
(()=>{
const fields=['exam','course','year','number','tags','source','level','q','answer','hint','why'];
let rows=[],version='',batch=[],active=-1,job=0,busy=false,loaded=false;
const status=t=>set('bankStatus',t);
function imageFor(id,url){
  if(url?.startsWith('data:image/jpeg;base64,')){el(id).src=url;show(id)}
  else{el(id).removeAttribute('src');show(id,false)}
}
const norm=s=>String(s||'').toLowerCase().replace(/[\s·、，,。()（）]/g,'');
const depth=s=>/难|挑战|hard|高级|进阶/.test(s)?2:/基础|easy|入门|简单/.test(s)?0:1;
function privateMatch(c,level,scope){
  const label=norm(c.title+' '+c.cue+' '+(c.subject||''));
  const wanted=scope==='other'?norm(el('examName').value):scope;
  if(!wanted)return;
  const needle=norm(course());
  const scoreLevel=level==='hard'?2:level==='guided'?0:1;
  let best=null,score=-1;
  for(const row of rows){
    const exam=norm(row.exam),year=norm(row.year),courseName=norm(row.course);
    if(scope==='other'&&![exam,exam+year,year+exam].includes(wanted))continue;
    if(scope!=='other'&&scope!=='any'&&exam!==norm('MIT '+scope)&&exam!==scope)continue;
    const matched=row.tags.split(/[|；;，,、\n]/).map(x=>x.trim()).filter(x=>norm(x).length>1&&label.includes(norm(x))).sort((a,b)=>b.length-a.length);
    if(!matched.length)continue;
    const points=Math.min(12,matched[0].length)+matched.length*3+(needle&&courseName&&needle.includes(courseName)?10:0)-Math.abs(depth(row.level)-scoreLevel)*3;
    if(points>score){best={row,point:matched[0]};score=points}
  }
  if(!best)return;
  const {row:r,point}=best;
  const solution=[r.answer,r.why].filter(Boolean).join('\n')||(r.answerImage?'见原答案页。':'该题未附答案，请核对原卷。');
  return [null,r.number,0,0,null,point,r.q||'请看原卷题图。',r.hint,solution,null,'在下方写出推理，再与原卷答案对照。','',r];
}
globalThis.matchMyBank=privateMatch;
globalThis.styleSource=(r)=>{
  imageFor('paperScan',r?.image);imageFor('answerScan',r?.answerImage);
  show('paper',!r);show('keyPDF',!r);
  set('examBadge',r?'我的题库':'配套真题');
  set('credit',r?'来源由导入者确认，Lyra 未核验 · '+r.source:'请确认题目来源。');
};
function render(){
  set('bankLabel',rows.length?'我的题库 · '+rows.length:'导入题库');
  const list=el('myItems');list.textContent='';
  const key=norm(el('bankSearch').value);
  let count=0;
  for(const row of rows){
    if(key&&!norm([row.tags,row.exam,row.year,row.number,row.course,row.q].join(' ')).includes(key))continue;
    if(++count>100){list.append('仅显示前 100 条，输入关键词缩小范围。');break}
    const d=document.createElement('div'),b=document.createElement('button'),title=document.createElement('span');
    title.textContent=[row.exam,row.year,row.number,row.tags,row.q.slice(0,42)].filter(Boolean).join(' · ');
    b.textContent='删除';
    b.onclick=async()=>{if(!busy&&confirm('从本机题库删除这道题？'))await save(rows.filter(x=>x!==row))};
    d.append(title,b);list.append(d);
  }
  if(count===0)list.textContent='暂时没有题目。';
}
function rematch(){
  if(cards.length&&!demo&&!practice&&!exercise?.pinned)offerTask(cards[0]);
}
async function save(next){
  if(busy||!loaded)return;
  busy=true;
  try{
    const r=await localCall('/bank',{op:'save',revision:version,rows:next});
    version=r.revision;rows=next;render();rematch();return true;
  }catch(e){status(e.message)}
  finally{busy=false}
}
async function loadBank(){
  if(!served||busy)return;
  busy=true;
  try{
    const r=await localCall('/bank',{op:'load'});
    rows=r.rows;version=r.revision;loaded=true;render();rematch();status('');
  }catch(e){loaded=false;status('无法载入题库，请关闭旧版并用 Lyra.exe 重新打开。')}
  finally{busy=false}
}
function resetPreview(){
  ++job;batch=[];active=-1;
  el('bankConfirm').checked=false;set('bankPick','');show('bankDraft',false);
  for(const k of fields)el('bank_'+k).value='';
  for(const k of ['bankImage','bankAnswer'])imageFor(k,'');
  el('parseBank').disabled=false;
}
function edit(idx){
  if(!batch[idx])return;
  active=idx;const r=batch[idx];
  for(const k of fields)el('bank_'+k).value=r[k]||'';
  imageFor('bankImage',r.image);imageFor('bankAnswer',r.answerImage);
  el('bankPick').selectedIndex=idx;
}
for(const k of fields)el('bank_'+k).oninput=()=>{
  if(batch[active])batch[active][k]=el('bank_'+k).value.trim();
  el('bankConfirm').checked=false;
};
el('bankButton').onclick=()=>{
  if(!served)return issue('请用 Lyra.exe 导入。');
  if(pip)pip.close();
  el('bankDialog').showModal();if(!loaded)loadBank();else render();
};
el('bankDialog').addEventListener('close',()=>{
  resetPreview();el('bankFile').value=el('answerFile').value=el('answerPage').value='';
  show('pdfSetup',false);el('bankPage').value='1';status('');
});
el('bankReload').onclick=loadBank;
el('bankSearch').oninput=render;
el('bankPick').onchange=()=>edit(el('bankPick').selectedIndex);
el('bankFile').onchange=()=>{
  resetPreview();status('');
  el('bankPage').value='1';el('answerPage').value='';el('answerFile').value='';
  show('pdfSetup',/\.pdf$/i.test(el('bankFile').files[0]?.name||''));
};
for(const k of ['answerFile','answerPage','bankPage'])el(k).onchange=resetPreview;
el('bankTemplate').onclick=()=>{
  const a=document.createElement('a');
  const uri=URL.createObjectURL(new Blob(['\ufeff考试,科目,年份,题号,考点,难度,题干,答案,解析,提示,出处\r\n'],{type:'text/csv;charset=utf-8'}));
  a.href=uri;a.download='Lyra-官方题库模板.csv';a.click();setTimeout(()=>URL.revokeObjectURL(uri),12000);
};
async function parse(file,page){
  if(!file||file.size>32*1024*1024)throw Error('请选择 32 MB 以内的试题文件。');
  return localCall('/bank',{op:'parse',ext:file.name.split('.').pop().toLowerCase(),page,bytes:b64(await file.arrayBuffer())});
}
el('parseBank').onclick=async()=>{
  resetPreview();const stamp=job;
  const f=el('bankFile').files[0],second=el('answerFile').files[0],pg=Number(el('bankPage').value),ans=Number(el('answerPage').value);
  el('parseBank').disabled=true;status('正在本机解析…');
  try{
    const read=await parse(f,pg);
    if(stamp!==job)return;
    const a=read.image&&ans?await parse(second||f,ans):null;
    if(stamp!==job)return;
    if(a&&!a.image)throw Error('答案页请选择 PDF。');
    batch=read.rows||[{exam:'',course:course(),year:'',number:'第 '+pg+' 页',tags:'',source:'',level:'',q:'',answer:'',why:'',hint:'',image:read.image,answerImage:a?.image||''}];
    for(const [i,r] of batch.entries()){
      const op=document.createElement('option');op.textContent=(i+1)+' · '+[r.number,r.tags,r.q].join(' ').slice(0,65);el('bankPick').append(op);
    }
    set('bankCount',read.image?'原卷共 '+read.pages+' 页，本次收录第 '+pg+' 页。':'将导入 '+batch.length+' 道题，请核对并补齐标注。');
    edit(0);show('bankDraft');status('尚未保存。请检查下方预览。');
  }catch(e){if(stamp===job)status(e.message)}
  finally{if(stamp===job)el('parseBank').disabled=false}
};
el('fillBank').onclick=()=>{
  for(const r of batch)for(const k of ['exam','course','year','source'])if(!r[k])r[k]=batch[active][k];
  el('bankConfirm').checked=false;status('已补齐空项，请核对。');
};
el('commitBank').onclick=async()=>{
  const fail=msg=>{status(msg);el('bankStatus').scrollIntoView({block:'center'})};
  if(!batch.length||busy||!loaded)return fail('请先载入本机题库并预览新题。');
  const idx=batch.findIndex(r=>!r.source||!r.exam||!r.tags.split(/[|；;，,、]/).some(k=>norm(k).length>1)||!r.number||!(r.q||r.image));
  if(idx>=0){edit(idx);return fail('第 '+(idx+1)+' 条缺少考试、题号、考点、出处或题干，请补齐。')}
  if(!el('bankConfirm').checked)return fail('请先核对来源并允许保存。');
  const id=r=>JSON.stringify([r.exam,r.year,r.number,r.source,r.q]);
  const known=new Set(rows.map(id)),extra=batch.filter(r=>{const k=id(r);if(known.has(k))return false;known.add(k);return true});
  if(!extra.length)return fail('题库已包含本批题目。');
  if(await save(rows.concat(extra))){
    resetPreview();status('已导入 '+extra.length+' 题。讲到对应考点时自动匹配。');
  }
};
for(const id of ['paperScan','answerScan','bankImage','bankAnswer'])el(id).onclick=()=>{
  const host=el(id).ownerDocument;
  const d=host.createElement('dialog'),img=host.createElement('img'),exit=host.createElement('button');
  d.className='zoomPage';exit.textContent='关闭原页';exit.onclick=()=>d.close();img.src=el(id).src;
  d.append(exit,img);host.body.append(d);d.addEventListener('close',()=>d.remove());d.showModal();
};
loadBank();
})();

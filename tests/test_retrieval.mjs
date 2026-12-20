import fs from 'node:fs';
import vm from 'node:vm';
const src=fs.readFileSync(new URL('../app/ui.js',import.meta.url),'utf8');
function block(a,b){
  const start=src.indexOf(a), end=src.indexOf(b,start+1);
  if(start<0||end<0)throw Error(a);
  return src.slice(start,end);
}
const code=[block('const uiNoise=', '\n'),block('const fillerTerms=', 'function showBook('),block('function wrongArithmetic(', 'function verifiedPrinciple(')].join('\n');
const overreach=vm.runInNewContext(code+'; unsupportedInference');
if(!overreach('控制变量实验','因此光照是主要原因。')||overreach('控制变量实验','这并不代表光照是主要原因。'))throw Error('causal scope');
const check=vm.runInNewContext(code+'\n(async function(ok){'+
"  const pages=[\n    '史料中的私人日记可以证明作者当时写下某种看法，但不一定证明记述的事件确实发生。比较独立来源可以帮助判断。',\n    'The past perfect tense puts one event before another past event. The earlier event uses had and a past participle.',\n    '递归函数必须有终止条件，并且每次递归调用都要更接近这个条件，才有机会返回。',\n    '控制变量实验只改变光照强度，保持温度和水量相同，才能比较光照对蒸发速度的影响。',\n    '音乐节奏中切分音改变重音位置，使原本较弱的拍子听起来更突出。',\n    '音楽のリズムと拍子を比較すると、小節ごとの強拍の位置が分かる。',\n    'If a lender and a borrower trade, investors may earn a return. Borrowers still have risks.'\n  ].map((text,i)=>({n:i+1,text}));\n  const cases=['私人日记能不能当成可靠的史料？','How does the past perfect tense relate two events?','为什么递归函数没有终止条件就会出错？','改变光照强度时为什么要控制变量？','切分音改变了什么重音位置？','音楽のリズムと拍子の関係は？','Investors have money, borrowers need money. Can both benefit from a trade?'];\n  const b=await indexBook(pages,'test','页');\n  for(const [i,q] of cases.entries()){\n    const r=matchBook(b,q);ok(r?.page===i+1,'match '+i+' actual '+r?.page);\n    ok(r.text===pages[i].text,'excerpt');\n    const out=consult('input',r,q);ok(out.includes(r.text)&&!out.includes(pages[(i+1)%pages.length].text),'isolation');\n  }\n  for(const s of ['视频选集 登录 注册 扫码登录','扫码登录 账号密码','行列式的余子式展开','今天我们学习一个问题。'])ok(!matchBook(b,s),'reject '+s);\n  ok(wrongArithmetic('10×90=901')&&wrongArithmetic('4/0=2')&&!wrongArithmetic('3300/50=66'),'math');\n"+
'})',{setTimeout});
await check((x,s)=>{if(!x)throw Error(s)});
console.log('PASS subject retrieval, unrelated material, snippet isolation and arithmetic');

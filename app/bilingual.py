"""Independent, CPU-only English subtitles. No network or transcript storage."""
import json, sys, os, re, threading
from pathlib import Path
from provision import Installer, ROOT, name
items=json.loads(Path(__file__).with_name('mt_files.json').read_text('utf8'))
installer=Installer(ROOT/'bilingual',items)
_lock=threading.Lock()
_engine=None

def ready():
    root=installer.root
    return (root/'installed.v1').is_file() and all((root/name(x)).is_file() for x in items if x[3]=='mt') and (root/'ctranslate2/ctranslate2.dll').is_file()

def load():
    global _engine
    if _engine is not None:return _engine
    if not ready():raise ValueError('请先在模型设置下载英译中组件。')
    root=installer.root.resolve()
    sys.path.append(str(root))
    import sentencepiece as sp,ctranslate2 as ct
    encoder=sp.SentencePieceProcessor(model_proto=(root/'source.spm').read_bytes())
    decoder=sp.SentencePieceProcessor(model_proto=(root/'target.spm').read_bytes())
    # In-memory loading also supports installations under non-ASCII paths.
    files={x:(root/x).read_bytes() for x in ('config.json','shared_vocabulary.json','model.bin')}
    model=ct.Translator('en-zh',files=files,device='cpu',compute_type='int8',intra_threads=2,inter_threads=1)
    _engine=encoder,decoder,model
    return _engine

terms={
 'real symmetric matrix':'实对称矩阵','symmetric matrix':'对称矩阵','positive definite matrix':'正定矩阵','identity matrix':'单位矩阵',
 'matrix multiplication':'矩阵乘法','linear algebra':'线性代数','eigenvalues?':'特征值','eigenvectors?':'特征向量',
 'eigenspace':'特征空间','orthogonal diagonalization':'正交对角化','singular values?':'奇异值','linear transformation':'线性变换',
 'conditional probability':'条件概率','conditional probabilities':'条件概率','joint probability':'联合概率','sample space':'样本空间',
 'random variables?':'随机变量','probability distribution':'概率分布','expected value':'期望值','standard deviation':'标准差',
 'covariance matrix':'协方差矩阵','time series':'时间序列','discount rate':'贴现率','compound interest':'复利','net present value':'净现值',
 'present perfect tense':'现在完成时','simple past tense':'一般过去时','binary search':'二分查找','time complexity':'时间复杂度',
 'kinetic energy':'动能','potential energy':'势能','electric field':'电场','opportunity cost':'机会成本','supply and demand':'供求关系'}
pattern=re.compile(r'\b('+'|'.join(terms)+r')\b',re.I)
def translate(lines):
    if not isinstance(lines,list) or not 1<=len(lines)<=8 or not all(isinstance(x,str) and 0<len(x)<=1600 for x in lines):
        raise ValueError('字幕长度异常。')
    with _lock:
        src,dst,model=load()
        inputs,ids=[],[]
        marks=[{} for _ in lines]
        for index,line in enumerate(lines):
            def substitution(m):
                d=marks[index]
                token='X'+str(len(d)+1)
                d[token]=next(v for k,v in terms.items() if re.fullmatch(k,m[0],re.I))
                return token
            if not re.search(r'\bX\s*\d',line,re.I) and len(pattern.findall(line))<=8:
                line=pattern.sub(substitution,line)
            for phrase in re.split(r'(?<=[.!?])\s+(?=[A-Z])',line.strip()):
                tokens=src.encode(phrase,out_type=str)
                for start in range(0,len(tokens),160):
                    inputs.append(tokens[start:start+160]+['</s>'])
                    ids.append(index)
        result=['']*len(lines)
        for j in range(0,len(inputs),6):
            outputs=model.translate_batch(inputs[j:j+6],beam_size=3,max_decoding_length=220,no_repeat_ngram_size=5)
            for i,r in enumerate(outputs):
                result[ids[j+i]]+=dst.decode(r.hypotheses[0]).strip()
        for i,text in enumerate(result):
            missing=[]
            for k,v in marks[i].items():
                text,n=re.subn('X'+r'\s*'+k[1:]+r'(?!\d)',v,text,flags=re.I)
                if not n:missing.append(v)
            if '特征值' in text and re.search(r'\b(?:is|are) real\b',lines[i],re.I):
                text=re.sub('是(?:真实的|真正的|实际的)','是实数',text)
            text=re.sub(r'(?<=[\u3400-\u9fff])[,，]\s*','，',text)
            if missing:text+='（术语：'+'、'.join(missing)+'）'
            text=re.sub(r'([\u3400-\u9fff])\s+([\u3400-\u9fff])',r'\1\2',text)
            text=re.sub(r'\s*\?$', '？',text)
            basic=re.fullmatch(r'what is the conditional probability of ([A-Z]) given ([A-Z])\s*\?',lines[i].strip(),re.I)
            if basic:text=f'已知 {basic[2]} 发生，{basic[1]} 发生的条件概率是多少？'
            result[i]=text
        return result

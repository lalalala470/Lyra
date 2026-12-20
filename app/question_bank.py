"""Local-only question imports. No network, remote paths, macros or formula execution."""
import base64, csv, io, json, sys, threading, zipfile, secrets
from pathlib import Path
import local_engine
sys.path.insert(0,str(Path(__file__).parent/'vendor'))
STORE=local_engine.VAULT.parent/'questions.dat'
LOCK=threading.Lock()
FIELDS={
 'exam':('考试','考试名称','exam','test'),'course':('课程','学科','科目','course','subject'),
 'year':('年份','year','学期'),'number':('题号','number','id'),
 'tags':('考点','知识点','tags','topic','关键词'),'level':('难度','level','difficulty'),
 'q':('题目','题干','question','q'),'answer':('答案','参考答案','answer'),
 'why':('解析','解答','explanation','solution'),'hint':('提示','hint'),
 'source':('出处','来源','原卷链接','source','url')}
def normalize(item):
    obj={str(k).lower().strip():v for k,v in item.items()}
    result={}
    for key,names in FIELDS.items():
        value=next((obj[n] for n in names if n in obj),'')
        if isinstance(value,list):value='|'.join(map(str,value))
        val=str(value if value is not None else '').strip()
        if len(val)>(12000 if key in ('q','answer','why') else 480):raise ValueError('单题字段过长，请分段整理。')
        result[key]=val
    return result

def rows(sheet):
    head=None
    for line in sheet:
        if not any(x is not None and str(x).strip() for x in line):continue
        if head is None:
            head=list(line)
            if not any(str(h).lower().strip() in FIELDS['q'] for h in head):break
        else:yield dict(zip(head,line))

def items(blob,ext):
    buf=io.BytesIO(blob)
    if ext=='xlsx':
        import openpyxl
        with zipfile.ZipFile(buf) as z:
            if sum(e.file_size for e in z.infolist())>100000000:raise ValueError('表格解压后超过 100 MB。')
        book=openpyxl.load_workbook(buf,read_only=True,data_only=True,keep_links=False)
        try:
            for ws in book.worksheets:
                if (ws.max_row or 0)>100000 or (ws.max_column or 0)>500:raise ValueError('表格过大，请先删除多余的空行和空列。')
                yield from rows(ws.iter_rows(values_only=True))
        finally:book.close()
    elif ext=='xls':
        import xlrd
        b=xlrd.open_workbook(file_contents=blob, on_demand=True)
        try:
            for ws in b.sheets():yield from rows(ws.row_values(i) for i in range(ws.nrows))
        finally:b.release_resources()
    elif ext in ('csv','json'):
        try:s=blob.decode('utf-8-sig')
        except UnicodeError:s=blob.decode('gb18030')
        if ext=='csv':yield from rows(csv.reader(io.StringIO(s),delimiter='\t' if '\t' in s.splitlines()[0] else ','))
        else:
            data=json.loads(s)
            if isinstance(data,dict):data=data.get('questions',[data])
            if not isinstance(data,list):raise ValueError('JSON 需要题目数组。')
            yield from data
    else:raise ValueError('支持 PDF、XLSX、XLS、CSV 和 JSON。')

def render(blob,page):
    import pypdfium2 as pdf
    with pdf.PdfDocument(blob) as doc:
        if page<1 or page>len(doc):raise ValueError('页码超出范围。')
        p=doc[page-1]
        try:
            w,h=p.get_size()
            bmp=p.render(scale=min(2.4,1750/max(w,h)))
            out=io.BytesIO()
            bmp.to_pil().convert('RGB').save(out,format='JPEG',quality=88)
            return {'pages':len(doc),'image':'data:image/jpeg;base64,'+base64.b64encode(out.getvalue()).decode()}
        finally:p.close()

def run(data):
    with LOCK:
        op=data.get('op')
        if op=='parse':
            try:
                blob=base64.b64decode(data['bytes'],validate=True)
                if len(blob)>32*1024**2:raise ValueError('文件不能超过 32 MB。')
                if data['ext']=='pdf':return render(blob,int(data['page']))
                out=[]
                for item in items(blob,data['ext']):
                    if len(out)>=5000:raise ValueError('单批最多 5000 题。')
                    if not isinstance(item,dict):raise ValueError('请使用题目记录数组。')
                    row=normalize(item)
                    if row['q']:out.append(row)
                if not out:raise ValueError('未发现题目列，请参考模板中的列名。')
                return {'rows':out}
            except Exception as e:
                if isinstance(e,ValueError) and str(e).endswith('。'):raise
                raise ValueError('无法解析此文件。请检查文件类型、加密状态或表头。') from None
        old=json.loads(local_engine.protect(STORE.read_bytes(),True)) if STORE.exists() else {'revision':'','rows':[]}
        if op=='load':return old
        if op!='save' or data.get('revision')!=old['revision']:raise ValueError('另一窗口已更新题库，请重新载入。')
        entries=data['rows']
        if not isinstance(entries,list) or len(entries)>10000:raise ValueError('本机题库最多保留一万题。')
        for row in entries:
            if not isinstance(row,dict) or set(row)-set(FIELDS)-{'image','answerImage'}:raise ValueError('题库字段无效。')
            if not all(isinstance(v,str) for v in row.values()):raise ValueError('题库内容无效。')
            if not row.get('tags') or not row.get('source') or not (row.get('q') or row.get('image')):raise ValueError('每题都需要考点、出处和题干或题图。')
            for k in ['image','answerImage']:
                if row.get(k) and not row[k].startswith('data:image/jpeg;base64,'):raise ValueError('只允许本机生成的题图。')
        rev=secrets.token_hex(16)
        raw=json.dumps({'revision':rev,'rows':entries},ensure_ascii=False).encode()
        if len(raw)>40*1024**2:raise ValueError('题库超过 40 MB，请删除不再使用的题。')
        STORE.parent.mkdir(exist_ok=True,parents=True)
        tmp=STORE.with_suffix('.tmp')
        tmp.write_bytes(local_engine.protect(raw))
        tmp.replace(STORE)
        return {'revision':rev}

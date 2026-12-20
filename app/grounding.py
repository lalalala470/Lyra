"""Local course handouts. Network input is a lecture number, never a URL."""
import base64, hashlib, io, json, re, urllib.request, zipfile
from pathlib import Path
from question_bank import LOCK

CATALOG = json.loads(Path(__file__).with_name('lectures.json').read_text('utf8'))
LIMIT = 32 * 1024**2


def lecture(number):
    item = next((x for x in CATALOG if x['number'] == number), None)
    if not item or not item['url'].startswith('https://ocw.mit.edu/'):
        raise ValueError('请选择有公开讲义的课次。')
    try:
        with urllib.request.urlopen(item['url'], timeout=20) as response:
            data = response.read(LIMIT + 1)
    except OSError:
        raise ValueError('无法读取 MIT 讲义，可直接导入本地 PDF。') from None
    if hashlib.sha256(data).hexdigest() != item['hash']:
        raise ValueError('官方文件已变化，暂不加载，请核实版本。')
    return data


def pdf_pages(raw):
    import pypdfium2 as pdf
    with pdf.PdfDocument(raw) as doc:
        if len(doc) > 600:
            raise ValueError('请按章节拆分，单次不超过 600 页。')
        for index in range(len(doc)):
            page = doc[index]
            tp = page.get_textpage()
            try:
                yield index+1, tp.get_text_bounded()
            finally:
                tp.close()
                page.close()


def slides(raw):
    from defusedxml.ElementTree import fromstring
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(i.file_size for i in z.infolist()) > 160*1024**2:
            raise ValueError('演示文件过大，请按章节拆分。')
        rel = {x.get('Id'): x.get('Target', '') for x in
               fromstring(z.read('ppt/_rels/presentation.xml.rels')) if not x.get('TargetMode') == 'External'}
        order = fromstring(z.read('ppt/presentation.xml')).findall('./{*}sldIdLst/{*}sldId')
        if len(order) > 600:
            raise ValueError('请按章节拆分，单次不超过 600 页。')
        for n, slide in enumerate(order, 1):
            key = next((v for k, v in slide.attrib.items() if k.endswith('}id')), '')
            path = rel.get(key, '').removeprefix('/ppt/')
            if re.fullmatch(r'slides/slide\d+\.xml', path):
                root = fromstring(z.read('ppt/'+path))
                yield n, '\n'.join(''.join(t.text or '' for t in p.findall('.//{*}t'))
                                   for p in root.findall('.//{*}p'))


def run(data):
    if data.get('catalog'):
        return {'items': [{'number':x['number'],'name':x['name']} for x in CATALOG]}
    kind = data.get('kind')
    if kind not in ('pdf','pptx'):
        raise ValueError('只支持 PDF 或 PPTX。')
    raw = lecture(data['lecture']) if 'lecture' in data else base64.b64decode(data['file'],validate=True)
    if len(raw) > LIMIT:
        raise ValueError('请上传不超过 32 MB 的单个文件。')
    rows, total = [], 0
    try:
        with LOCK:
            for n, text in (slides if kind=='pptx' else pdf_pages)(raw):
                text = text.replace('\x00','').strip()
                total += len(text)
                if total > 1200000:
                    raise ValueError('资料过长，请只选当前章节。')
                if text:
                    rows.append({'n':n,'text':text})
    except ImportError:
        raise ValueError('未安装资料读取组件，请安装 requirements.txt 中的依赖或改为粘贴文字。') from None
    except ValueError:
        raise
    except Exception:
        raise ValueError('无法提取文字，请检查文件格式或改为粘贴文字。') from None
    if not rows:
        raise ValueError('未找到文字层，扫描件请先识别为文字。')
    return {'pages':rows}

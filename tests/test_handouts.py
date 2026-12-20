import base64, io, sys, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
import grounding
data=io.BytesIO()
with zipfile.ZipFile(data,'w') as z:
    z.writestr('ppt/presentation.xml','<p xmlns:r="urn:rel"><sldIdLst><sldId r:id="b"/><sldId r:id="a"/></sldIdLst></p>')
    z.writestr('ppt/_rels/presentation.xml.rels','<rels><r Id="a" Target="slides/slide1.xml"/><r Id="b" Target="slides/slide2.xml"/></rels>')
    for i in (1,2):
        z.writestr(f'ppt/slides/slide{i}.xml',f'<s><p><t>Slide {i}</t></p></s>')
assert grounding.run(dict(kind='pptx',file=base64.b64encode(data.getvalue())))['pages']==[dict(n=1,text='Slide 2'),dict(n=2,text='Slide 1')]
for case in [dict(kind='pdf',lecture=-1),dict(kind='pptx',file='YQ=='),dict(kind='url',file='')]:
    try: grounding.run(case)
    except ValueError: continue
    raise AssertionError(case)
assert len(grounding.run({'catalog':True})['items'])==23
print('PASS slide order, bad files, catalog')

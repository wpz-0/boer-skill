"""Independent QA. python check.py file.svg [original.svg]."""
import sys,json,struct
from pathlib import Path
from xml.etree import ElementTree as E
from graphic import digest,save
s=Path(sys.argv[1])
root=E.parse(s).getroot()
a=s.with_suffix('.audit.json')
log=json.loads(a.read_text(encoding='utf8')) if a.exists() else {}
issues=[]
r=dict(review=issues,svg_sha256=digest(s))
ids=[e.get('id') for e in root.iter() if e.get('id')]
if len(ids)!=len(set(ids)):issues.append('duplicate ids')
if log and log.get('svg_sha256')!=digest(s):issues.append('stale audit')
if set(log.get('elements',{}))-set(ids):issues.append('missing groups')
r['live_text']=sum(e.tag.endswith('}text') for e in root.iter())
if not r['live_text']:issues.append('no live text')
for e in root.iter():
    if e.tag.endswith('}image'):issues.append('inspect raster provenance / resolution')
    for k,v in e.attrib.items():
        if k.endswith('href') and not v.startswith(('#','data:')):issues.append('external dependency '+v[:100])
if len(sys.argv)>2:
    old=E.parse(sys.argv[2]).getroot()
    if log.get('original_sha256')!=digest(sys.argv[2]):issues.append('original hash mismatch')
    for c in log.get('changes',[]):
        node,=[e for e in old.iter() if e.get('id')==c['id']]
        if 'text_index' in c:node=node.findall('{*}text')[c['text_index']]
        k=c['field']
        if (node.text if k=='#text' else node.get(k))!=c['before']:issues.append('before mismatch')
        if k=='#text':node.text=c['after']
        else:node.set(k,c['after'])
    def tree(e):
        return (e.tag,e.attrib,e.text,e.tail,[tree(n) for n in e])
    r['only_declared_edits']=tree(old)==tree(root)
    if not r['only_declared_edits']:issues.append('unlogged XML changes or additions')
png,pdf=s.with_suffix('.png'),s.with_suffix('.pdf')
for f in [png,pdf]:
    if not f.exists():issues.append('missing '+f.name)
    elif log and digest(f)!=log.get('export',{}).get(f.suffix[1:]+'_sha256'):issues.append('stale '+f.name)
try:
    from PIL import Image
    with Image.open(png) as im:
        r.update(pixels=im.size,mode=im.mode,dpi=im.info.get('dpi'))
        im.load()
        im.thumbnail((1200,1200))
        im.convert('L').save(s.with_suffix('.gray.png'))
        if len(set(im.convert('L').getextrema()))<2:issues.append('blank PNG')
except Exception as ex:issues.append('PNG inspection unavailable '+str(ex))
try:
    import fitz
    with fitz.open(str(pdf)) as doc:
        if len(doc)!=1:issues.append('page count')
        p=doc[0]
        r['points']=[p.rect.width,p.rect.height]
        r['fonts']=[[f[3],f[1]] for f in p.get_fonts(full=True)]
        family=root.get('font-family','').split(',')[0].strip(" '").lower().replace(' ','')
        if family and not any(family in f[0].lower().replace(' ','') for f in r['fonts']):
            issues.append('possible font substitution '+family)
        if any(f[1]=='n/a' for f in r['fonts']):issues.append('check font embedding')
        if r.get('dpi'):
            for pt,px,dpi in zip(r['points'],r['pixels'],r['dpi']):
                if abs(pt*dpi/72-px)>2:issues.append('PDF/PNG size mismatch')
        spans=[t for b in p.get_text('dict')['blocks'] for l in b.get('lines',[]) for t in l['spans'] if t['text'].strip()]
        if not spans:issues.append('PDF text not extractable')
        r['min_pt']=min((t['size'] for t in spans),default=None)
        if r['min_pt'] and r['min_pt']<7:issues.append('small type')
        for i,t in enumerate(spans):
            box=fitz.Rect(t['bbox'])
            if box not in p.rect or '\ufffd' in t['text']:issues.append('bounds/glyph '+t['text'])
            for u in spans[:i]:
                other=fitz.Rect(u['bbox'])
                if (box & other).get_area()>.18*min(box.get_area(),other.get_area()):issues.append(['overlap?',t['text'],u['text']])
        p.get_pixmap(matrix=fitz.Matrix(950/p.rect.width,950/p.rect.width)).save(str(s.with_suffix('.proof.png')))
except Exception as ex:issues.append('PDF inspection unavailable '+str(ex))
save(s.with_suffix('.qa.json'),r)
print(json.dumps(r,ensure_ascii=False))

"""Verify the original evidence and the rendered chart together."""
import hashlib,csv,json,math,sys
from pathlib import Path
from xml.etree import ElementTree as ET

def check(ok,key):
    if not ok:raise ValueError(key)

def verify(svg,files):
    svg=Path(svg)
    m=json.loads(svg.with_suffix('.audit.json').read_text(encoding='utf8'))
    ids={e.get('id'):e for e in ET.parse(svg).iter() if e.get('id')}
    table={}
    status={}
    reverse={}
    used={}
    for k,s in m['sources'].items():
        f=Path(files[s['file']])
        if f not in used:used[f]=hashlib.sha256(f.read_bytes()).hexdigest()
        check(used[f]==s['sha256'],'Changed source '+k)
        status[k]='hash only; check locator and meaning manually'
        if 'line_range' in s:
            lo,hi=s['line_range']
            actual='\n'.join(f.read_text(encoding='utf-8-sig').splitlines()[lo-1:hi])
            check(s['evidence'] in actual,'Quotation '+k)
            status[k]='exact passage'
        if 'record' in s:
            key=(f,s['delimiter'])
            if key not in table:
                with f.open(encoding='utf-8-sig',newline='') as stream:
                    table[key]=list(csv.DictReader(stream,delimiter=key[1]))
            r=table[key][s['record']-1]
            check([r[c] for c in s['columns']]==s['evidence'],'CSV '+k)
            status[k]='exact record'
    for gid,e in m['elements'].items():
        g=ids[gid]
        check(g.get('data-refs').split()==e['refs'],'Links '+gid)
        for ref in e['refs']:
            check(ref in status,'Unknown source '+ref)
            reverse.setdefault(ref,[]).append(gid)
        enc=e['encoding']
        if enc.get('channel')=='linear position':
            lo,hi=enc['domain']
            x0,x1=enc['range_px']
            for item in e['refs']:
                name,v,left,right=m['sources'][item]['evidence']
                node=ids[item]
                dot,=node.findall('{*}circle')
                line,=node.findall('{*}line')
                check([t.text for t in node.findall('{*}text')]==[name,v],'Interval labels '+item)
                check(line.get('y1')==line.get('y2')==dot.get('cy'),'Row '+item)
                for raw,rendered in zip([v,left,right],[dot.get('cx'),line.get('x1'),line.get('x2')]):
                    value=lo+(float(rendered)-x0)*(hi-lo)/(x1-x0)
                    check(math.isclose(value,float(raw),abs_tol=1e-9),'Interval readback '+item)
        if enc.get('channel')=='linear length':
            x0,x1=enc['range_px']
            for item in e['refs']:
                src=m['sources'][item]
                name,raw=src['evidence']
                rect,=ids[item].findall('{*}rect')
                texts=[a.text for a in ids[item].findall('{*}text')]
                check([name,raw]==texts,'Text '+item)
                check(rect.get('fill')==enc['color'],'Color '+item)
                check(math.isclose(float(rect.get('x')),x0) and math.isclose(float(rect.get('width')),float(raw)*(x1-x0)/enc['domain'][1],abs_tol=1e-7),'Length '+item)
    for change in m.get('changes',[]):
        for ref in [change['ref']]+change.get('science_refs',[]):
            check(ref in status,'Missing edit source')
            reverse.setdefault(ref,[]).append(change['id'])
    return dict(binding=status,source_to_elements=reverse,unused=sorted(set(status)-set(reverse)))

if __name__=='__main__':
    svg=Path(sys.argv[1])
    result=verify(svg,json.loads(Path(sys.argv[2]).read_text(encoding='utf8')))
    svg.with_suffix('.bindings.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(result)

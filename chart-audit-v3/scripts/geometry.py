"""Read SVG geometry separately from Matplotlib. Verify endpoints, text and keys."""
from xml.etree import ElementTree as ET
import math,re,json,csv,sys
from pathlib import Path

def guard(b,m):
    if not b:raise ValueError(m)

def audit(folder):
    d=Path(folder)
    m=json.loads((d/'map.json').read_text(encoding='utf8'))
    with (d/'data.csv').open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        rows={reader.line_num:r for r in reader}
    svg=ET.parse(d/'figure.svg')
    ids={e.get('id'):e for e in svg.iter() if e.get('id')}
    counts=dict(intervals=0,values=0,legend_keys=0)
    for gid,v in m['marks'].items():
        r=rows[v['line']]
        guard(all(r[k]==x for k,x in v['source'].items()),'Source mismatch '+gid)
        j=v['panel']
        p=m['plan']['panels'][j]
        y=float(r[v['yfield']])
        guard(y==v['y'],'Y changed '+gid)
        err=p.get('errors',{}).get(v['series'])
        if err:
            def coords(value):
                ay=m['axes'][j]
                lo,hi=ay['ylim']
                scale=math.log if p.get('log') else float
                f=(scale(value)-scale(lo))/(scale(hi)-scale(lo))
                return [v['svg_pt'][0],ay['bottom_pt']-f*ay['height_pt']]
            low,high=[coords(y+sign*float(r[err['fields'][i]])) for i,sign in [(0,-1),(-1,1)]]
            path=ids[gid+'-err2'].find('.//{*}path')
            a=[float(n) for n in re.findall(r'[-+]?\d*\.?\d+(?:e[-+]?\d+)?',path.get('d'))]
            guard(len(a)==4 and math.dist(a,low+high)<.03,'Interval '+gid)
            for k,goal in enumerate([low,high]):
                cap=ids[gid+'-err'+str(k)].find('.//{*}use')
                guard(math.dist([float(cap.get(c)) for c in 'xy'],goal)<.03,'Cap '+gid)
            counts['intervals']+=1
        if p.get('values'):
            guard(''.join(ids[gid+'-value'].find('.//{*}text').itertext())==r[v['yfield']],'Label '+gid)
            counts['values']+=1
    for j,p in enumerate(m['plan']['panels']):
        keys={v['legend']:v['color'] for v in m['marks'].values() if v['panel']==j}
        if len(keys)>1 or p.get('errors') or p.get('legend'):
            children=list(ids[f'panel{j}-legend'])
            seen=[]
            for i,c in enumerate(children):
                t=c.find('.//{*}text')
                if t is None:continue
                name=''.join(t.itertext())
                guard(i and name in keys and keys[name] in ET.tostring(children[i-1],encoding='unicode').lower(),'Legend '+name)
                seen.append(name)
            guard(sorted(seen)==sorted(keys),'Missing legend item')
            counts['legend_keys']+=len(seen)
    return counts

if __name__=='__main__':print(audit(sys.argv[1]))

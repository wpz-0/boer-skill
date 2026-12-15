"""Evidence-linked SVG and export helpers. Python 3.9+, v4.0."""
import csv, hashlib, json, math, shutil, subprocess, tempfile, struct, zlib
from pathlib import Path
from xml.etree import ElementTree as E

NS='http://www.w3.org/2000/svg'
INK='http://www.inkscape.org/namespaces/inkscape'
E.register_namespace('',NS)
E.register_namespace('inkscape',INK)
dark='#142F45'
blue='#00689B'
orange='#AF480D'

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def save(p,obj):
    Path(p).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')

def add(g,tag,**attr):
    return E.SubElement(g,'{'+NS+'}'+tag,{k.replace('_','-'):str(v) for k,v in attr.items()})

def label(g,x,y,value,size=24,color=dark,anchor='start',weight=400):
    t=add(g,'text',x=x,y=y,font_size=size,fill=color,text_anchor=anchor,font_weight=weight)
    t.text=str(value)
    return t

def edge(g,points,kind='flow',color=dark,w=3):
    # Last two points define the terminal normal. End at target boundary.
    x,y=points[-1]
    a,b=points[-2]
    n=math.hypot(x-a,y-b)
    if n<4*w: raise ValueError('Lengthen final segment')
    u,v=(x-a)/n,(y-b)/n
    if kind not in ['flow','inhibit','association','proposed']: raise ValueError(kind)
    line=add(g,'polyline',points=' '.join(f'{i},{j}' for i,j in points),stroke=color,stroke_width=w,fill='none')
    if kind=='association': return
    if kind=='proposed': line.set('stroke-dasharray','8 6')
    d=0 if kind=='inhibit' else 4*w
    ends=[(x-u*d+s*v*2.5*w,y-v*d-s*u*2.5*w) for s in (-1,1)]
    if not d:
        add(g,'line',x1=ends[0][0],y1=ends[0][1],x2=ends[1][0],y2=ends[1][1],stroke=color,stroke_width=w)
    else:
        add(g,'polygon',points=' '.join(f'{i},{j}' for i,j in ends+[(x,y)]),fill=color)

class Art:
    def __init__(self,case_id,width=1440,height=810,font='DejaVu Sans',original=None):
        self.log=dict(case_id=case_id,version='4.0',sources={},elements={},changes=[],warnings=[])
        if original:
            self.root=E.parse(original).getroot()
            self.log['original_sha256']=digest(original)
        else:
            self.root=E.Element('{'+NS+'}svg',dict(width=str(width),height=str(height),viewBox=f'0 0 {width} {height}'))
            self.root.set('font-family',font)
            add(self.root,'rect',width=width,height=height,fill='#ffffff',id='paper')
        self.ids={e.get('id') for e in self.root.iter() if e.get('id')}
    def cite(self,key,file,locator,evidence):
        if key in self.log['sources'] or not locator or not evidence: raise ValueError(key)
        self.log['sources'][key]=dict(file=Path(file).name,sha256=digest(file),locator=locator,evidence=evidence)
        return key
    def passage(self,key,file,first,last,quote):
        lines=Path(file).read_text(encoding='utf-8-sig').splitlines()
        if not 1<=first<=last<=len(lines) or not quote.strip() or quote not in '\n'.join(lines[first-1:last]):
            raise ValueError('Check exact source lines for '+key)
        self.cite(key,file,f'lines {first}-{last}',quote)
        self.log['sources'][key]['line_range']=[first,last]
        return key
    def group(self,key,refs,role,parent=None,**mapping):
        if key in self.ids or not refs or not set(refs)<=self.log['sources'].keys(): raise ValueError((key,refs))
        self.ids.add(key)
        g=add(self.root if parent is None else parent,'g',id=key,data_refs=' '.join(refs))
        g.set('{'+INK+'}label',key)
        if parent is None:g.set('{'+INK+'}groupmode','layer')
        self.log['elements'][key]=dict(role=role,refs=refs,encoding=mapping)
        return g
    def edit(self,key,field,before,after,ref):
        found=[e for e in self.root.iter() if e.get('id')==key]
        if len(found)!=1 or ref not in self.log['sources']: raise ValueError(key)
        e=found[0]
        actual=e.text if field=='#text' else e.get(field)
        if actual!=before or after==before: raise ValueError((key,actual,before))
        if field=='#text':
            if len(e): raise ValueError('Edit individual tspans')
            e.text=after
        else:e.set(field,after)
        self.log['changes'].append(dict(id=key,field=field,before=before,after=after,ref=ref))
    def bars(self,key,file,category,value,unit,x,y,width,row=52,limit=None,delimiter=','):
        with open(file,encoding='utf-8-sig',newline='') as f:
            reader=csv.DictReader(f,delimiter=delimiter)
            rows=list(reader)
        if not rows or len(set(reader.fieldnames))!=len(reader.fieldnames): raise ValueError('Check header/data')
        names=[r[category] for r in rows]
        vals=[float(r[value]) for r in rows]
        if len(set(names))!=len(rows) or not all(names) or not all(math.isfinite(v) and v>=0 for v in vals):
            raise ValueError('Need unique categories and finite nonnegative values')
        top=max(vals) if limit is None else limit
        if not math.isfinite(top) or top<=0 or top<max(vals): raise ValueError('Invalid domain')
        refs=[self.cite(f'{key}-{i}',file,f'data record {i}, {category} / {value}',[r[category],r[value]]) for i,r in enumerate(rows,1)]
        for n,ref in enumerate(refs,1):
            self.log['sources'][ref].update(record=n,columns=[category,value],delimiter=delimiter)
        g=self.group(key,refs,'chart',domain=[0,top],range_px=[x,x+width],unit=unit,channel='linear length',color=blue)
        label(g,x,y-36,f'{value} ({unit})',22,weight=700)
        add(g,'line',x1=x,x2=x,y1=y-row/2,y2=y+row*(len(rows)-.5),stroke=dark)
        for i,(r,v,ref) in enumerate(zip(rows,vals,refs)):
            length=width*v/top
            h=self.group(ref,[ref],'observation',g,length=length,value=v,category=r[category])
            cy=y+i*row
            label(h,x-12,cy+7,r[category],21,anchor='end')
            add(h,'rect',x=x,y=cy-12,width=length,height=24,fill=blue)
            label(h,x+length+10,cy+7,r[value],21)
        return g
    def write(self,out,stem='abstract',dpi=300):
        out=Path(out)
        out.mkdir(exist_ok=True,parents=True)
        svg=out/(stem+'.svg')
        E.ElementTree(self.root).write(svg,encoding='utf-8',xml_declaration=True)
        self.log['svg_sha256']=digest(svg)
        audit=out/(stem+'.audit.json')
        save(audit,self.log)
        self.log['export']=render(svg,dpi)
        save(audit,self.log)
        return self.log

def density(data,dpi):
    # Replace PNG pHYs without recompressing pixels.
    ppm=round(dpi/.0254)
    b=b'pHYs'+struct.pack('>IIB',ppm,ppm,1)
    result=data[:8]
    i=8
    while i<len(data):
        n=int.from_bytes(data[i:i+4],'big')+12
        t=data[i+4:i+8]
        if t!=b'pHYs':result+=data[i:i+n]
        if t==b'IHDR':result+=struct.pack('>I',9)+b+struct.pack('>I',zlib.crc32(b))
        i+=n
    return result

def render(svg,dpi=300):
    svg=Path(svg).resolve()
    pdf,png=svg.with_suffix('.pdf'),svg.with_suffix('.png')
    report=dict(dpi=dpi,errors=[],status='failed')
    with tempfile.TemporaryDirectory() as tmp:
        p,q=Path(tmp)/'a.pdf',Path(tmp)/'a.png'
        for engine in ['inkscape','cairosvg','fitz']:
            try:
                for f in (p,q):
                    if f.exists():f.unlink()
                if engine=='inkscape':
                    if not shutil.which(engine):continue
                    for f in (p,q):
                        subprocess.run([engine,str(svg),'--export-area-page','--export-filename='+str(f),'--export-dpi='+str(dpi)],check=True,timeout=55)
                elif engine=='cairosvg':
                    import cairosvg
                    cairosvg.svg2pdf(url=str(svg),write_to=str(p))
                    cairosvg.svg2png(url=str(svg),write_to=str(q),scale=dpi/96)
                else:
                    import fitz
                    with fitz.open(str(svg)) as doc:
                        page=doc[0]
                        # MuPDF interprets unitless SVG dimensions as points.
                        scale=.75 if E.parse(svg).getroot().get('width','').replace('.','').isdigit() else 1
                        box=page.rect
                        with fitz.open(stream=doc.convert_to_pdf(),filetype='pdf') as src,fitz.open() as dst:
                            target=dst.new_page(width=box.width*scale,height=box.height*scale)
                            target.show_pdf_page(target.rect,src,0)
                            dst.save(str(p))
                            target.get_pixmap(dpi=dpi).save(str(q))
                data=q.read_bytes()
                if not data.startswith(b'\x89PNG') or not p.read_bytes().startswith(b'%PDF'):raise ValueError('Bad signature')
                png.write_bytes(density(data,dpi))
                shutil.copyfile(p,pdf)
                report.update(engine=engine,pixels=struct.unpack('>II',data[16:24]),color_type=data[25],pdf_sha256=digest(pdf),png_sha256=digest(png),status='rendered')
                break
            except Exception as ex:report['errors'].append(str(ex))
    return report

if __name__=='__main__':
    import sys
    print(json.dumps(render(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 300)))

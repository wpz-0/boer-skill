"""Linear dot and interval panel with source-bound signed values."""
from graphic import label,add,blue,dark,csv,math

def intervals(a,key,file,cols,unit,meaning,x,y,width,domain,row=58,delimiter=','):
    cat,estimate,low,high=cols
    with open(file,encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f,delimiter=delimiter)
        rows=list(reader)
    start,end=map(float,domain)
    if not rows or not (math.isfinite(start) and math.isfinite(end) and start<end and width>0 and row>=36):
        raise ValueError('Bad domain or rows')
    if not unit.strip() or not meaning.strip() or len(set(cols))!=4 or len(set(reader.fieldnames))!=len(reader.fieldnames):
        raise ValueError('Distinct columns and explicit interval meaning required')
    if len(set(r[cat] for r in rows))!=len(rows):raise ValueError('Ambiguous categories')
    refs=[]
    for i,r in enumerate(rows,1):
        v,l,h=[float(r[k]) for k in cols[1:]]
        if not r[cat].strip() or not start<=l<=v<=h<=end:raise ValueError(f'Check row {i} interval')
        ref=a.cite(f'{key}-{i}',file,f'data record {i}',[r[k] for k in cols])
        a.log['sources'][ref].update(record=i,columns=cols,delimiter=delimiter)
        refs.append(ref)
    g=a.group(key,refs,'interval panel',channel='linear position',domain=[start,end],range_px=[x,x+width],unit=unit,meaning=meaning)
    label(g,x,y-42,f'{estimate} ({unit})   /   {meaning}',22,weight=700)
    pos=lambda v:x+width*(float(v)-start)/(end-start)
    bottom=y+row*(len(rows)-1)+24
    add(g,'line',x1=x,x2=x+width,y1=bottom,y2=bottom,stroke=dark)
    for t in sorted({start,end}|({0} if start<0<end else set())):
        add(g,'line',x1=pos(t),x2=pos(t),y1=y-20,y2=bottom,stroke='#A5B5BF',stroke_dasharray='4 4')
        label(g,pos(t),bottom+26,f'{t:g}',18,anchor='middle')
    for i,(r,ref) in enumerate(zip(rows,refs)):
        cy=y+row*i
        node=a.group(ref,[ref],'interval observation',g)
        label(node,x-16,cy+6,r[cat],20,anchor='end')
        add(node,'line',x1=pos(r[low]),x2=pos(r[high]),y1=cy,y2=cy,stroke=blue,stroke_width=4)
        add(node,'circle',cx=pos(r[estimate]),cy=cy,r=8,fill=dark)
        label(node,x+width+18,cy+6,r[estimate],20)
    return g

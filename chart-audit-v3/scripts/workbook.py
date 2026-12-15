"""Select an explicit rectangular range and preserve cell-level provenance."""
import csv,json,hashlib,sys,datetime,math
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.utils import range_boundaries

def extract(path,sheet,area,out,allow_cache=False):
    book=load_workbook(path,data_only=False)
    data=load_workbook(path,data_only=True)
    try:
        raw=book[sheet]
        val=data[sheet]
        left,top,right,bottom=range_boundaries(area)
        if None in (left,top,right,bottom) or not 0<left<=right<=raw.max_column or not 0<top<bottom<=raw.max_row:
            raise ValueError('Choose header and at least one record in sheet bounds')
        if any(r.min_col<=right and r.max_col>=left and r.min_row<=bottom and r.max_row>=top for r in raw.merged_cells.ranges):
            raise ValueError('Resolve merged cell semantics first')
        sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
        table=[]
        ledger=dict(sheet=sheet,area=area,file=Path(path).name,sha256=sha,rows={},cached=[],hidden=[],formats={})
        for i in range(top,bottom+1):
            row=[]
            if raw.row_dimensions[i].hidden:ledger['hidden'].append(i)
            for j in range(left,right+1):
                cell=raw.cell(i,j)
                addr=cell.coordinate
                v=val[addr].value
                if cell.data_type=='f':
                    if not allow_cache or v is None:raise ValueError('Unverified or absent formula cache '+addr)
                    ledger['cached'].append([addr,str(cell.value),str(v)])
                if val[addr].data_type=='e' or v is None or not str(v).strip():raise ValueError('Missing or error '+addr)
                if isinstance(v,float) and not math.isfinite(v):raise ValueError(addr)
                ledger['formats'][addr]=cell.number_format
                row.append(v.isoformat() if isinstance(v,(datetime.date,datetime.time)) else str(v))
            if i==top:
                if len(set(row+['source_ref']))!=len(row)+1:raise ValueError('Duplicate/reserved header')
                fields=row[:]
                row.append('source_ref')
            else:
                ledger['rows'][str(i-top)]={field:raw.cell(i,left+k).coordinate for k,field in enumerate(fields)}
                row.append(f"{sha}:{sheet}!{raw.cell(i,left).coordinate}:{raw.cell(i,right).coordinate}")
            table.append(row)
        target=Path(out)
        target.mkdir(parents=True,exist_ok=False)
        with (target/'data.csv').open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows(table)
        ledger['csv_sha256']=hashlib.sha256((target/'data.csv').read_bytes()).hexdigest()
        (target/'cells.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding='utf8')
        return ledger
    finally:
        book.close()
        data.close()

def link(source,revision):
    d=Path(revision)
    ledger=json.loads((Path(source)/'cells.json').read_text(encoding='utf8'))
    m=json.loads((d/'map.json').read_text(encoding='utf8'))
    if m['sha256']!=ledger['csv_sha256'] or hashlib.sha256((d/'data.csv').read_bytes()).hexdigest()!=m['sha256']:
        raise ValueError('Wrong revision for workbook')
    with (d/'data.csv').open(encoding='utf8',newline='') as f:
        reader=csv.DictReader(f)
        lookup={reader.line_num:n for n,r in enumerate(reader,1)}
    ledger['cell_marks']={}
    for gid,v in m['marks'].items():
        cells=ledger['rows'][str(lookup[v['line']])]
        for field in v['source']:
            ledger['cell_marks'].setdefault(cells[field],[]).append(gid)
    (d/'workbook-map.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding='utf8')
    return ledger['cell_marks']

if __name__=='__main__':
    if sys.argv[1]=='link':print(len(link(*sys.argv[2:])), 'cells linked')
    else:
        r=extract(*sys.argv[1:5],allow_cache=sys.argv[5:]==['--verified-cache'])
        print('Included hidden rows',r['hidden'],'Cached formulas',len(r['cached']))


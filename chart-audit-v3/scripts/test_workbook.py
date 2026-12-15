from workbook import *
from chart import run,dump
from openpyxl import Workbook
import tempfile
with tempfile.TemporaryDirectory() as t:
    d=Path(t)
    b=Workbook()
    s=b.active
    s.append(['note'])
    s.append(['Time','A','SE'])
    s.append([0,-3,0.2])
    s.append([1,2,0.1])
    s.row_dimensions[4].hidden=True
    path=d/'study.xlsx'
    b.save(path)
    r=extract(path,s.title,'A2:C4',d/'src')
    assert r['hidden']==[4]
    dump(d/'plan.json',{'panels':[dict(kind='line',x='Time',y=['A'],xlabel='Time (s)',ylabel='A (V)',errors={'A':{'fields':['SE'],'meaning':'SE'}})]})
    run(d/'src/data.csv',d/'plan.json',d/'v')
    assert link(d/'src',d/'v')['C4']==['panel0-series0-row3']
    for v in [None,'=B3+1','#N/A']:
        s['B4']=v
        b.save(path)
        try:extract(path,s.title,'A2:C4',d/'bad',True)
        except ValueError as e:print('Rejected',e)
        else:raise AssertionError()
    print('Workbook end-to-end verified')

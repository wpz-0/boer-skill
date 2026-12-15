"""Run in an empty scratch directory."""
import demo
from bindings import verify,Path
from graphic import Art
s=Path('demo-out/abstract.svg')
files={f:f for f in ['demo.csv','demo.txt']}
assert verify(s,files)['binding']['protocol']=='exact passage'
def reject(fn):
    try:fn()
    except ValueError as e:print('Rejected',e)
    else:raise AssertionError()
reject(lambda:Art('bad').passage('r',demo.note,1,1,'absent text'))
src=s.read_bytes()
s.write_bytes(src.replace(b'width="234.0"',b'width="284.0"'))
reject(lambda:verify(s,files))
s.write_bytes(src)
raw=demo.p.read_bytes()
demo.p.write_bytes(raw.replace(b'24',b'42'))
reject(lambda:verify(s,files))
demo.p.write_bytes(raw)
assert not verify(s,files)['unused']

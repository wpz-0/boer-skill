from graphic import Art,Path
from intervals import intervals
from bindings import verify
f=Path('values.csv')
f.write_text('Group,Delta,L,H\nA,-2,-5,0\nB,3,2,5\n')
def panel():
    a=Art('demo',820,340)
    intervals(a,'effect',f,['Group','Delta','L','H'],'mV','95% CI',210,130,450,[-5,5])
    return a
a=panel()
print(a.write('interval-example',dpi=144)['export'])
s=Path('interval-example/abstract.svg')
files={'values.csv':f}
assert len(verify(s,files)['binding'])==2
src=s.read_bytes()
s.write_bytes(src.replace(b'cx="345.0"',b'cx="446.0"'))
try:verify(s,files)
except ValueError as e:print('Rejected',e)
else:raise AssertionError()
s.write_bytes(src)
raw=f.read_bytes()
f.write_bytes(raw.replace(b'3,2,5',b'3,5,2'))
try:panel()
except ValueError as e:print('Rejected',e)
else:raise AssertionError()
f.write_bytes(raw)

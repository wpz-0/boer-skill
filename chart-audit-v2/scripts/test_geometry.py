from geometry import audit
import tempfile,shutil,sys
from pathlib import Path
with tempfile.TemporaryDirectory() as td:
    d=Path(td)/'edit'
    shutil.copytree(sys.argv[1],d)
    assert audit(d)==dict(intervals=3,values=6,legend_keys=2)
    p=d/'figure.svg'
    s=p.read_text('utf8')
    for old,new in [('A (SE)','A (SD)'),('row2-err2','row2-hidden'),('>1</text>','>9</text>')]:
        p.write_text(s.replace(old,new),encoding='utf8')
        try:audit(d)
        except (ValueError,KeyError) as e:print('Caught:',e)
        else:raise AssertionError(old)

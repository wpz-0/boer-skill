from revise import revise,Path,save
import demo
s=Path('demo-out/abstract.svg')
files={'demo.csv':'demo.csv','demo.txt':'demo.txt'}
req=Path('request.txt')
req.write_text('Set the heading to 36 px.',encoding='utf8')
patch=[dict(id='question',text_index=0,field='font-size',before='39',after='36',first=1,last=1,quote=req.read_text())]
save('changes.json',patch)
save('files.json',files)
log=revise(s,files,req,patch,'revised',144)
assert log['export']['status']=='rendered' and len(log['elements'])==len(demo.a.log['elements'])
for correction in [dict(before='42'),dict(id='signal-1'),dict(quote='missing')]:
    try:revise(s,files,req,[dict(patch[0],**correction)],'invalid')
    except ValueError as e:print('Rejected',e)
    else:raise AssertionError()

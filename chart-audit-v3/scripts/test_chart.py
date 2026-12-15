import csv,json,subprocess,sys,tempfile,shutil
from pathlib import Path
from chart import run, dump, read
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    data=root/"source.csv"
    plan=root/"config.json"
    data.write_text("time,A,B,se\n0,1,2,0.1\n2,3,1,0.2\n5,4,3,0.3\n",encoding="utf8")
    c={"pt":10,"size":[10,4],"dpi":150,"panels":[
        {"kind":"bar","x":"time","y":["A","B"],"xlabel":"Time (h)","ylabel":"Response (mV)","errors":{"A":{"fields":["se"],"meaning":"SE"}},"title":"a","values":True},
        {"kind":"line","x":"time","y":["B"],"xlabel":"Time (h)","ylabel":"Response (mV)","title":"b"},
        {"kind":"scatter","x":"A","y":["B"],"xlabel":"A (mV)","ylabel":"B (mV)","title":"c"}]}
    dump(plan,c)
    run(data,plan,root/"v1")
    m=root/"v1/map.json"
    first=read(m)
    assert len(first["marks"])==12 and len(first["reverse"]["2:B"])==3
    assert first["marks"]["panel0-series0-row2"]["limits"]==[.9,1.1]
    c["pt"]=9
    dump(plan,c)
    run(data,plan,root/"v2",m)
    assert read(root/"v2/map.json")["changes"]=={"pt":[10,9]}
    if len(sys.argv)>1:
        shutil.copytree(root/"v2",sys.argv[1])
    for idx,(key,value) in enumerate([("ylim",[0,2]),("y",["missing"]),("y",["A"])]):
        bad=read(plan)
        bad["panels"][0][key]=value
        dump(root/"bad.json",bad)
        try:
            run(data,root/"bad.json",root/str(idx),m)
        except (ValueError,KeyError) as e:
            print("Rejected",e)
        else:
            raise AssertionError(key)
    data.write_text(data.read_text().replace("0,1,","0,nan,"))
    for i,prior in enumerate([m,None]):
        try:
            run(data,plan,root/f"nan{i}",prior)
        except ValueError as e:
            print("Rejected",e)
        else:
            raise AssertionError("invalid input accepted")


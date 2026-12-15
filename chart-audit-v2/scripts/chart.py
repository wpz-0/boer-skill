"""Source Value Chart 2.0. Run: python chart.py data.csv plan.json output [baseline/map.json]"""
import csv, json, hashlib, re, sys, math, warnings, shutil, itertools
from pathlib import Path
import xml.etree.ElementTree as ET
import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt, font_manager as fm, ft2font
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from PIL import Image

def require(ok, why):
    if not ok:
        raise ValueError(why)

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def dump(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf8")

def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))

def num(v):
    x = float(v)
    require(math.isfinite(x), f"Nonfinite {v}")
    return x

def run(data, plan, out, prior=None):
    cfg = read(plan)
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.iterdir()), "Use a fresh revision directory")
    for file, name in [(data,"data.csv"),(plan,"plan.json"),(Path(__file__),"chart.py")]:
        shutil.copyfile(file,out/name)
    sha = digest(data)
    with data.open(encoding="utf-8-sig",newline="") as f:
        reader = csv.reader(f)
        head = next(reader)
        require(len(set(head))==len(head) and all(head),"Missing or duplicate headers")
        rows = {}
        for r in reader:
            require(len(r)==len(head),f"Malformed line {reader.line_num}")
            rows[reader.line_num] = dict(zip(head,r))
    require(rows,"Empty data")
    old = read(prior) if prior else None
    if old:
        require(sha==old["sha256"],"Source changed during edit")
    panels = cfg["panels"]
    size = cfg.get("size",[7,4.6])
    dpi = cfg.get("dpi",300)
    fs = cfg.get("pt",10)
    letters = set("".join(itertools.chain(head,*[r.values() for r in rows.values()]))+json.dumps(cfg,ensure_ascii=False))
    family = cfg.get("font","DejaVu Sans")
    fontfile = fm.findfont(family,fallback_to_default=False)
    need = {ord(ch) for ch in letters if ord(ch)>127 and not ch.isspace()}
    if need and "font" not in cfg:
        for entry in sorted(fm.fontManager.ttflist,key=lambda e:e.name):
            try:
                path = fm.findfont(entry.name)
                if need.issubset(ft2font.FT2Font(path).get_charmap()):
                    family,fontfile = entry.name,path
                    break
            except (RuntimeError,ValueError):
                continue
    warnings.filterwarnings("error",message="Glyph .*missing.*")
    mpl.rcParams.update({"svg.fonttype":"none","pdf.fonttype":42,"svg.hashsalt":sha,
        "font.family":[family],"font.size":fs,"axes.spines.top":False,"axes.spines.right":False,
        "axes.linewidth":cfg.get("stroke",.8),"text.parse_math":False,"axes.formatter.useoffset":False})
    nc = cfg.get("cols",len(panels))
    fig, axes = plt.subplots(math.ceil(len(panels)/nc),nc,squeeze=False,figsize=size,dpi=100,
                             constrained_layout=True)
    marks, reverse, notes, legends = {}, {}, [], []
    palette = cfg.get("colors",["#0072B2","#D55E00","#009E73","#CC79A7","#6B519C","#785332"])
    styles = {}
    for j,(ax,p) in enumerate(zip(axes.flat,panels)):
        kind = p["kind"]
        require(kind in ("bar","scatter","line"),"Adapt renderer for "+kind)
        selected = [(i,r) for i,r in rows.items() if all(r[k]==v for k,v in p.get("where",{}).items())]
        require(selected,f"Empty panel {j}")
        xf,ys = p["x"],p["y"]
        require(isinstance(ys,list) and ys and len(set(ys))==len(ys),"y must list unique fields")
        group = p.get("group")
        require(not group or len(ys)==1,"Use long OR wide form")
        cats = list(dict.fromkeys(r[xf] for i,r in selected))
        categorical = p.get("categorical",kind=="bar")
        require(kind!="bar" or categorical,"Bar requires categories")
        names = list(dict.fromkeys(r[group] for i,r in selected)) if group else ys
        handles,labels = [],[]
        ax.set(xlabel=p["xlabel"],ylabel=p["ylabel"],title=p.get("title",""))
        ax.set_axisbelow(True)
        ax.grid(axis="y",color="#DFE5EA",lw=.6)
        if categorical:
            ax.set_xticks(range(len(cats)),cats,rotation=p.get("rotate",0))
        if p.get("log"):
            require(kind!="bar","No zero baseline on log scale")
            ax.set_yscale("log")
        for k,name in enumerate(names):
            require(name.strip(),"Blank series")
            yf = ys[0] if group else name
            label = p.get("labels",{}).get(name,name)
            idx = styles.setdefault(name,len(styles))
            color = cfg.get("by_series",{}).get(name,palette[idx%len(palette)])
            symbol = "os^DvP*X"[idx%8]
            if idx>=len(palette) and kind=="bar" and name not in cfg.get("by_series",{}):
                notes.append("Check palette reuse: "+name)
            err = p.get("errors",{}).get(name)
            if err:
                require(err["meaning"] and len(err["fields"]) in (1,2),"Specify error type and magnitudes")
                label += " ("+err["meaning"]+")"
            require(label not in labels,"Ambiguous legend")
            labels.append(label)
            handles.append(Patch(color=color) if kind=="bar" else Line2D([],[],color=color,marker=symbol,ls="-" if kind=="line" else ""))
            points = []
            for i,r in selected:
                if group and r[group]!=name:
                    continue
                require(r[xf].strip(),f"Blank x line {i}")
                try:
                    x = cats.index(r[xf]) if categorical else num(r[xf])
                    y = num(r[yf])
                    e = [num(r[a]) for a in err["fields"]] if err else [0]
                except Exception as ex:
                    raise ValueError(f"Check row {i}, {name}: {ex}") from ex
                require(min(e)>=0 and (not p.get("log") or y>e[0]),f"Invalid error/log row {i}")
                if kind!="scatter":
                    require(x not in {v[0] for v in points},f"Duplicate x line {i}; resolve replicates")
                points.append((x,y,i,e))
            if kind=="line" and not categorical:
                points.sort()
            lineid = f"panel{j}-series{k}"
            if kind=="line":
                line, = ax.plot([v[0] for v in points],[v[1] for v in points],lw=cfg.get("lw",1.4),color=color)
                line.set_gid(lineid)
            for x,y,i,e in points:
                gid = f"{lineid}-row{i}"
                r = rows[i]
                if kind=="bar":
                    width = .8/len(names)
                    x += width*(k-(len(names)-1)/2)
                    artist = ax.bar(x,y,width*.93,color=color)[0]
                else:
                    artist, = ax.plot(x,y,marker=symbol,ms=cfg.get("ms",5),color=color,ls="",zorder=3)
                artist.set_gid(gid)
                extra = []
                if err:
                    container = ax.errorbar(x,y,yerr=[[e[0]],[e[-1]]],fmt="none",ecolor="#253342",capsize=3)
                    for a in (*container.lines[1],*container.lines[2]):
                        extra.append(gid+"-err"+str(len(extra)))
                        a.set_gid(extra[-1])
                if p.get("values"):
                    extra.append(gid+"-value")
                    ax.annotate(r[yf],(x,y+e[-1] if y>=0 else y-e[0]),xytext=(0,5 if y>=0 else -5),
                        textcoords="offset points",ha="center",va="bottom" if y>=0 else "top",gid=extra[-1])
                    ax.margins(y=.19)
                fields = [xf,yf]+([group] if group else [])+(err["fields"] if err else [])
                for field in fields:
                    reverse.setdefault(f"{i}:{field}",[]).append(gid)
                marks[gid] = dict(panel=j,line=i,series=name,legend=label,color=mpl.colors.to_hex(color),
                    source={a:r[a] for a in fields},locator=r.get("source_ref"),xfield=xf,yfield=yf,
                    x=x,y=y,limits=[y-e[0],y+e[-1]],related=extra,curve=lineid if kind=="line" else None)
        if "ylim" in p:
            ax.set_ylim(*p["ylim"])
        if "xlim" in p:
            ax.set_xlim(*p["xlim"])
        if len(names)>1 or p.get("errors") or p.get("legend"):
            leg = ax.legend(handles,labels,loc="lower center",bbox_to_anchor=(.5,1.0),
                            ncol=p.get("ncol",min(3,len(names))),frameon=False,fontsize=fs*.9)
            if p.get("title"):
                ax.set_title(p["title"],pad=(math.ceil(len(names)/p.get("ncol",min(3,len(names))))*1.65+1)*fs)
            leg.set_gid(f"panel{j}-legend")
            legends.append(leg)
    for ax in list(axes.flat)[len(panels):]:
        ax.remove()
    if old:
        def facts(m):
            return sorted(json.dumps([v[a] for a in ("line","series","source","xfield","yfield","y","limits")],sort_keys=True) for v in m.values())
        require(facts(old["marks"])==facts(marks),"Edit changed mapped data")
    fig.canvas.draw()
    fig.set_layout_engine(None)
    boxes = []
    hidden = set()
    for a in fig.axes:
        for axis in (a.xaxis,a.yaxis):
            lo,hi=sorted(axis.get_view_interval())
            for tick in axis.get_major_ticks()+axis.get_minor_ticks():
                if not lo<=tick.get_loc()<=hi:
                    hidden.update((tick.label1,tick.label2))
    for t in fig.findobj(mpl.text.Text):
        if t in hidden:
            continue
        if not t.get_visible() or not t.get_text().strip():
            continue
        b = t.get_window_extent()
        if b.width<=1:
            continue
        if not fig.bbox.contains(*b.min) or not fig.bbox.contains(*b.max):
            notes.append("Outside canvas: "+t.get_text())
        for other,s in boxes:
            if other.overlaps(b):
                notes.append(f"Inspect overlap {s} / {t.get_text()}")
        boxes.append((b,t.get_text()))
    for ext in ["svg","pdf","png"]:
        fig.savefig(out/("figure."+ext),dpi=dpi,transparent=cfg.get("transparent",False),
                    metadata={"Date":None} if ext=="svg" else {"CreationDate":None} if ext=="pdf" else {})
    root = ET.parse(out/"figure.svg").getroot()
    ids = {a.get("id"):a for a in root.iter() if a.get("id")}
    require(root.findall(".//{*}text") and not root.findall(".//{*}image"),"Inspect vector editability")
    for gid,v in marks.items():
        ax = axes.flat[v["panel"]]
        x,y = v["x"],v["y"]
        for u in v["limits"]+[y]:
            require(ax.viewLim.contains(x,u),f"Clipped {gid}")
        node = ids[gid]
        require(all(a in ids for a in v["related"]),"Missing annotation")
        def svgpos(z):
            a,b = ax.transData.transform((x,z))
            return [a*.72,(fig.bbox.height-b)*.72]
        target = svgpos(y)
        if panels[v["panel"]]["kind"]=="bar":
            require(ax.viewLim.contains(x,0),"Truncated baseline")
            path = node.find(".//{*}path")
            coords = [float(a) for a in re.findall(r"[-+]?\d*\.?\d+(?:e[-+]?\d+)?",path.get("d"))]
            actual = [(coords[0]+coords[2])/2,coords[5]]
            require(abs(coords[1]-svgpos(0)[1])<.02,"Wrong baseline")
            paint = path
        else:
            paint = node.find(".//{*}use")
            actual = [float(paint.get(a)) for a in ("x","y")]
        require(math.dist(target,actual)<.02 and v["color"] in paint.get("style","").lower(),f"SVG mismatch {gid}")
        v["svg_pt"] = actual
    with Image.open(out/"figure.png") as im:
        im.load()
        require(all(abs(a-b*dpi)<=1 for a,b in zip(im.size,size)) and abs(im.info["dpi"][0]-dpi)<1,"PNG dimensions")
        png = [im.size,im.mode,im.info["dpi"]]
    pdf = (out/"figure.pdf").read_bytes()
    require(pdf.startswith(b"%PDF") and b"%%EOF" in pdf[-128:],"PDF incomplete")
    report = dict(sha256=sha,plan=cfg,marks=marks,reverse=reverse,notes=notes,png=png,
        font=[family,Path(fontfile).name,digest(Path(fontfile))],matplotlib=mpl.__version__,
        axes=[dict(xlim=a.get_xlim(),ylim=a.get_ylim(),bottom_pt=(fig.bbox.height-a.bbox.y0)*.72,height_pt=a.bbox.height*.72) for a in fig.axes],
        exports={p.name:digest(p) for p in out.glob("figure.*")},
        previous=digest(prior) if old else None,changes={k:[old["plan"].get(k),cfg.get(k)]
        for k in set(old["plan"])|set(cfg) if old["plan"].get(k)!=cfg.get(k)} if old else {},
        checks=["parsed SVG mark positions and colors","live text","PNG decoded","PDF envelope only"])
    dump(out/"map.json",report)
    from geometry import audit
    shutil.copyfile(Path(__file__).with_name("geometry.py"),out/"geometry.py")
    report["independent_svg_checks"]=audit(out)
    dump(out/"map.json",report)
    print(len(marks),"marks",ascii(notes[:12]))
    plt.close(fig)

if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))


"""Verify a saved revision independently. Optional PyMuPDF for PDF inspection."""
import sys, json, hashlib
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image

def check(v,msg):
    if not v:
        raise ValueError(msg)

def inspect(folder):
    root=Path(folder)
    m=json.loads((root/"map.json").read_text(encoding="utf8"))
    for name,sha in {"data.csv":m["sha256"],**m["exports"]}.items():
        check(hashlib.sha256((root/name).read_bytes()).hexdigest()==sha,"Changed "+name)
    check(json.loads((root/"plan.json").read_text(encoding="utf-8-sig"))==m["plan"],"Plan changed")
    svg=ET.parse(root/"figure.svg")
    ids=[a.get("id") for a in svg.iter() if a.get("id")]
    check(len(ids)==len(set(ids)),"Duplicate SVG ids")
    check(set(m["marks"])=={v for values in m["reverse"].values() for v in values},"Reverse index")
    for gid,v in m["marks"].items():
        check(gid in ids and all(gid in m["reverse"][str(v["line"])+":"+f] for f in v["source"]),gid)
    with Image.open(root/"figure.png") as im:
        img=Image.new("RGB",im.size,"white")
        img.paste(im,mask=im.getchannel("A"))
        check(img.convert("L").getextrema()[0]<250,"Blank PNG")
    print("Source, exports, SVG ids and reverse index verified.",ascii(m["notes"]))
    try:
        import fitz
    except ImportError:
        print("PDF rendering unverified; use pdfinfo, pdffonts and pdftoppm")
        return
    with fitz.open(root/"figure.pdf") as pdf:
        check(len(pdf)==1,"Page count")
        p=pdf[0]
        check(all(abs(x*72-y)<.1 for x,y in zip(m["plan"].get("size",[7,4.6]),(p.rect.width,p.rect.height))),"Page size")
        check(p.get_text().strip() and p.get_drawings(),"Missing live PDF text or paths")
        fonts=p.get_fonts()
        check(fonts and all(pdf.extract_font(f[0])[3] for f in fonts),"Unembedded font")
        pix=p.get_pixmap(matrix=fitz.Matrix(1.5,1.5))
        pix.save(str(root/"pdf-preview.png"))
        print("PDF rendered, embedded fonts",ascii([f[3] for f in fonts]))

if __name__=="__main__":
    inspect(sys.argv[1])

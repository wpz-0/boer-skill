#!/usr/bin/env python3
"""Poppler fallback. Retains word geometry; explicitly lacks font/table inference."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET


def main(pdf,out):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    executable=shutil.which('pdftotext')
    if not executable:
        raise RuntimeError('Neither PyMuPDF nor Poppler pdftotext is available. Use supplied PDF tools or install the documented dependency.')
    xml_path=out/'poppler-bbox.xhtml'
    run=subprocess.run([executable,'-bbox-layout',str(pdf),str(xml_path)],capture_output=True,timeout=100)
    if run.returncode:
        raise RuntimeError(run.stderr.decode('utf-8',errors='replace')[:500])
    root=ET.parse(xml_path).getroot()
    pages=[]
    for page in root.iter():
        if page.tag.rsplit('}',1)[-1]!='page':continue
        pn=len(pages)+1; lines=[]
        for block_no,block in enumerate(x for x in page.iter() if x.tag.rsplit('}',1)[-1]=='block'):
            for line_no,line in enumerate(x for x in block if x.tag.rsplit('}',1)[-1]=='line'):
                words=[w for w in line if w.tag.rsplit('}',1)[-1]=='word']
                if not words:continue
                text=' '.join(''.join(w.itertext()) for w in words)
                bbox=[float(line.attrib[k]) for k in ('xMin','yMin','xMax','yMax')]
                ident=f'p{pn:04d}-l{len(lines)+1:05d}'
                lines.append({'id':ident,'page':pn,'source_order':len(lines),'source_block':block_no,'source_line':line_no,
                              'text':text,'bbox':bbox,'font_size':10,'kind':'text','method':'poppler_bbox',
                              'status':'extracted_unverified','spans':[{'text':text,'bbox':bbox,'origin':[bbox[0],bbox[3]],'size':10,'flags':0,'font':'unknown'}]})
        pages.append({'page':pn,'page_label':None,'rect':[0,0,float(page.attrib['width']),float(page.attrib['height'])],
                      'rotation':None,'method':'poppler_bbox','lines':lines,'tables':[],'images':[],
                      'reading_order':[l['id'] for l in lines],'excluded_marginalia':[],
                      'paragraphs':[{'id':l['id']+'-para','page':pn,'bbox':l['bbox'],'line_ids':[l['id']],'raw_text':l['text'],'kind':'text'} for l in lines],
                      'issues':['Font, table topology, image regions and OCR unavailable in this fallback; use original-page review.'],
                      'visual_review':'pending'})
    data={'schema_version':'2.0','input':str(pdf),'sha256':hashlib.sha256(Path(pdf).read_bytes()).hexdigest(),
          'status':'partial','pages':pages,'page_count':len(pages),'changes':[],'structure_index':[],
          'engine':{'name':'Poppler pdftotext','version':'see capabilities.json'},
          'uncertainty':[{'page':p['page'],'reason':p['issues'][0]} for p in pages]}
    from features import enrich
    enrich(data,out)
    (out/'parsed.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'document.md').write_text('\n\n'.join(f'[{l["id"]}; bbox={l["bbox"]}]\n{l["text"]}' for p in pages for l in p['lines']),encoding='utf-8')
    return data


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pdf');p.add_argument('--out',required=True);a=p.parse_args()
    try:
        data=main(a.pdf,a.out)
        print(json.dumps({'status':data['status'],'pages':len(data['pages'])}))
    except Exception as exc:
        Path(a.out).mkdir(parents=True,exist_ok=True)
        (Path(a.out)/'error.json').write_text(json.dumps({'status':'partial','reason':str(exc)}),encoding='utf-8')
        raise SystemExit(2)

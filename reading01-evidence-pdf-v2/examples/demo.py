#!/usr/bin/env python3
"""Generate independent synthetic layout fixtures and execute real checks.

No official materials, prewritten case answers, or network are used.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
try:
    import pymupdf as fitz
except ImportError:
    import fitz

ROOT=Path(__file__).resolve().parents[1]


def make_layout(path):
    doc=fitz.open()
    for pn in range(2):
        page=doc.new_page(width=600,height=800)
        page.insert_text((45,25),'RESEARCH LAYOUT FIXTURE',fontsize=8)
        page.insert_text((45,70),f'{pn+1}. Spanning section heading',fontsize=18)
        # Stream order intentionally alternates left/right. A raw/y-first
        # extractor sees L1,R1,L2,R2; the true layout is L1,L2,...,R1,R2,...
        for n in range(1,7):
            page.insert_text((45,110+n*23),f'P{pn+1} LEFT {n} complete sentence.',fontsize=11)
            page.insert_text((330,110+n*23),f'P{pn+1} RIGHT {n} complete sentence.',fontsize=11)
        page.insert_text((45,325),'Table 1. Conditions and measured values',fontsize=11)
        xs=[45,215,385,555]; ys=[345,375,405,435]
        for y in ys:
            page.draw_line((45,y),(555,y),width=.8)
        for x in xs:
            page.draw_line((x,345),(x,435),width=.8)
        rows=[['Parameter','Value','Unit'],['Temperature','300','K'],['Pressure','101325','Pa']]
        for ri,row in enumerate(rows):
            for ci,txt in enumerate(row):
                page.insert_text((xs[ci]+8,ys[ri]+20),txt,fontsize=10)
        page.insert_text((45,480),'2. Lower full-width section',fontsize=16)
        page.insert_text((45,515),'The source values are retained without conversion.',fontsize=11)
        page.insert_text((45,735),'1 Footnote: the dash denotes an unreported value.',fontsize=8)
        page.insert_text((295,780),str(pn+1),fontsize=9)
    doc.save(path)
    doc.close()


def make_merged(path):
    doc=fitz.open(); p=doc.new_page(width=600,height=500)
    p.insert_text((45,50),'Table 2. Merged header fixture',fontsize=15)
    for y in [90,120,150,180]:
        p.draw_line((45,y),(555,y))
    for x in [45,215,555]:
        p.draw_line((x,90),(x,180))
    p.draw_line((385,120),(385,180))
    for text,x,y in [('Parameter',53,110),('Conditions',230,110),('Name',53,140),('Value',223,140),('Unit',393,140),('Temperature',53,170),('300',223,170),('K',393,170)]:
        p.insert_text((x,y),text,fontsize=10)
    doc.save(path); doc.close()


def make_scan(path):
    src=fitz.open(); p=src.new_page(width=600,height=400)
    p.insert_text((45,100),'SCANNED RESEARCH NOTE',fontsize=24)
    p.insert_text((45,150),'Temperature 300 K',fontsize=20)
    pix=p.get_pixmap(dpi=160)
    target=fitz.open(); p=target.new_page(width=600,height=400)
    p.insert_image(p.rect,stream=pix.tobytes('png'))
    target.save(path); src.close(); target.close()


def run_parser(pdf,dest,*extra):
    cmd=[sys.executable,'-X','utf8',str(ROOT/'scripts/parse_pdf.py'),str(pdf),'--out',str(dest),*extra]
    t=time.perf_counter()
    p=subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8')
    print('COMMAND', ' '.join(cmd),flush=True)
    print(p.stdout, end='',flush=True)
    if p.stderr:
        print(p.stderr,flush=True)
    return p.returncode,time.perf_counter()-t,json.loads((dest/'parsed.json').read_text(encoding='utf-8'))


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--out',type=Path,required=True); a=ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    layout=a.out/'layout.pdf'; merged=a.out/'merged.pdf'; scan=a.out/'scan.pdf'
    make_layout(layout); make_merged(merged); make_scan(scan)
    encrypted=a.out/'encrypted.pdf'
    with fitz.open(layout) as d:
        d.save(encrypted,encryption=fitz.PDF_ENCRYPT_AES_256,owner_pw='fixture-owner',user_pw='fixture-password')
    checks=[]
    def check(name,value,detail=None):
        checks.append({'name':name,'passed':bool(value),'detail':detail})
    rc,elapsed,parsed=run_parser(layout,a.out/'layout', '--ocr','never')
    check('layout_parser_exit',rc==0)
    order_comparisons=[]
    for page in parsed['pages']:
        lookup={l['id']:l for l in page['lines']}
        tag=lambda text: bool(__import__('re').match(r'^P\d (?:LEFT|RIGHT) \d',text))
        ordered=[lookup[i]['text'] for i in page['reading_order'] if tag(lookup[i]['text'])]
        expected=[f'P{page["page"]} {side} {n} complete sentence.' for side in ['LEFT','RIGHT'] for n in range(1,7)]
        baseline=[l['text'] for l in sorted(page['lines'],key=lambda l:(round(l['bbox'][1]),l['bbox'][0])) if tag(l['text'])]
        pair_accuracy=lambda seq:sum(seq.index(expected[i])<seq.index(expected[j]) for i in range(len(expected)) for j in range(i+1,len(expected)))/66
        check(f'p{page["page"]}_column_order',ordered==expected,{'actual':ordered,'expected':expected})
        full=[lookup[i]['text'] for i in page['reading_order']]
        check(f'p{page["page"]}_spanning_heading_and_table_order',
              full[0]==f'{page["page"]}. Spanning section heading' and
              full.index(expected[-1]) < full.index('Table 1. Conditions and measured values') <
              full.index('Parameter') < full.index('Unit') < full.index('Temperature') <
              full.index('Pressure') < full.index('2. Lower full-width section'),full)
        order_comparisons.append({'page':page['page'],'geometry_pair_accuracy':pair_accuracy(ordered),'y_first_pair_accuracy':pair_accuracy(baseline)})
        check(f'p{page["page"]}_headers_retained_excluded',any(lookup[i]['text']=='RESEARCH LAYOUT FIXTURE' for i in page['excluded_marginalia']))
        check(f'p{page["page"]}_footnote_retained',any('Footnote:' in lookup[i]['text'] for i in page['reading_order']))
        check(f'p{page["page"]}_table_values',any(['Temperature','300','K'] in t['matrix'] and ['Pressure','101325','Pa'] in t['matrix'] for t in page['tables']))
    verify=subprocess.run([sys.executable,'-X','utf8',str(ROOT/'scripts/verify.py'),str(a.out/'layout/parsed.json')],capture_output=True,text=True,encoding='utf-8')
    print(verify.stdout,flush=True); check('coverage_provenance_invariants',verify.returncode==0)
    rc,_,m=run_parser(merged,a.out/'merged','--ocr','never')
    check('merged_header_span',any(c.get('colspan',0)==2 and c.get('text')=='Conditions' for p in m['pages'] for t in p['tables'] for c in t['cells']))
    rc,_,sc=run_parser(scan,a.out/'scan','--ocr','auto')
    scan_text=' '.join(l['text'] for p in sc['pages'] for l in p['lines'])
    ocr_recovered='300' in scan_text and 'Temperature' in scan_text
    check('scan_recovered_or_explicitly_unresolved',ocr_recovered or any('OCR' in i['reason'] for i in sc['uncertainty']),{'ocr_recovered':ocr_recovered,'issues':sc['uncertainty']})
    rc,_,unavailable=run_parser(scan,a.out/'scan-no-language','--ocr','always','--tessdata',str(a.out/'deliberately-absent-language-data'))
    check('missing_language_pack_explicit',unavailable['status']=='partial' and bool(unavailable['uncertainty']))
    rc,_,en=run_parser(encrypted,a.out/'encrypted','--ocr','never')
    check('encrypted_input_explicit_block',rc==2 and en.get('reason')=='encrypted_pdf_password_required')
    rc,_,authorized=run_parser(encrypted,a.out/'decrypted','--password','fixture-password','--ocr','never','--preview-pages','1')
    check('authorized_password_works',rc==0 and len(authorized['pages'])==2)
    # Repeat determinism concerns source text and order, not elapsed wall time.
    rc,_,again=run_parser(layout,a.out/'repeat','--ocr','never','--preview-pages','1')
    stable=lambda x:[(p['reading_order'],[(l['id'],l['text'],l['bbox']) for l in p['lines']]) for p in x['pages']]
    check('repeat_source_and_order_determinism',stable(parsed)==stable(again))
    report={'fixture_kind':'generated development fixtures, not official cases','checks':checks,
            'passed':all(c['passed'] for c in checks),'checks_passed':sum(c['passed'] for c in checks),
            'checks_total':len(checks),'layout_elapsed_seconds':elapsed,'order_comparisons':order_comparisons,
            'ocr_recovered':ocr_recovered,'engine_version':fitz.VersionBind,
            'limits':'No official benchmark scores; native extraction recall and scientific meaning are not measured.'}
    (a.out/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
    return 0 if report['passed'] else 1


if __name__=='__main__':
    sys.exit(main())

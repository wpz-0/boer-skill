#!/usr/bin/env python3
"""Behavioral controls for rotated/cropped geometry, structure and case delivery."""
import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys
try:
    import pymupdf as fitz
except ImportError:
    import fitz

ROOT=Path(__file__).resolve().parents[1]


def run(script,*args):
    return subprocess.run([sys.executable,'-X','utf8',str(ROOT/'scripts'/script),*[str(a) for a in args]],capture_output=True,text=True,encoding='utf-8',errors='replace')


def main(out):
    out.mkdir(parents=True,exist_ok=True);checks=[]
    def check(name,passed,detail=None):checks.append({'name':name,'passed':bool(passed),'detail':detail})
    with fitz.open() as doc:
        page=doc.new_page(width=600,height=800)
        page.insert_text((45,55),'Structural extraction fixture',fontsize=20,fontname='hebo')
        page.insert_text((45,95),'A. Example, Example Research Laboratory',fontsize=11)
        page.insert_text((45,140),'Abstract',fontsize=14,fontname='hebo')
        page.insert_text((45,166),'Measured temperature was 300 K under the stated conditions.',fontsize=11)
        page.insert_text((45,205),'1. Methods',fontsize=14,fontname='hebo')
        page.insert_text((45,230),'1.1. Conditions',fontsize=13,fontname='hebo')
        page.insert_text((45,255),'The pressure was 101325 Pa.',fontsize=11)
        font=next((p for p in [Path('C:/Windows/Fonts/arial.ttf'),Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')] if p.exists()),None)
        if font:page.insert_font(fontname='mathfixture',fontfile=str(font))
        fn='mathfixture' if font else 'helv'
        # A genuine raised/lowered span, not Unicode lookalike text.
        page.insert_text((45,310),'E = mc',fontsize=14,fontname=fn)
        page.insert_text((92,302),'2',fontsize=8,fontname=fn)
        page.insert_text((112,310),'x',fontsize=14,fontname=fn)
        page.insert_text((121,315),'i',fontsize=8,fontname=fn)
        page.insert_text((145,310),' = 2 (1)',fontsize=14,fontname=fn)
        if font:page.insert_text((45,345),'Greek: α β μ π',fontsize=12,fontname=fn)
        page.draw_rect((45,390,280,495));page.draw_line((60,475),(260,410))
        page.insert_text((45,520),'Figure 1. A vector plot, not a raster image.',fontsize=11)
        page.insert_text((45,620),'References',fontsize=14,fontname='hebo')
        page.insert_text((45,650),'[1] Example A. An explicitly synthetic source. 2026.',fontsize=10)
        page.insert_text((45,735),'1 Footnote: sample values are development controls.',fontsize=8)
        doc.new_page(width=600,height=800)  # Legitimately blank; should not trigger OCR.
        doc.save(out/'structure.pdf')
    with fitz.open(out/'structure.pdf') as doc:
        doc[0].set_rotation(90);doc.save(out/'rotated.pdf')
    with fitz.open(out/'structure.pdf') as doc:
        doc[0].set_cropbox(fitz.Rect(25,20,575,770));doc.save(out/'cropped.pdf')
    data={}
    for name in ['structure','rotated','cropped']:
        r=run('parse_pdf.py',out/(name+'.pdf'),'--out',out/name,'--ocr','auto','--preview-pages','1')
        print(name,r.returncode,r.stdout,flush=True)
        check(name+'_extracts',r.returncode==0,r.stderr[-200:])
        data[name]=json.loads((out/name/'parsed.json').read_text(encoding='utf-8'))
        v=run('verify.py',out/name/'parsed.json','--source',out/(name+'.pdf'))
        check(name+'_matches_source_bytes_text_and_geometry',v.returncode==0,v.stdout)
    check('rotation_preserves_native_text_and_line_coordinates',
          [(l['text'],l['bbox']) for l in data['structure']['pages'][0]['lines']]==[(l['text'],l['bbox']) for l in data['rotated']['pages'][0]['lines']])
    check('legitimate_blank_page_skips_ocr',data['structure']['pages'][1]['blank_candidate'] and not data['structure']['pages'][1]['issues'])
    ss=data['structure']['structure'];by_title={s['title']:s for s in ss['sections']}
    check('hierarchy_links_subsection_to_parent',by_title['1.1. Conditions']['parent_id']==by_title['1. Methods']['id'])
    check('abstract_retains_exact_source_quote',any('300 K' in l['quote'] for l in ss['abstract_candidate']))
    check('reference_detected_without_promoting_bibliography_to_facts',bool(ss['references']))
    check('vector_figure_has_nonraster_region_candidate',any(c['kind']=='vector_region_candidate' for f in ss['figures'] for c in f['region_candidates']))
    roles=[s['script_role'] for p in data['structure']['pages'] for l in p['lines'] for s in l['spans']]
    check('raised_span_preserved', 'superscript_candidate' in roles)
    check('lowered_span_preserved', 'subscript_candidate' in roles)
    check('greek_glyphs_preserved',font is not None and any('αβμπ' in ''.join(l['text'].split()) for l in data['structure']['pages'][0]['lines']))
    query=run('evidence.py',out/'structure/parsed.json','--query','pressure','--limit','2')
    q=json.loads(query.stdout)
    check('targeted_retrieval_returns_exact_parameter_evidence',q['returned']>0 and '101325' in q['items'][0]['text'])
    # Actual merged-table fixture from the independent existing generator.
    sys.path.insert(0,str(ROOT/'examples'));from demo import make_merged
    make_merged(out/'merged.pdf')
    r=run('parse_pdf.py',out/'merged.pdf','--out',out/'merged','--ocr','never')
    merged=json.loads((out/'merged/parsed.json').read_text(encoding='utf-8'))
    class Tags(HTMLParser):
        def __init__(self):super().__init__();self.spans=[]
        def handle_starttag(self,tag,attrs):
            if tag=='td':self.spans.append(dict(attrs))
    table=merged['pages'][0]['tables'][0];tag=Tags();tag.feed((out/'merged'/(table['id']+'.html')).read_text(encoding='utf-8'))
    check('merged_html_has_colspan_two',any(t.get('colspan')=='2' for t in tag.spans))
    check('merged_html_emits_anchor_once_not_covered_duplicate',len(tag.spans)==8)
    # Tamper both the copied text and span so internal self-consistency passes;
    # source re-extraction must still reject it.
    tampered=json.loads(json.dumps(data['structure']));line=tampered['pages'][0]['lines'][0]
    line['text']='Forged source title';line['spans'][0]['text']='Forged source title'
    tp=out/'structure/tampered.json';tp.write_text(json.dumps(tampered),encoding='utf-8')
    check('source_recheck_rejects_consistent_text_tampering',run('verify.py',tp,'--source',out/'structure.pdf').returncode!=0)
    case={'case_id':'synthetic-contract-control','materials':[{'path':'structure.pdf'}],
          'output_contract':{'type':'object','additionalProperties':False,'required':['case_id','status','temperature','evidence'],
                             'properties':{'case_id':{'type':'string'},'status':{'enum':['success','partial']},'temperature':{'type':'integer'},'evidence':{'type':'array','minItems':1}}}}
    case_path=out/'case.json';case_path.write_text(json.dumps(case),encoding='utf-8')
    r=run('case_workflow.py','prepare','--case',case_path,'--work',out/'work','--out',out/'delivery','--ocr','never')
    check('case_prepare_saves_honest_partial_and_contract_plan',r.returncode==0 and json.loads((out/'delivery/result.json').read_text())['status']=='partial')
    parsed=json.loads((out/'delivery/documents/document-01/parsed.json').read_text(encoding='utf-8'))
    line=next(l for p in parsed['pages'] for l in p['lines'] if '300 K' in l['text'])
    values={'case_id':case['case_id'],'status':'success','temperature':300,
            'evidence':[{'source_id':'document-01','element_id':line['id'],'quote':line['text'],'page':line['page']}]}
    vp=out/'answers.json';vp.write_text(json.dumps(values),encoding='utf-8')
    final=run('case_workflow.py','finalize','--work',out/'work','--out',out/'delivery','--values',vp)
    check('valid_actual_contract_and_evidence_accepted',final.returncode==0,final.stdout)
    values['temperature']='300';values['evidence'][0]['quote']='Temperature was 900 K'
    vp.write_text(json.dumps(values),encoding='utf-8')
    bad=run('case_workflow.py','finalize','--work',out/'work','--out',out/'delivery','--values',vp)
    errors=json.loads((out/'delivery/delivery-validation.json').read_text(encoding='utf-8'))['errors']
    check('wrong_type_and_forged_quote_rejected',bad.returncode==2 and len(errors)>=2,errors)
    check('failed_validation_cannot_leave_success_status',json.loads((out/'delivery/result.json').read_text())['status']=='partial')
    values.pop('temperature');vp.write_text(json.dumps(values),encoding='utf-8')
    missing=run('case_workflow.py','finalize','--work',out/'work','--out',out/'delivery','--values',vp)
    check('missing_required_field_rejected',missing.returncode==2)
    report={'fixture_kind':'generated development controls, not official cases','checks':checks,
            'checks_passed':sum(c['passed'] for c in checks),'checks_total':len(checks),'passed':all(c['passed'] for c in checks)}
    (out/'verification-v2.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    raise SystemExit(main(a.out))

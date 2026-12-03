#!/usr/bin/env python3
"""Real Pandoc integration with caller-supplied APA and numeric CSL files.

No styles or precomputed output bundled. Run regression.py first for the generated inputs.
"""
import argparse
import copy
import json
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import csl_render
import docx_adapter
import library


def run(source,out,apa,numeric):
    source,out=Path(source),Path(out)
    out.mkdir(parents=True,exist_ok=True)
    checks=[]
    def check(name,condition):
        checks.append({'name':name,'passed':bool(condition)})
        print(('PASS ' if condition else 'FAIL ')+name,flush=True)
    graph=json.loads((source/'library.json').read_text(encoding='utf-8'))
    reports={}
    for name,style in [('apa',apa),('numeric',numeric)]:
        destination=out/name
        report=csl_render.render(source/'manuscript-keyed.md',graph,style,destination)
        reports[name]=report
        md=(destination/'manuscript.md').read_text(encoding='utf-8')
        dump=docx_adapter.inspect(destination/'manuscript.docx')
        text='\n'.join(p['text'] for ps in dump['parts'].values() for p in ps)
        check(name+' actual citeproc bibliography contains precisely cited records',set(report['reference_keys'])=={'alpha','beta'})
        check(name+' rendered Markdown has bibliography','Different population' in md and 'Protected DNA study' in md)
        check(name+' rendered Markdown retains citation rendering',('First source (Zhang, 2022)' in md) if name=='apa' else bool(re.search(r'First source\s+\\?\[1\\?\]',md)))
        check(name+' Word readback has actual formatted citation','First source (Zhang, 2022)' in text if name=='apa' else 'First source [1]' in text)
        check(name+' Word readback has full cited titles','Different population' in text and 'Protected DNA study' in text)
        check(name+' Word retains native equation',sum(len(p.get('math',[])) for ps in dump['parts'].values() for p in ps)==1)
        check(name+' corporate author and article number preserved','Clinical Research and Methods Group' in text and 'e314' in text)
        check(name+' BibTeX title protection braces decoded','{DNA}' not in text)
        check(name+' uncited source excluded from final list','Uncited source' not in text and 'Unrelated title' not in text)
    same_year=library.deduplicate([
        {'id':'z','title':'Zeta discovery','author':[{'family':'Jones','given':'Ada'}],'year':'2020','type':'article','container-title':'Example Journal'},
        {'id':'a','title':'Alpha discovery','author':[{'family':'Jones','given':'Ada'}],'year':'2020','type':'article','container-title':'Example Journal'}])
    (out/'same-year.md').write_text('Generated example [@z; @a].\n',encoding='utf-8')
    csl_render.render(out/'same-year.md',same_year,apa,out/'same-year')
    actual=(out/'same-year/manuscript.md').read_text(encoding='utf-8')
    check('Real APA same-year suffixes appear in text and bibliography','2020a' in actual and '2020b' in actual)
    check('Real APA bibliography sorted by title',actual.index('Alpha discovery')<actual.index('Zeta discovery'))
    try:
        (out/'unknown.md').write_text('Unknown [@unknown].\n',encoding='utf-8')
        csl_render.render(out/'unknown.md',graph,apa,out/'unknown')
    except ValueError:
        check('Actual renderer rejects unknown citation',True)
    else:
        check('Actual renderer rejects unknown citation',False)
    result={'passed':sum(c['passed'] for c in checks),'total':len(checks),'checks':checks,
            'reports':reports,'scope':'Real Pandoc citeproc on generated development sources and externally supplied CSL. No official benchmark or semantic support score.',
            'docx_preview_status':'Native DOCX visual rendering not performed; XML/content readback only.'}
    library.save(out/'verification.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('checks','reports')}))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',required=True)
    p.add_argument('--out',required=True)
    p.add_argument('--apa-csl',required=True)
    p.add_argument('--numeric-csl',required=True)
    a=p.parse_args()
    result=run(a.source,a.out,a.apa_csl,a.numeric_csl)
    raise SystemExit(0 if result['passed']==result['total'] else 1)

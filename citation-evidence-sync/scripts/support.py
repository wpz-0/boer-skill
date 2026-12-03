#!/usr/bin/env python3
"""Audit observed claim/source excerpts without pretending to judge entailment."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from library import save


def whitespace(text):
    return re.sub(r'\s+',' ',text).strip()


def source_text(path, page=None):
    path = Path(path)
    if path.suffix.lower() == '.pdf':
        if not isinstance(page,int) or page < 1:
            raise ValueError('PDF evidence requires one-based physical page')
        try:
            import fitz
        except ImportError:
            raise ValueError('PyMuPDF unavailable: inspect page with runtime tool and retain explicit unverified status')
        with fitz.open(path) as document:
            if page > len(document):
                raise ValueError('PDF evidence page exceeds actual page count')
            text = document[page-1].get_text(sort=True)
    else:
        text = path.read_text(encoding='utf-8-sig')
    return text,hashlib.sha256(path.read_bytes()).hexdigest()


def audit(claims, manuscript, citation_map=None):
    errors, warnings, observations = [],[],[]
    if not isinstance(claims,list):
        raise ValueError('Claims file must be an array of actual claim objects')
    ids = [c.get('claim_id') for c in claims]
    if len(ids) != len(set(ids)) or any(not i for i in ids):
        errors.append('Each claim needs a unique nonempty claim_id')
    canonical = set(citation_map.get('order',[])) if citation_map else None
    cached = {}
    for claim in claims:
        cid = claim.get('claim_id','[missing]')
        if not claim.get('revised_text') or whitespace(claim['revised_text']) not in whitespace(manuscript):
            errors.append(str(cid)+': exact revised_text not found in delivered manuscript')
        keys = claim.get('cited_keys',[])
        if canonical is not None and set(keys)-canonical:
            errors.append(str(cid)+': cited_keys absent from actual citation graph')
        judgment = claim.get('judgment','unresolved')
        if judgment not in ('supports','partial','contradicts','unresolved'):
            errors.append(str(cid)+': unknown support judgment')
        evidence = claim.get('evidence',[])
        observed_keys = set()
        if judgment == 'supports' and (not evidence or not keys or not claim.get('reasoning')):
            errors.append(str(cid)+': supports requires cited keys, observed evidence and reasoning')
        for ev in evidence:
            report = {'claim_id':cid,'key':ev.get('key'),'path':ev.get('path'),'page':ev.get('page')}
            key = (ev.get('path'),ev.get('page'))
            try:
                if not ev.get('path'):
                    raise ValueError('Need local observed source/saved response; a URL alone is not an observed excerpt')
                if key not in cached:
                    cached[key]=source_text(ev['path'],ev.get('page'))
                actual,digest = cached[key]
                excerpt = ev.get('quote','')
                if not excerpt.strip():
                    raise ValueError('Evidence quote is empty')
                if whitespace(excerpt) not in whitespace(actual):
                    raise ValueError('Quote not observed at specified source location')
                if ev.get('sha256') and ev['sha256'] != digest:
                    raise ValueError('Source hash does not match evidence snapshot')
                if ev.get('key') not in keys:
                    raise ValueError('Evidence key is not in this claim citation list')
                report.update(status='excerpt_observed',sha256=digest)
                observed_keys.add(ev['key'])
            except Exception as exc:
                report.update(status='unresolved',reason=type(exc).__name__+': '+str(exc))
                if judgment == 'supports':
                    errors.append(str(cid)+': claimed support has invalid source evidence: '+str(exc))
                else:
                    warnings.append(str(cid)+': unresolved source evidence: '+str(exc))
            observations.append(report)
        if judgment == 'supports' and set(keys)-observed_keys:
            errors.append(str(cid)+': some claimed supporting keys lack observed excerpts')
        if judgment != 'supports':
            warnings.append(str(cid)+': '+str(judgment)+'; retain qualification/open issue')
    if not claims:
        warnings.append('No claims supplied; not proof that requested claim verification is complete')
    return {'status':'passed' if not errors else 'failed','claims':len(claims),'errors':errors,'warnings':warnings,
            'source_observations':observations,'semantic_entailment_certified':False,
            'boundary':'Verifies excerpt occurrence, source hash and claim presence. Agent must judge context and entailment, including every requested material claim.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--claims',required=True)
    p.add_argument('--manuscript',required=True)
    p.add_argument('--map')
    p.add_argument('--out',required=True)
    a=p.parse_args()
    claims=json.loads(Path(a.claims).read_text(encoding='utf-8'))
    mapping=json.loads(Path(a.map).read_text(encoding='utf-8')) if a.map else None
    result=audit(claims,Path(a.manuscript).read_text(encoding='utf-8'),mapping)
    save(a.out,result)
    print(json.dumps({k:v for k,v in result.items() if k!='source_observations'}))
    raise SystemExit(0 if result['status']=='passed' else 2)


if __name__=='__main__':
    main()

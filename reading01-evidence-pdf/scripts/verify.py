#!/usr/bin/env python3
"""Check provenance/coverage invariants, not semantic extraction accuracy."""
import argparse
import json
import math
from pathlib import Path
import sys


def verify(path):
    data=json.loads(path.read_text(encoding='utf-8'))
    errors=[]
    ids=set()
    counts={'pages':0,'lines':0,'tables':0,'cells':0}
    if not data.get('sha256') or len(data['sha256']) != 64:
        errors.append('input SHA256 missing')
    for page in data['pages']:
        counts['pages']+=1
        local={l['id'] for l in page['lines']}
        accounted=page['reading_order']+page['excluded_marginalia']
        if len(accounted) != len(set(accounted)) or set(accounted) != local:
            errors.append(f'p{page["page"]}: lost or duplicated reading-order lines')
        paragraph_ids=[i for p in page['paragraphs'] for i in p['line_ids']]
        if paragraph_ids != page['reading_order']:
            errors.append(f'p{page["page"]}: paragraphs do not preserve reading order')
        for line in page['lines']:
            counts['lines']+=1
            if line['id'] in ids:
                errors.append('duplicate ID '+line['id'])
            ids.add(line['id'])
            b=line['bbox']; r=page['rect']
            if len(b)!=4 or any(not math.isfinite(v) for v in b) or not (b[0]<=b[2] and b[1]<=b[3]):
                errors.append('invalid bbox '+line['id'])
            elif b[0] < r[0]-2 or b[1] < r[1]-2 or b[2] > r[2]+2 or b[3] > r[3]+2:
                errors.append('bbox outside page '+line['id'])
            if line['text'] != ''.join(s['text'] for s in line['spans']):
                errors.append('span text mismatch '+line['id'])
        for table in page['tables']:
            counts['tables']+=1
            if not set(table['line_ids']) <= local:
                errors.append('dangling table evidence '+table['id'])
            if not (path.parent/(table['id']+'.json')).is_file():
                errors.append('missing table export '+table['id'])
            counts['cells']+=len(table['cells'])
        for file in page.get('preview',{}).values():
            if not (path.parent/file).is_file():
                errors.append('missing preview '+file)
    if not counts['pages']:
        errors.append('no pages parsed')
    return {'check':'provenance_and_coverage_only','passed':not errors,'counts':counts,'errors':errors}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('parsed',type=Path)
    a=p.parse_args()
    result=verify(a.parsed)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    sys.exit(0 if result['passed'] else 1)

#!/usr/bin/env python3
"""Read bounded actual evidence without dumping the whole document into context."""
import argparse
import json
from pathlib import Path
import re

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('parsed',type=Path)
p.add_argument('--query',default='')
p.add_argument('--page',type=int)
p.add_argument('--id')
p.add_argument('--facts',action='store_true')
p.add_argument('--limit',type=int,default=12)
p.add_argument('--max-chars',type=int,default=12000)
a=p.parse_args()
d=json.loads(a.parsed.read_text(encoding='utf-8'))
items=[]
if a.facts:
    items=[json.loads(x) for x in (a.parsed.parent/'facts.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
else:
    for page in d['pages']:
        by_id={x['id']:x for x in page['lines']}
        for ident in page['reading_order'] + page['excluded_marginalia']:
            line=by_id[ident]
            items.append({k:line[k] for k in ('id','page','bbox','text','kind','method','spans')})
        if a.id:
            items.extend(page['tables'])
            items.extend(page['paragraphs'])
    if a.id:
        items.extend(x for group in d.get('structure',{}).values() if isinstance(group,list) for x in group if isinstance(x,dict))
if a.page:
    items=[x for x in items if x.get('page')==a.page]
if a.id:
    items=[x for x in items if x.get('id')==a.id]
if a.query:
    query=a.query.casefold()
    words=re.findall(r'\w+',query)
    def score(x):
        text=str(x.get('text',x.get('quote',x.get('raw_text','')))).casefold()
        return (10 if query in text else 0)+sum(word in text for word in words)
    items=sorted([x for x in items if score(x)>0],key=lambda x:(-score(x),x.get('page',0),x.get('id','')))
selected=items[:a.limit]
output={'source_sha256':d['sha256'],'matches':len(items),'returned':len(selected),
        'truncated':len(selected)<len(items),'items':selected}
text=json.dumps(output,ensure_ascii=False,indent=2)
if len(text)>a.max_chars:
    # Keep valid JSON and never disguise a cropped record as complete evidence.
    while selected and len(json.dumps(output,ensure_ascii=False))>a.max_chars:
        selected.pop()
        output.update(items=selected,returned=len(selected),truncated=True)
    if not selected and items:
        output['note']='A record exceeds the character budget; open parsed.json or increase --max-chars.'
    text=json.dumps(output,ensure_ascii=False,indent=2)
print(text)

#!/usr/bin/env python3
"""Use actual Pandoc citeproc plus an explicit supplied CSL style for final output."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from library import save
from sync import KEY_GROUP, exclusions, managed_body, export_bib


def csl_records(library):
    result=[]
    type_map={'article':'article-journal','jour':'article-journal','journal article':'article-journal',
              'journalarticle':'article-journal','book':'book','inproceedings':'paper-conference',
              'conference':'paper-conference','conf':'paper-conference','incollection':'chapter',
              'phdthesis':'thesis','mastersthesis':'thesis','thes':'thesis','misc':'article'}
    for original in library['records']:
        r={k:v for k,v in original.items() if k not in ('raw_fields','provenance','source','record_index','inherited_fields','year')}
        r['type']=type_map.get(str(r.get('type','')).lower(),r.get('type','article'))
        if re.fullmatch(r'\d{4}',str(original.get('year',''))):
            r['issued']={'date-parts':[[int(original['year'])]]}
        result.append(r)
    return result


def visit(obj):
    if isinstance(obj,dict):
        yield obj
        for value in obj.values():
            yield from visit(value)
    elif isinstance(obj,list):
        for value in obj:
            yield from visit(value)


def render(manuscript,library,csl,out,pandoc='pandoc',reference_doc=None):
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    executable=shutil.which(pandoc) or (pandoc if Path(pandoc).is_file() else None)
    if not executable:
        raise ValueError('Pandoc unavailable; use actual installed renderer or reviewed formatting')
    csl=Path(csl).resolve()
    if not csl.is_file():
        raise ValueError('An explicit actual CSL style is required')
    raw=Path(manuscript).read_text(encoding='utf-8-sig')
    body=managed_body(raw)
    aliases=library.get('aliases',{})
    known={r['id'] for r in library['records']}
    matches=list(KEY_GROUP.finditer(exclusions(body)))
    expected=[]
    for m in reversed(matches):
        ids=re.findall(r'@([\w:.+/-]+)',m.group())
        canonical=[]
        for key in ids:
            seen=set()
            while key in aliases and aliases[key]!=key:
                if key in seen:
                    raise ValueError('Alias cycle at '+key)
                seen.add(key)
                key=aliases[key]
            if key not in known:
                raise ValueError('Unresolved citation key '+key)
            if key not in canonical:
                canonical.append(key)
        expected.extend(canonical)
        body=body[:m.start()]+'['+'; '.join('@'+key for key in canonical)+']'+body[m.end():]
    # Raw source metadata could smuggle a second bibliography or nocite option;
    # keep task data but require Agent review of intentional YAML before use.
    if re.match(r'^\s*---\s*\n',body):
        raise ValueError('Review/remove source YAML metadata before rendering to prevent conflicting CSL/bibliography settings')
    source=out/'reviewed-keyed.md'
    source.write_text(body+'\n',encoding='utf-8')
    (out/'references.bib').write_text(export_bib(library['records']),encoding='utf-8')
    ast=out/'citeproc.json'
    commands=[]

    def execute(args):
        command=[str(executable),*args]
        process=subprocess.run(command,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=90)
        commands.append({'argv':command,'exit_code':process.returncode,'stdout':process.stdout,'stderr':process.stderr})
        save(out/'renderer-log.json',commands)
        if process.returncode:
            raise ValueError('Pandoc failed: '+process.stderr[-2000:])
    # Pandoc's bibliography reader decodes BibTeX grouping/TeX accents/pages;
    # plain CSL JSON must not contain literal BibTeX capitalization braces.
    execute([str(out/'references.bib'),'-f','bibtex','-t','csljson','-o',str(out/'converted.csl.json')])
    converted={r['id']:r for r in json.loads((out/'converted.csl.json').read_text(encoding='utf-8'))}
    normalized=[]
    for original in csl_records(library):
        row=converted.get(original['id'],{}).copy()
        # Preserve supplied CSL-only fields and full issued dates; use native
        # conversion for BibTeX names/titles/page typography.
        for key,value in original.items():
            if key not in row or key=='issued':
                row[key]=value
        if not row.get('page') and original.get('article-number'):
            row['page']=original['article-number']
        normalized.append(row)
    save(out/'references.csl.json',normalized)
    execute([str(source),'-f','markdown+citations','--citeproc','--bibliography='+str((out/'references.csl.json').resolve()),
             '--csl='+str(csl),'-t','json','-o',str(ast)])
    document=json.loads(ast.read_text(encoding='utf-8'))
    citations=[]
    refs=[]
    for node in visit(document.get('blocks',[])):
        if node.get('t')=='Cite':
            citations.extend(item['citationId'] for item in node['c'][0])
        if node.get('t')=='Div' and node.get('c'):
            identifier=node['c'][0][0]
            if identifier.startswith('ref-'):
                refs.append(identifier[4:])
    if set(citations)!=set(expected) or set(refs)!=set(expected) or len(refs)!=len(set(refs)):
        raise ValueError('Actual citeproc AST does not resolve exactly the cited canonical keys: '+str({'expected':sorted(set(expected)),'citations':citations,'references':refs}))
    execute([str(ast),'-f','json','-t','markdown-citations','--wrap=none','-o',str(out/'manuscript.md')])
    docx_args=[str(ast),'-f','json','-t','docx','-o',str(out/'manuscript.docx')]
    if reference_doc:
        docx_args+=['--reference-doc='+str(Path(reference_doc).resolve())]
    execute(docx_args)
    execute([str(ast),'-f','json','-t','html','--standalone','--metadata','title=Revised manuscript','-o',str(out/'manuscript.html')])
    version=subprocess.run([str(executable),'--version'],capture_output=True,text=True,encoding='utf-8',timeout=10).stdout.splitlines()[0]
    report={'status':'rendered','renderer':version,'csl_path':str(csl),'csl_sha256':hashlib.sha256(csl.read_bytes()).hexdigest(),
            'citation_keys':sorted(set(citations)),'reference_keys':refs,'citation_occurrences':len(matches),
            'actual_citeproc_ast_checked':True,'source_claim_support_checked':False,
            'docx_visual_review':'pending; HTML is an additional view, not a rendered DOCX preview',
            'limits':'New DOCX generated from reviewed Markdown. Native original layout is not preserved; use patch adapter or native document tools when that is required.',
            'artifacts':[{ 'path':str((out/name).resolve()),'sha256':hashlib.sha256((out/name).read_bytes()).hexdigest()}
                         for name in ('manuscript.md','manuscript.docx','manuscript.html','citeproc.json','references.csl.json')]}
    save(out/'csl-render-report.json',report)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manuscript',required=True)
    p.add_argument('--library',required=True)
    p.add_argument('--csl',required=True)
    p.add_argument('--out',required=True)
    p.add_argument('--pandoc',default='pandoc')
    p.add_argument('--reference-doc')
    a=p.parse_args()
    report=render(a.manuscript,json.loads(Path(a.library).read_text(encoding='utf-8')),a.csl,a.out,a.pandoc,a.reference_doc)
    print(json.dumps({k:v for k,v in report.items() if k not in ('artifacts',)}))


if __name__=='__main__':
    main()

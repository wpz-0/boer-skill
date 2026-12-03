#!/usr/bin/env python3
"""Prepare actual cases, then validate Agent-authored answers and evidence."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def save(path,value):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def contract_schema(contract):
    if not contract:
        return {'type':'object','required':['case_id','status'],'properties':{'case_id':{},'status':{'type':'string'}}}
    if isinstance(contract,dict) and ('properties' in contract or '$schema' in contract or contract.get('type')=='object'):
        return contract
    fields=contract.get('fields') if isinstance(contract,dict) else contract
    if isinstance(fields,list):
        props={}; required=[]
        for field in fields:
            if isinstance(field,str):name,definition,needed=field,{},True
            elif isinstance(field,dict) and isinstance(field.get('name'),str):
                name=field['name']; definition={k:v for k,v in field.items() if k not in ('name','required')};needed=field.get('required',True)
            else:raise ValueError('Unrecognized output_contract fields; Agent must interpret the actual contract.')
            props[name]=definition
            if needed:required.append(name)
        return {'type':'object','properties':props,'required':required}
    if isinstance(contract,dict):
        return {'type':'object','required':list(contract), 'properties':{k:v if isinstance(v,dict) else {'description':str(v)} for k,v in contract.items()}}
    raise ValueError('Output contract is prose; read it and provide an explicit schema instead of guessing types.')


def validate(value,schema):
    def external(node):
        if isinstance(node,dict):
            return any(k=='$ref' and isinstance(v,str) and not v.startswith('#') or external(v) for k,v in node.items())
        return isinstance(node,list) and any(external(x) for x in node)
    if external(schema):
        return ['Remote schema references are not fetched; supply local resolved schemas.']
    try:
        import jsonschema
    except ImportError:
        jsonschema=None
    if jsonschema:
        cls=jsonschema.validators.validator_for(schema);cls.check_schema(schema)
        return [str(list(e.absolute_path))+': '+e.message for e in cls(schema).iter_errors(value)]
    errors=[]
    supported={'type','required','properties','items','additionalProperties','enum','const','minItems','maxItems','description','title','$schema','$id'}
    types={'object':lambda x:isinstance(x,dict),'array':lambda x:isinstance(x,list),'string':lambda x:isinstance(x,str),
           'number':lambda x:type(x) in (int,float),'integer':lambda x:type(x) is int,'boolean':lambda x:type(x) is bool,'null':lambda x:x is None}
    def walk(v,s,path='$'):
        if not isinstance(s,dict):errors.append(path+': unsupported schema; use preinstalled jsonschema');return
        for k in s:
            if k not in supported:errors.append(path+': unsupported keyword '+k+'; use preinstalled jsonschema')
        ts=s.get('type');ts=[ts] if isinstance(ts,str) else ts
        if ts and not any(t in types and types[t](v) for t in ts):errors.append(path+': type mismatch');return
        if 'enum' in s and v not in s['enum']:errors.append(path+': value outside enum')
        if 'const' in s and v!=s['const']:errors.append(path+': const mismatch')
        if isinstance(v,dict):
            for k in s.get('required',[]):
                if k not in v:errors.append(path+'.'+k+': required field missing')
            for k,item in v.items():
                if k in s.get('properties',{}):walk(item,s['properties'][k],path+'.'+k)
                elif s.get('additionalProperties') is False:errors.append(path+'.'+k+': additional property forbidden')
        if isinstance(v,list):
            if len(v)<s.get('minItems',0):errors.append(path+': too few items')
            if len(v)>s.get('maxItems',float('inf')):errors.append(path+': too many items')
            if isinstance(s.get('items'),dict):
                for i,item in enumerate(v):walk(item,s['items'],path+'['+str(i)+']')
    walk(value,schema)
    return errors


def discover(case,base,explicit):
    declared=[]
    def visit(x):
        if isinstance(x,str) and Path(x).suffix.lower()=='.pdf':declared.append(x)
        elif isinstance(x,list):
            for item in x:visit(item)
        elif isinstance(x,dict):
            for k,v in x.items():
                if k not in ('output_contract','expected_outputs'):visit(v)
    for key in ('materials','material','sources','source','files','input_files','documents','artifacts','pdf','pdf_path'):
        visit(case.get(key))
    candidates=list(explicit or declared)
    if not candidates:candidates=[str(p) for p in sorted(base.rglob('*.pdf'))]
    paths=[]
    for value in candidates:
        p=Path(value);p=p if p.is_absolute() else base/p
        if p.resolve() not in paths:paths.append(p.resolve())
    return paths


def prepare(a):
    case=load(a.case);work=Path(a.work);out=Path(a.out)
    work.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
    partial={'case_id':case.get('case_id'),'status':'partial','sources':[],
             'uncertainty':['Actual task answers and original-page verification have not yet been completed.']}
    save(out/'result.json',partial)
    schema=contract_schema(case.get('output_contract'))
    save(work/'contract-plan.json',{'case_id':case.get('case_id'),'original_output_contract':case.get('output_contract'),
                                   'schema':schema,'required_fields':schema.get('required',[])})
    capabilities={'pymupdf':importlib.util.find_spec('pymupdf') is not None or importlib.util.find_spec('fitz') is not None,
                  'poppler_text':shutil.which('pdftotext'),'poppler_render':shutil.which('pdftoppm'),
                  'jsonschema':importlib.util.find_spec('jsonschema') is not None}
    save(work/'capabilities.json',capabilities)
    records=[];issues=[];started=time.monotonic()
    paths=discover(case,Path(a.case).resolve().parent,a.pdf)
    for number,pdf in enumerate(paths,1):
        record={'source_id':f'document-{number:02d}','input':str(pdf),'status':'partial'}
        dest=out/'documents'/record['source_id'];dest.mkdir(parents=True,exist_ok=True)
        if not pdf.is_file():
            record['reason']='declared material does not exist';records.append(record);continue
        record['sha256']=digest(pdf)
        script='parse_pdf.py' if capabilities['pymupdf'] else 'extract_fallback.py'
        command=[sys.executable,'-X','utf8',str(HERE/script),str(pdf),'--out',str(dest)]
        if script=='parse_pdf.py':
            with_pdf_pages='1'  # Preview page 1 cheaply; targeted regions are rendered after reading the brief.
            command+=['--ocr',a.ocr,'--preview-pages',with_pdf_pages,'--language',a.language]
            if a.tessdata:command+=['--tessdata',a.tessdata]
        try:
            remaining=min(a.per_document_seconds,a.total_seconds-(time.monotonic()-started))
            if remaining<=0:raise TimeoutError('case extraction time budget exhausted')
            run=subprocess.run(command,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=remaining)
            (dest/'run.log').write_text(run.stdout+'\n'+run.stderr,encoding='utf-8')
            record['exit_code']=run.returncode
            if (dest/'parsed.json').is_file():
                parsed=load(dest/'parsed.json');record.update(status=parsed['status'],parsed_path=(dest/'parsed.json').relative_to(out).as_posix(),
                    physical_pages=parsed.get('page_count'),issues=parsed.get('uncertainty',[]))
            else:record['reason']='extractor did not produce parsed.json; inspect retained error.json and run.log'
        except (subprocess.TimeoutExpired,TimeoutError) as exc:
            record['reason']=str(exc);record['timed_out']=True
        records.append(record)
        partial['sources']=records
        save(out/'result.json',partial)
    if not paths:issues.append('No actual PDF material was found; inspect case paths and resources.yaml.')
    plan={'case_id':case.get('case_id'),'case_path':str(Path(a.case).resolve()),'case_sha256':digest(a.case),
          'schema':schema,'documents':records,'issues':issues,'output_root':str(out.resolve())}
    save(work/'case-plan.json',plan)
    lines=['# Actual-case reading plan',f'case_id: {case.get("case_id")}',
           'Read task.md and the original output_contract. No answers are inferred from field names.',
           'Required top-level fields: '+', '.join(schema.get('required',[])),
           'For each document read brief.md, then retrieve evidence.py --facts / --query / --page / --id.',
           'Inspect all task-critical page regions. Fill answers.json using actual evidence; finalize does not write answers for you.']
    lines.extend(json.dumps(r,ensure_ascii=False) for r in records)
    lines.extend(issues)
    (work/'brief.md').write_text('\n\n'.join(lines),encoding='utf-8')
    return {'case_id':case.get('case_id'),'documents':len(records),'issues':issues,'status':'partial','next':'Read brief.md, verify source regions and author answers.json.'}


def finalize(a):
    plan=load(Path(a.work)/'case-plan.json');out=Path(a.out)
    result=load(a.values);errors=[];source_checks=[];evidence={}
    if digest(plan['case_path'])!=plan['case_sha256']:errors.append('case.json changed after prepare; re-prepare the actual input')
    if result.get('case_id')!=plan['case_id']:errors.append('case_id must exactly match the original case')
    for record in plan['documents']:
        if not record.get('parsed_path'):
            errors.append(record['source_id']+': source was not parsed');continue
        path=out/record['parsed_path'];parsed=load(path)
        from verify import verify
        checks=verify(path,record['input'])
        source_checks.append({'source_id':record['source_id'],**checks})
        errors.extend(record['source_id']+': '+e for e in checks['errors'])
        for page in parsed['pages']:
            for line in page['lines']:
                evidence[(record['source_id'],line['id'])]=line
    evidence_errors=[]
    def inspect(node):
        if isinstance(node,dict):
            if 'source_id' in node and ('element_id' in node or 'line_id' in node):
                key=(node['source_id'],node.get('element_id',node.get('line_id')))
                line=evidence.get(key)
                if line is None:evidence_errors.append('Unknown evidence identifier '+str(key))
                elif node.get('quote') is not None and node['quote'] not in line['text']:evidence_errors.append('Quote is not an exact source-line substring '+str(key))
                elif node.get('page') is not None and node['page']!=line['page']:evidence_errors.append('Evidence physical page mismatch '+str(key))
            if isinstance(node.get('artifact_path'),str):
                path=(out/node['artifact_path']).resolve()
                if not path.is_relative_to(out.resolve()) or not path.is_file():evidence_errors.append('Missing or out-of-output artifact '+node['artifact_path'])
            for item in node.values():inspect(item)
        elif isinstance(node,list):
            for item in node:inspect(item)
    inspect(result)
    errors+=evidence_errors
    errors+=validate(result,plan['schema'])
    report={'case_id':plan['case_id'],'passed':not errors,'errors':errors,'sources':source_checks,
            'boundary':'Checks establish source bytes, native text/geometry, supplied schema and referenced evidence consistency. Semantic correctness and original-image review remain the Agent responsibility.'}
    if errors and result.get('status') in ('success','complete','completed','ok'):
        save(out/'rejected-result.json',result)
        result['status']='partial'
    save(out/'result.json',result);save(out/'delivery-validation.json',report)
    manifest=[{'path':p.relative_to(out).as_posix(),'bytes':p.stat().st_size,'sha256':digest(p)}
              for p in sorted(out.rglob('*')) if p.is_file() and p.name!='artifacts-manifest.json']
    save(out/'artifacts-manifest.json',manifest)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    prep=sub.add_parser('prepare');prep.add_argument('--case',required=True);prep.add_argument('--work',required=True);prep.add_argument('--out',required=True)
    prep.add_argument('--pdf',nargs='+');prep.add_argument('--ocr',choices=['auto','never','always'],default='auto')
    prep.add_argument('--language',default='eng');prep.add_argument('--tessdata');prep.add_argument('--per-document-seconds',type=int,default=180);prep.add_argument('--total-seconds',type=int,default=420)
    fin=sub.add_parser('finalize');fin.add_argument('--work',required=True);fin.add_argument('--out',required=True);fin.add_argument('--values',required=True)
    args=parser.parse_args()
    try:
        report=prepare(args) if args.command=='prepare' else finalize(args)
        print(json.dumps(report,ensure_ascii=False,indent=2))
        raise SystemExit(0 if report.get('passed',True) else 2)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print(json.dumps({'status':'partial','error':str(exc),'action':'Inspect retained partial artifacts and correct actual inputs or answers.'},ensure_ascii=False),file=sys.stderr)
        raise SystemExit(2)

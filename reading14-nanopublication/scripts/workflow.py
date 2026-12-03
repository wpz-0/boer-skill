#!/usr/bin/env python3
"""Case preparation, exact candidate spans and contract-aware final delivery."""
import argparse
import copy
import csv
import importlib.util
import json
from pathlib import Path
import re
import sys
from datetime import datetime, timezone

spec=importlib.util.spec_from_file_location('np_core',Path(__file__).with_name('np.py'))
core=importlib.util.module_from_spec(spec); spec.loader.exec_module(core)
SUFFIXES={'.pdf','.docx','.txt','.md','.html','.htm','.json','.xml'}
RESULT_CUES=re.compile(r'\b(?:show\w*|find\w*|found|achiev\w*|reduc\w*|increas\w*|decreas\w*|outperform\w*|propos\w*|result\w*|limit\w*|conclu\w*|however|improv\w*|associat\w*|correlat\w*|significan\w*|inhibit\w*|activat\w*|support\w*)\b|结果|发现|表明|提出|降低|提高|增加|相关|局限|不足|假设|抑制|激活|支持',re.I)


def load(path): return core.read(path)
def save(path,data): core.write(path,data)


def schema_for(case):
    contract=case.get('output_contract',{})
    if isinstance(contract,dict) and isinstance(contract.get('schema'),dict):
        return contract['schema']
    if isinstance(contract,dict) and ('properties' in contract or 'required' in contract or 'type' in contract):
        return contract
    # Descriptive field maps/lists are retained without inventing semantic values.
    fields=contract.get('fields',contract.get('required_fields',[])) if isinstance(contract,dict) else contract
    if isinstance(fields,list):
        names=[x if isinstance(x,str) else x.get('name') for x in fields if isinstance(x,(str,dict))]
        return {'type':'object','required':[n for n in names if n], 'properties':{n:{} for n in names if n}}
    if isinstance(fields,dict):
        return {'type':'object','required':list(fields),'properties':{k:v if isinstance(v,dict) else {'description':str(v)} for k,v in fields.items()}}
    if isinstance(contract,dict) and contract:
        return {'type':'object','required':list(contract),'properties':{k:{'description':str(v)} for k,v in contract.items()}}
    return {'type':'object','required':[],'properties':{}}


def validate_schema(value,schema):
    try:
        import jsonschema
        cls=jsonschema.validators.validator_for(schema)
        cls.check_schema(schema)
        # Resolve local references only. No remote fetch or silent partial schema.
        def has_remote(node):
            if isinstance(node,dict):
                return any((k=='$ref' and isinstance(v,str) and not v.startswith('#')) or has_remote(v) for k,v in node.items())
            return isinstance(node,list) and any(has_remote(x) for x in node)
        if has_remote(schema):
            return [{'path':'$','message':'remote schema reference requires an explicitly supplied local schema'}]
        return [{'path':'$'+''.join('['+str(p)+']' for p in e.absolute_path),'message':e.message}
                for e in cls(schema).iter_errors(value)]
    except ImportError:
        pass
    except Exception as e:
        return [{'path':'$','message':'schema validation unavailable: '+str(e)}]
    # Dependency-free subset, fails visibly on unsupported assertions.
    errors=[]
    annotations={'title','description','default','examples','$schema','$id','$defs','definitions'}
    supported={'type','properties','required','items','enum','const','additionalProperties','minItems','maxItems','minLength','maxLength','minimum','maximum','pattern','uniqueItems','allOf','anyOf','oneOf','$ref'}
    def fail(path,message): errors.append({'path':path,'message':message})
    def walk(v,s,path,depth=0):
        if depth>50: fail(path,'schema recursion limit'); return
        if isinstance(s,bool):
            if not s: fail(path,'false schema')
            return
        if not isinstance(s,dict): fail(path,'invalid schema object'); return
        for key in s:
            if key not in supported|annotations: fail(path,'unsupported schema keyword '+key+'; use preinstalled jsonschema')
        if '$ref' in s:
            ref=s['$ref']
            if not ref.startswith('#/'): fail(path,'only local JSON Pointer schema references supported'); return
            target=schema
            try:
                for token in ref[2:].split('/'): target=target[token.replace('~1','/').replace('~0','~')]
                walk(v,target,path,depth+1)
            except (KeyError,TypeError): fail(path,'unresolved schema reference '+ref)
        tests={'object':lambda x:isinstance(x,dict),'array':lambda x:isinstance(x,list),
               'string':lambda x:isinstance(x,str),'integer':lambda x:type(x) is int,
               'number':lambda x:type(x) in (int,float),'boolean':lambda x:type(x) is bool,'null':lambda x:x is None}
        types=s.get('type'); types=[types] if isinstance(types,str) else types
        if types and not any(t in tests and tests[t](v) for t in types): fail(path,'type mismatch'); return
        if 'enum' in s and not any(type(v) is type(x) and v==x for x in s['enum']): fail(path,'value outside enum')
        if 'const' in s and (type(v) is not type(s['const']) or v!=s['const']): fail(path,'const mismatch')
        if isinstance(v,dict):
            for key in s.get('required',[]):
                if key not in v: fail(path+'.'+key,'required field missing')
            for key,item in v.items():
                if key in s.get('properties',{}): walk(item,s['properties'][key],path+'.'+key,depth+1)
                elif s.get('additionalProperties') is False: fail(path+'.'+key,'additional property forbidden')
                elif isinstance(s.get('additionalProperties'),dict): walk(item,s['additionalProperties'],path+'.'+key,depth+1)
        if isinstance(v,list):
            if 'minItems' in s and len(v)<s['minItems']: fail(path,'too few items')
            if 'maxItems' in s and len(v)>s['maxItems']: fail(path,'too many items')
            if s.get('uniqueItems') and len({core.canonical(x) for x in v})!=len(v): fail(path,'duplicate array items')
            for i,item in enumerate(v):
                if isinstance(s.get('items'),(dict,bool)): walk(item,s['items'],path+'['+str(i)+']',depth+1)
        if isinstance(v,str):
            if 'minLength' in s and len(v)<s['minLength']: fail(path,'string too short')
            if 'maxLength' in s and len(v)>s['maxLength']: fail(path,'string too long')
            if 'pattern' in s and not re.search(s['pattern'],v): fail(path,'pattern mismatch')
        if type(v) in (int,float):
            if 'minimum' in s and v<s['minimum']: fail(path,'below minimum')
            if 'maximum' in s and v>s['maximum']: fail(path,'above maximum')
        for key in ('allOf','anyOf','oneOf'):
            if key not in s: continue
            matches=0
            for child in s[key]:
                before=len(errors); walk(v,child,path,depth+1)
                matches+=len(errors)==before; del errors[before:]
            if key=='allOf' and matches!=len(s[key]) or key=='anyOf' and not matches or key=='oneOf' and matches!=1:
                fail(path,key+' not satisfied')
    walk(value,schema,'$')
    return errors


def material_paths(case,case_path,explicit=None):
    root=Path(case_path).resolve().parent
    declared=[]
    def collect(node):
        if isinstance(node,dict):
            for key,item in node.items():
                if key in ('output_contract','expected_outputs'): continue
                if key in ('path','file','filename','pdf','pdf_path','material_path','document','text_path','content_path') and isinstance(item,str): declared.append(item)
                else: collect(item)
        elif isinstance(node,list):
            for item in node:
                if isinstance(item,str) and Path(item).suffix.lower() in SUFFIXES: declared.append(item)
                else: collect(item)
    for key in ('materials','source','sources','documents','artifacts','input_files','files'):
        collect(case.get(key,{}))
    items=list(explicit or declared)
    if not items:
        items=[str(p) for p in sorted(root.rglob('*')) if p.is_file() and p.suffix.lower() in SUFFIXES and p.name not in ('case.json','task.md','resources.yaml','config.json','challenge.json')]
    paths=[]
    for item in items:
        p=Path(item)
        if not p.is_absolute(): p=root/p
        p=p.resolve()
        if p not in paths: paths.append(p)
    return paths


def candidates(index,limit=100):
    buckets=[]
    for source in index['sources']:
        source_candidates=[]
        for block in source['blocks']:
            text=block['text']; start=0
            if re.match(r'^\[\d+\]\s+[A-Z]',text): continue  # Bibliography entry; still retained in the source index.
            ends=[m.end() for m in re.finditer(r'[。！？]|[.!?](?=\s+[A-Z]|\s*$)',text)]+[len(text)]
            for end in sorted(set(ends)):
                span=text[start:end]; leading=len(span)-len(span.lstrip()); quote=span.strip()
                offset=start+leading; start=end
                if len(quote)<25: continue
                cues=RESULT_CUES.findall(quote); nums=re.findall(r'\d+(?:\.\d+)?',quote)
                if not cues and not nums: continue
                source_candidates.append({'source_id':source['id'],'block_id':block['id'],'page':block['page'],
                    'start':offset,'end':offset+len(quote),'quote':quote,'locator':block['locator'],
                    'cues':cues,'score':min(len(cues),5)+min(len(nums),3),'review_status':'candidate_only'})
        # Favor informative spans while retaining coverage across the document.
        source_candidates.sort(key=lambda x:x['score'],reverse=True)
        buckets.append(source_candidates)
    chosen=[]
    while any(buckets) and len(chosen)<limit:
        for bucket in buckets:
            if bucket and len(chosen)<limit: chosen.append(bucket.pop(0))
    for number,c in enumerate(chosen,1): c['candidate_id']=f'CAND{number:04d}'
    return chosen


def prepare(case_path,work,out,explicit=None,metadata=None,limit=100):
    case=load(case_path); work=Path(work); out=Path(out)
    work.mkdir(parents=True,exist_ok=True); out.mkdir(parents=True,exist_ok=True)
    partial={'case_id':case.get('case_id'),'status':'partial','assertions':[], 'sources':[],
             'uncertainties':['Source reading and claim extraction have not yet been completed.']}
    save(out/'result.json',partial)  # Written before any extraction that might fail.
    paths=material_paths(case,case_path,explicit)
    index=core.index_sources(paths,metadata)
    save(work/'source-index.json',index)
    save(work/'metadata.json',{s['id']:s['metadata'] for s in index['sources']})
    cand=candidates(index,limit); save(work/'candidates.json',cand)
    schema=schema_for(case)
    plan={key:{'schema':definition,'required':key in schema.get('required',[]),'filled_by':'Agent must inspect original field meaning'} for key,definition in schema.get('properties',{}).items()}
    for key in schema.get('required',[]): plan.setdefault(key,{'schema':{},'required':True,'filled_by':'Agent'})
    save(work/'contract-plan.json',{'original_output_contract':case.get('output_contract'), 'schema':schema, 'fields':plan})
    save(work/'claims.json',{'case_id':case.get('case_id'),'claims':[], 'uncertainties':[], 'change_log':[]})
    brief=['# Actual case preparation',f'case_id: {case.get("case_id")}',f'Materials: {len(paths)}; indexed: {len(index["sources"])}',
           'Read task.md and case.json for exact requested coverage/count/language.',
           'Candidates are exact source spans, not assertions or evidence support verdicts.']
    for source in index['sources']:
        brief.extend(['\n## Source '+source['id'],source['path'], 'SHA256 '+source['sha256'],
                      'Metadata to verify: '+core.canonical(source['metadata']),
                      'Preview of first blocks (check title page before adding metadata):'])
        brief.extend(b['id']+' '+b['text'][:1200] for b in source['blocks'][:3])
    brief.append('\n## Required fields\n'+', '.join(schema.get('required',[])))
    (work/'brief.md').write_text('\n\n'.join(brief),encoding='utf-8')
    lines=['# Candidate map - inspect original context before asserting']
    for c in cand:
        lines.extend([f'\n## {c["candidate_id"]} | {c["source_id"]} | {c["block_id"]} | page {c["page"]} | [{c["start"]},{c["end"]})',c['quote']])
    (work/'candidates.md').write_text('\n'.join(lines),encoding='utf-8')
    partial.update(sources=[{k:s[k] for k in ('id','path','sha256','metadata')} for s in index['sources']],unavailable=index['unavailable'])
    save(out/'result.json',partial)
    return {'case_id':case.get('case_id'),'sources':len(index['sources']),'candidates':len(cand),'unavailable':index['unavailable']}


def build_work(work,out,creator=None):
    work=Path(work); index=load(work/'source-index.json'); payload=load(work/'claims.json')
    cmap={c['candidate_id']:c for c in load(work/'candidates.json')}
    payload=copy.deepcopy(payload)
    for claim in payload['claims']:
        for e in claim.get('evidence',[]):
            if not e.get('candidate_id'): continue
            if e['candidate_id'] not in cmap: raise ValueError('unknown candidate_id '+e['candidate_id'])
            candidate=cmap[e['candidate_id']]
            for key in ('source_id','block_id'):
                if key in e and e[key]!=candidate[key]: raise ValueError('candidate location mismatch for '+key)
                e[key]=candidate[key]
            if 'quote' not in e:
                for key in ('quote','start','end'): e.setdefault(key,candidate[key])
            # A narrower supplied quote is rebound exactly; no stale candidate offsets.
    return core.build(index,payload,out,creator=creator)


def finalize(case_path,index_path,result_path,out,values=None):
    case,index,source=load(case_path),load(index_path),load(result_path)
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    records,report=core.audit(index,source['assertions'],True)
    if source.get('source_index_sha256')!=core.digest(core.canonical(index).encode('utf-8')):
        report['errors'].append({'code':'source_index_changed'})
    if source.get('sources')!=index['sources']:
        report['errors'].append({'code':'exported_source_inventory_changed'})
    if case.get('case_id')!=source.get('case_id'):
        report['errors'].append({'code':'case_id_mismatch'})
    for c in source['assertions']:
        if c.get('nanopub_id')!=core.identity(c): report['errors'].append({'code':'proposition_id_changed','claim_id':c.get('id')})
    report['passed']=not report['errors']
    evidence=[{'claim_id':c['id'],**e} for c in records for e in c.get('evidence',[])]
    inventory=[{k:s[k] for k in ('id','path','sha256','metadata','metadata_missing')} for s in index['sources']]
    defaults={'case_id':case.get('case_id'),'status':source.get('status'),'assertions':records,'claims':records,'nanopublications':records,
              'sources':inventory,'evidence':evidence,'uncertainties':source.get('uncertainties',[]),
              'uncertainty':source.get('uncertainties',[]),'change_log':source.get('change_log',[]),
              'validation':report,'quality_report':report,'provenance':inventory}
    schema=schema_for(case); properties=schema.get('properties',{})
    result={} if schema.get('additionalProperties') is False else {'case_id':case.get('case_id'),'status':source.get('status'),
             'assertions':records,'sources':inventory,'uncertainties':source.get('uncertainties',[]),'change_log':source.get('change_log',[])}
    mapping={}
    for key in set(properties)|set(schema.get('required',[])):
        if key in (values or {}): result[key]=copy.deepcopy(values[key]); mapping[key]='explicit Agent-authored contract value'
        elif key in defaults: result[key]=defaults[key]; mapping[key]='canonical '+key
        else: mapping[key]='unresolved; no automatic semantic mapping'
    if 'case_id' in result and result['case_id']!=case.get('case_id'):
        report['errors'].append({'code':'contract_case_id_mismatch'}); result['case_id']=case.get('case_id')
    contract_errors=validate_schema(result,schema)
    invalid=bool(contract_errors or report['errors'] or source.get('status')!='success')
    # An Agent-supplied value can never promote a failed/partial canonical run.
    if invalid or result.get('status') in ('success','complete','completed') and source.get('status')!='success':
        if 'status' in result:
            allowed=properties.get('status',{}).get('enum',[])
            result['status']=next((s for s in ('partial','failed','unable_to_determine','unable') if not allowed or s in allowed),'partial')
        contract_errors=validate_schema(result,schema)
    report['passed']=not report['errors']
    validation={'case_id':case.get('case_id'),'canonical_validation':report,'contract_errors':contract_errors,
                'contract_mapping':mapping,'passed':report['passed'] and not contract_errors,
                'official_performance_claimed':False}
    save(out/'result.json',result); save(out/'delivery-validation.json',validation)
    (out/'evidence.jsonl').write_text(''.join(core.canonical(e)+'\n' for e in evidence),encoding='utf-8')
    with (out/'evidence.csv').open('w',encoding='utf-8',newline='') as handle:
        keys=['claim_id','source_id','block_id','page','start','end','role','type','quote','source_sha256','locator']
        writer=csv.DictWriter(handle,fieldnames=keys,extrasaction='ignore'); writer.writeheader(); writer.writerows(evidence)
    save(out/'source-provenance.json',inventory)
    notes=['# Evidence inspection report',f'Case: {case.get("case_id")}',f'Canonical status: {source.get("status")}',
           f'Claims: {len(records)}; evidence spans: {len(evidence)}',
           'Mechanical checks do not establish semantic truth. Read all risk findings and Agent review reasons.']
    for c in records:
        notes.extend(['\n## '+c['id'],c['text'],f'{c["status"]} | {c["predicate"]} | {c["polarity"]} | {c["modality"]}'])
        for e in c.get('evidence',[]): notes.extend([f'{e["source_id"]} / {e["block_id"]} / page {e["page"]} / [{e["start"]},{e["end"]}) / {e["role"]}',e['quote']])
    notes.extend(['\n## Contract mapping',core.canonical(mapping),'\n## Validation',core.canonical(validation)])
    (out/'report.md').write_text('\n\n'.join(notes),encoding='utf-8')
    artifacts=[{'path':p.relative_to(out).as_posix(),'sha256':core.digest(p.read_bytes()),'bytes':p.stat().st_size} for p in sorted(out.rglob('*')) if p.is_file() and p!=out/'artifacts-manifest.json']
    save(out/'artifacts-manifest.json',artifacts)
    return validation


def main():
    parser=argparse.ArgumentParser(description=__doc__); sub=parser.add_subparsers(dest='command',required=True)
    prep=sub.add_parser('prepare'); prep.add_argument('--case',required=True); prep.add_argument('--work',required=True); prep.add_argument('--out',required=True)
    prep.add_argument('--materials',nargs='+'); prep.add_argument('--metadata'); prep.add_argument('--limit',type=int,default=100)
    build=sub.add_parser('build'); build.add_argument('--work',required=True); build.add_argument('--out',required=True); build.add_argument('--creator')
    final=sub.add_parser('finalize')
    for key in ('case','index','result','out'): final.add_argument('--'+key,required=True)
    final.add_argument('--values')
    args=parser.parse_args()
    if args.command=='prepare':
        print(core.canonical(prepare(args.case,args.work,args.out,args.materials,load(args.metadata) if args.metadata else None,args.limit)))
        return 0
    if args.command=='build':
        result=build_work(args.work,args.out,args.creator)
        print(core.canonical({'status':result['status'],**result['validation']}))
        return 0 if result['validation']['passed'] else 2
    report=finalize(args.case,args.index,args.result,args.out,load(args.values) if args.values else None)
    print(core.canonical(report)); return 0 if report['passed'] else 2


if __name__=='__main__':
    try: sys.exit(main())
    except (ValueError,OSError,KeyError,TypeError) as e:
        print(core.canonical({'status':'partial','error':str(e),'action':'retain saved partial result; correct input or contract values'}),file=sys.stderr);sys.exit(2)

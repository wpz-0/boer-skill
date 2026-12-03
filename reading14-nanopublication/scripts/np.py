#!/usr/bin/env python3
"""Local source indexing, evidence checks and qualified nanopublication export.

Semantic extraction is done by the host Agent. String checks never prove entailment.
Python 3.9+, stdlib core; optional PyMuPDF/Poppler for PDF.
"""
import argparse
import copy
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from datetime import datetime, timezone
from pathlib import Path

VERSION = '2.0'
RELATIONS = {'increases', 'decreases', 'associated_with', 'causes', 'inhibits',
             'activates', 'has_value', 'outperforms', 'no_significant_difference',
             'supports', 'contradicts', 'reports', 'uses_method', 'uses_material',
             'evaluated_on', 'has_limitation', 'defines', 'underperforms', 'measures',
             'has_property', 'part_of', 'instance_of', 'correlates_with', 'has_parameter', 'proposes'}
STATES = {'supported', 'inferred', 'insufficient_evidence', 'conflicting',
          'unresolved', 'source_unavailable'}
DIMENSIONS = ('subject', 'relation', 'direction', 'scope', 'strength', 'minimality')


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def pages_from_file(path):
    if path.suffix.lower() == '.docx':
        ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        with zipfile.ZipFile(path) as archive:
            root=ET.fromstring(archive.read('word/document.xml'))
        body=root.find('w:body',ns); units=[]
        for node in body:
            if node.tag.endswith('}p'):
                units.append(''.join(t.text or '' for t in node.findall('.//w:t',ns)))
            elif node.tag.endswith('}tbl'):
                for row in node.findall('w:tr',ns):
                    units.append('\t'.join(''.join(t.text or '' for t in cell.findall('.//w:t',ns)) for cell in row.findall('w:tc',ns)))
        return [('\n\n'.join(units),'docx-logical-blocks',None)]
    if path.suffix.lower() in ('.html','.htm'):
        class Visible(HTMLParser):
            def __init__(self):
                super().__init__(); self.parts=[]; self.hidden=0
            def handle_starttag(self,tag,attrs):
                if tag in ('script','style'): self.hidden+=1
                if not self.hidden and tag in ('p','div','h1','h2','h3','tr','br'): self.parts.append('\n\n')
            def handle_endtag(self,tag):
                if tag in ('script','style'): self.hidden=max(0,self.hidden-1)
            def handle_data(self,data):
                if not self.hidden: self.parts.append(data)
        parser=Visible(); parser.feed(path.read_text(encoding='utf-8-sig'))
        return [(''.join(parser.parts),'html-visible-text',None)]
    if path.suffix.lower() != '.pdf':
        return [(t, 'utf8-text', None) for t in path.read_text(encoding='utf-8-sig').split('\f')]
    try:
        import fitz
        with fitz.open(path) as doc:
            if doc.needs_pass:
                raise ValueError('encrypted PDF requires an authorized decrypted copy')
            return [(p.get_text('text', sort=True), 'pymupdf-text', None) for p in doc]
    except ImportError:
        exe = shutil.which('pdftotext')
        if not exe:
            raise ValueError('PDF dependency missing: use preinstalled PyMuPDF or Poppler, or preserve an unresolved source')
        p = subprocess.run([exe, '-layout', '-enc', 'UTF-8', str(path), '-'],
                           capture_output=True, timeout=90, check=True)
        pages = p.stdout.decode('utf-8').split('\f')
        if pages and not pages[-1].strip():
            pages.pop()
        return [(t, 'poppler-layout-text', None) for t in pages]


def make_source(path, metadata=None):
    path = Path(path).resolve()
    data = path.read_bytes()
    sha = digest(data)
    meta = {k: None for k in ('title', 'year', 'doi', 'url', 'version', 'license')}
    meta['authors'] = []
    meta.update(metadata or {})
    missing = {k: 'not supplied or not yet verified from source' for k, v in meta.items() if v is None or v == []}
    blocks, warnings = [], []
    for page, (text, method, _) in enumerate(pages_from_file(path), 1):
        if not text.strip():
            warnings.append({'page': page, 'code': 'no_text', 'action': 'render and OCR; inspect source image'})
        # Blocks are exact spans of the extracted page, not reconstructed sentences.
        spans = list(re.finditer(r'\S(?:.*?\S)?(?=\n\s*\n|\Z)', text, re.S))
        physical=path.suffix.lower()=='.pdf'
        for n, m in enumerate(spans, 1):
            blocks.append({'id': f'p{page}-b{n}', 'page': page if physical else None, 'unit_index':page, 'kind': 'text',
                           'text': m.group(), 'locator': f'physical page {page}, block {n}' if physical else f'logical unit {page}, block {n} (physical page unknown)',
                           'extraction': method, 'page_start': m.start(), 'page_end': m.end()})
    return {'id': 'src-' + sha[:20], 'path': str(path), 'sha256': sha,
            'metadata': meta, 'metadata_missing': missing, 'blocks': blocks, 'warnings': warnings}


def index_sources(paths, metadata=None):
    result = {'schema_version': VERSION, 'sources': [], 'unavailable': []}
    for path in paths:
        try:
            md = metadata or {}
            source = make_source(path, md.get(str(Path(path).resolve()), md.get(Path(path).name, {})))
            if source['id'] in md:
                source['metadata'].update(md[source['id']])
                source['metadata_missing'] = {k: v for k, v in source['metadata_missing'].items()
                                              if source['metadata'].get(k) in (None, [])}
            if not any(s['id'] == source['id'] for s in result['sources']):
                result['sources'].append(source)
        except (OSError, UnicodeError, ValueError, RuntimeError, subprocess.SubprocessError, zipfile.BadZipFile, ET.ParseError, KeyError) as e:
            result['unavailable'].append({'path': str(path), 'reason': str(e)})
    return result


def identity(claim):
    # Includes scope and epistemic status; independent of evidence order and prose.
    return 'urn:sha256:' + digest(canonical({k: claim.get(k) for k in
        ('subject', 'predicate', 'object', 'polarity', 'modality', 'qualifiers')}).encode('utf-8'))


def source_maps(index):
    sources, blocks = {}, {}
    for s in index['sources']:
        if s['id'] in sources:
            raise ValueError('duplicate source ID')
        sources[s['id']] = s
        for b in s['blocks']:
            key = (s['id'], b['id'])
            if key in blocks:
                raise ValueError('duplicate block ID')
            blocks[key] = b
    return sources, blocks


def bind(evidence, sources, blocks):
    e = copy.deepcopy(evidence)
    key = (e.get('source_id'), e.get('block_id'))
    if key not in blocks:
        raise ValueError('source_id/block_id does not exist')
    block, source = blocks[key], sources[key[0]]
    quote = e.get('quote')
    if not isinstance(quote, str) or not quote.strip():
        raise ValueError('quote must be nonempty original text')
    positions = [m.start() for m in re.finditer('(?=' + re.escape(quote) + ')', block['text'])]
    if not positions:
        raise ValueError('quote is not an exact substring of indexed block')
    if 'start' in e:
        start = e['start']
        if type(start) is not int or start not in positions:
            raise ValueError('start does not select the exact quote')
    elif len(positions) == 1:
        start = positions[0]
    else:
        raise ValueError('ambiguous quote: give exact start/end')
    end = start + len(quote)
    if 'end' in e and (type(e['end']) is not int or e['end'] != end):
        raise ValueError('end must be exclusive and match the exact quote')
    for k, expected in [('source_sha256', source['sha256']), ('page', block['page'])]:
        if k in e and e[k] != expected:
            raise ValueError(k + ' mismatch')
    if e.get('role') not in ('supports', 'context', 'contradicts'):
        raise ValueError('role must be supports/context/contradicts')
    if e.get('type') not in ('direct', 'indirect'):
        raise ValueError('type must be direct/indirect')
    e.update(start=start, end=end, source_sha256=source['sha256'], page=block['page'],
             locator=block['locator'], prefix=block['text'][max(0, start-60):start],
             suffix=block['text'][end:end+60], extraction=block['extraction'])
    return e


def audit(index, claims, bind_evidence=False):
    sources, blocks = source_maps(index)
    errors, warnings = [], []
    def issue(seq, code, claim_id=None, detail=None):
        seq.append({'code': code, 'claim_id': claim_id, 'detail': detail})
    for s in sources.values():
        source_matches = False
        try:
            source_matches = digest(Path(s['path']).read_bytes()) == s['sha256']
            if not source_matches:
                issue(errors, 'source_hash_mismatch', detail=s['id'])
        except OSError as e:
            issue(errors, 'source_unavailable', detail=str(e))
        if s.get('metadata_missing'):
            issue(warnings, 'metadata_missing', detail={s['id']: s['metadata_missing']})
        # Re-extract to ensure that an edited index cannot invent original text.
        pages = None
        if source_matches:
            try:
                pages = pages_from_file(Path(s['path']))
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
                issue(errors, 'source_reextract_failed', detail=str(e))
        for b in s['blocks']:
            if b.get('derived_path'):
                try:
                    raw = Path(b['derived_path']).read_bytes()
                    if digest(raw) != b.get('derived_sha256') or raw.decode('utf-8-sig') != b['text']:
                        issue(errors, 'derived_text_changed', detail=b['id'])
                except (OSError, UnicodeError) as e:
                    issue(errors, 'derived_text_unavailable', detail=str(e))
            elif pages is not None:
                page = b.get('unit_index',b.get('page'))
                start, end = b.get('page_start'), b.get('page_end')
                if (type(page) is not int or not 1 <= page <= len(pages) or
                    type(start) is not int or type(end) is not int or start < 0 or end < start or
                    pages[page-1][0][start:end] != b['text']):
                    issue(errors, 'indexed_text_not_original', detail=b['id'])
    seen, records = {}, []
    for number, original in enumerate(claims, 1):
        if not isinstance(original, dict):
            issue(errors, 'claim_not_object', detail=number)
            continue
        c = copy.deepcopy(original)
        cid = c.get('id') or f'C{number}'
        c['id'] = cid
        for key in ('text', 'subject', 'object'):
            if not isinstance(c.get(key), str) or not c[key].strip():
                issue(errors, 'missing_' + key, cid)
        if c.get('predicate') not in RELATIONS:
            issue(errors, 'predicate_not_controlled', cid)
        if c.get('polarity') not in ('positive', 'negative'):
            issue(errors, 'invalid_polarity', cid)
        if c.get('modality') not in ('asserted', 'tentative', 'hypothetical'):
            issue(errors, 'invalid_modality', cid)
        if not isinstance(c.get('qualifiers'), dict):
            issue(errors, 'qualifiers_not_object', cid)
        if c.get('status') not in STATES:
            issue(errors, 'invalid_status', cid)
        conf = c.get('confidence', {})
        if not isinstance(conf, dict) or conf.get('level') not in ('high', 'medium', 'low', 'unresolved') or not conf.get('basis'):
            issue(errors, 'confidence_basis_missing', cid)
        evidences = c.get('evidence', [])
        if not isinstance(evidences, list):
            issue(errors, 'evidence_not_array', cid)
            evidences = []
        bound = []
        for en, e in enumerate(evidences):
            try:
                if not isinstance(e, dict):
                    raise ValueError('evidence item must be object')
                bound.append(bind(e, sources, blocks))
            except (ValueError, TypeError, KeyError) as exc:
                issue(errors, 'evidence_binding_failed', cid, {'index': en, 'reason': str(exc)})
        if bind_evidence:
            c['evidence'] = bound
        if c.get('status') in ('supported', 'inferred'):
            supporting = [e for e in bound if e['role'] == 'supports']
            if not supporting:
                issue(errors, 'no_supporting_evidence', cid)
            if c['status'] == 'supported' and not any(e['type'] == 'direct' for e in supporting):
                issue(errors, 'direct_support_missing', cid)
            if any(e['role'] == 'contradicts' for e in bound):
                issue(errors, 'unresolved_contradiction', cid)
            review = c.get('review') or {}
            if not isinstance(review, dict) or not all(review.get(k) is True for k in DIMENSIONS) or not review.get('basis'):
                issue(errors, 'semantic_review_incomplete', cid)
        if c.get('status') == 'inferred' and (not c.get('derivation') or not any(e['type'] == 'indirect' for e in bound)):
            issue(errors, 'inference_premises_missing', cid)
        if c.get('status') == 'conflicting' and not (c.get('conflicts_with') or any(e['role'] == 'contradicts' for e in bound)):
            issue(errors, 'conflict_not_documented', cid)
        if c.get('status') not in ('supported', 'inferred'):
            issue(warnings, 'unresolved_record', cid, c.get('status'))
        # Source discrepancies are reviewable findings, not semantic truth tests.
        try:
            from risks import scan, reviewed
        except ImportError:
            import importlib.util
            spec=importlib.util.spec_from_file_location('nanopub_risks',Path(__file__).with_name('risks.py'))
            module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
            scan,reviewed=module.scan,module.reviewed
        c['risk_findings']=scan(c,bound)
        for flag in c['risk_findings']:
            if reviewed(c,flag):
                issue(warnings,'reviewed_'+flag['code'],cid,flag['detail'])
            else:
                issue(errors,flag['code'],cid,flag['detail'])
        c['source_ids'] = sorted(set(c.get('source_ids', []) + [e['source_id'] for e in bound]))
        if any(sid not in sources for sid in c['source_ids']):
            issue(errors, 'unknown_source_reference', cid)
        c['nanopub_id'] = identity(c)
        if c['nanopub_id'] in seen:
            issue(warnings, 'duplicate_candidate', cid, seen[c['nanopub_id']])
        seen[c['nanopub_id']] = cid
        if any(r['id'] == cid for r in records):
            issue(errors, 'duplicate_claim_id', cid)
        records.append(c)
    # Conservative opposite-direction candidates under exactly matched scope.
    known_ids={c['id'] for c in records}
    for c in records:
        refs=c.get('conflicts_with',[])
        if not isinstance(refs,list) or any(ref not in known_ids or ref==c['id'] for ref in refs):
            issue(errors,'invalid_conflict_reference',c['id'],refs)
    for i, a in enumerate(records):
        for b in records[:i]:
            value_fields={'value','estimate','effect_size','CI','confidence_interval','reported_value'}
            aq=a.get('qualifiers',{}); bq=b.get('qualifiers',{})
            if isinstance(aq,dict) and isinstance(bq,dict):
                ascope={k:v for k,v in aq.items() if k not in value_fields}
                bscope={k:v for k,v in bq.items() if k not in value_fields}
                if (all(a.get(k)==b.get(k) for k in ('subject','predicate','object','polarity','modality'))
                    and a.get('predicate')=='has_value' and ascope==bscope and aq.get('value') is not None
                    and bq.get('value') is not None and str(aq['value'])!=str(bq['value'])):
                    issue(warnings,'numeric_conflict_candidate',a['id'],b['id'])
                    for current in (a,b):
                        if current.get('status') in ('supported','inferred'):
                            flag={'code':'numeric_conflict_candidate'}
                            if not reviewed(current,flag):
                                issue(errors,'numeric_conflict_requires_review',current['id'],{'other':b['id'] if current is a else a['id']})
            if all(a.get(k) == b.get(k) for k in ('subject', 'object', 'qualifiers', 'modality')):
                opposite = a.get('predicate') == b.get('predicate') and a.get('polarity') != b.get('polarity')
                opposite |= {a.get('predicate'), b.get('predicate')} == {'increases', 'decreases'} and a.get('polarity') == b.get('polarity')
                if opposite:
                    issue(warnings, 'conflict_candidate', a['id'], b['id'])
    return records, {'passed': not errors, 'errors': errors, 'warnings': warnings,
                     'claims_checked': len(records), 'mechanical_only': True,
                     'semantic_review': 'Agent-recorded dimensions; entailment is not proven by this validator'}


def literal(value):
    # JSON-style escapes are compatible with RDF short string escapes.
    return json.dumps(str(value), ensure_ascii=True)


def document_uri(claim,sources,creator,license_uri,created):
    smap={s['id']:s for s in sources}
    content={'record':claim,'sources':{sid:smap[sid] for sid in claim.get('source_ids',[])},
             'creator':creator,'license':license_uri,'created':created}
    return 'http://purl.org/nanopub/temp/np'+digest(canonical(content).encode('utf-8'))+'/'


def trig(records, sources, creator=None, license_uri=None, created=None):
    lines = ['@prefix np: <http://www.nanopub.org/nschema#> .',
             '@prefix prov: <http://www.w3.org/ns/prov#> .',
             '@prefix dct: <http://purl.org/dc/terms/> .',
             '@prefix ex: <https://w3id.org/evidence-nanopub/schema/> .',
             '@prefix oa: <http://www.w3.org/ns/oa#> .',
             '@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .']
    smap = {s['id']: s for s in sources}
    for c in records:
        # Evidence and assessment change the draft document ID, not proposition ID.
        doc=document_uri(c,sources,creator,license_uri,created)
        head, assertion, provenance, pubinfo = [f'<{doc}#{x}>' for x in ('head', 'assertion', 'provenance', 'pubinfo')]
        uri, claim = f'<{doc}>', f'<{doc}#claim>'
        lines += [f'{head} {{ {uri} a np:Nanopublication ; np:hasAssertion {assertion} ;',
                  f'  np:hasProvenance {provenance} ; np:hasPublicationInfo {pubinfo} . }}',
                  f'{assertion} {{ {claim} a ex:QualifiedAssertion ;',
                  f'  ex:propositionId <https://example.org/evidence-nanopub/proposition/{c["nanopub_id"].split(":")[-1]}> ;',
                  f'  ex:text {literal(c["text"])} ; ex:subjectLabel {literal(c["subject"])} ;',
                  f'  ex:relation <https://w3id.org/evidence-nanopub/relation/{c["predicate"]}> ;',
                  f'  ex:objectLabel {literal(c["object"])} ; ex:polarity {literal(c["polarity"])} ;',
                  f'  ex:modality {literal(c["modality"])} ; ex:status {literal(c["status"])} ;',
                  f'  ex:qualifiersJson {literal(canonical(c["qualifiers"]))} . }}', f'{provenance} {{']
        for j, e in enumerate(c.get('evidence', [])):
            ev = f'<{doc}#evidence-{j}>'
            sid = e['source_id']
            source_uri = '<https://example.org/evidence-nanopub/source/' + smap[sid]['sha256'] + '>'
            lines += [f'  {assertion} prov:wasDerivedFrom {ev} .',
                      f'  {ev} prov:hadPrimarySource {source_uri} ; oa:exact {literal(e["quote"])} ;',
                      f'    oa:start {e["start"]} ; oa:end {e["end"]} ;',
                      (f'    ex:page {e["page"]} ;' if e['page'] is not None else '    ex:physicalPageUnknown true ;'),
                      f'    ex:block {literal(e["block_id"])} ; ex:locator {literal(e["locator"])} ;',
                      f'    ex:evidenceRole {literal(e["role"])} ; ex:evidenceType {literal(e["type"])} .',
                      f'  {source_uri} ex:sha256 {literal(smap[sid]["sha256"])} ;',
                      f'    ex:metadataJson {literal(canonical(smap[sid]["metadata"]))} .']
        lines += ['}', f'{pubinfo} {{ {uri} dct:created {literal(created)}^^xsd:dateTime ;',
                  f'  ex:draft true ; ex:confidenceJson {literal(canonical(c["confidence"]))} ;',
                  f'  ex:reviewJson {literal(canonical(c.get("review", {})))} .']
        if creator:
            lines.append(f'  {uri} dct:creator {literal(creator)} .')
        if license_uri:
            lines.append(f'  {uri} dct:license {literal(license_uri)} .')
        if c.get('derivation'):
            lines.append(f'  {uri} ex:derivation {literal(c["derivation"])} .')
        lines.append('}')
    return '\n'.join(lines) + '\n'


def jsonld(records,sources,creator=None,license_uri=None,created=None):
    """Equivalent four-graph dataset, with an embedded offline JSON-LD context."""
    context={'np':'http://www.nanopub.org/nschema#','ex':'https://w3id.org/evidence-nanopub/schema/',
             'prov':'http://www.w3.org/ns/prov#','oa':'http://www.w3.org/ns/oa#',
             'dct':'http://purl.org/dc/terms/','xsd':'http://www.w3.org/2001/XMLSchema#'}
    graphs=[]; smap={s['id']:s for s in sources}
    iri=lambda value:{'@id':value}
    for c in records:
        doc=document_uri(c,sources,creator,license_uri,created)
        graph={key:doc+'#'+key for key in ('head','assertion','provenance','pubinfo')}
        head={'@id':doc,'@type':'np:Nanopublication','np:hasAssertion':iri(graph['assertion']),
              'np:hasProvenance':iri(graph['provenance']),'np:hasPublicationInfo':iri(graph['pubinfo'])}
        assertion={'@id':doc+'#claim','@type':'ex:QualifiedAssertion',
                   'ex:propositionId':iri('https://example.org/evidence-nanopub/proposition/'+c['nanopub_id'].split(':')[-1]),
                   'ex:text':c['text'],'ex:subjectLabel':c['subject'],'ex:relation':iri('https://w3id.org/evidence-nanopub/relation/'+c['predicate']),
                   'ex:objectLabel':c['object'],'ex:polarity':c['polarity'],'ex:modality':c['modality'],'ex:status':c['status'],
                   'ex:qualifiersJson':canonical(c['qualifiers'])}
        provenance=[]; links=[]
        for number,e in enumerate(c.get('evidence',[])):
            ev=doc+'#evidence-'+str(number); links.append(iri(ev)); source=smap[e['source_id']]
            su='https://example.org/evidence-nanopub/source/'+source['sha256']
            evidence={'@id':ev,'prov:hadPrimarySource':iri(su),'oa:exact':e['quote'],'oa:start':e['start'],'oa:end':e['end'],
                      'ex:block':e['block_id'],'ex:locator':e['locator'],'ex:evidenceRole':e['role'],'ex:evidenceType':e['type']}
            if e['page'] is None: evidence['ex:physicalPageUnknown']=True
            else: evidence['ex:page']=e['page']
            provenance.extend([evidence,{'@id':su,'ex:sha256':source['sha256'],'ex:metadataJson':canonical(source['metadata'])}])
        if links: provenance.insert(0,{'@id':graph['assertion'],'prov:wasDerivedFrom':links})
        pub={'@id':doc,'dct:created':{'@value':created,'@type':'xsd:dateTime'},'ex:draft':True,
             'ex:confidenceJson':canonical(c['confidence']),'ex:reviewJson':canonical(c.get('review',{}))}
        if creator: pub['dct:creator']=creator
        if license_uri: pub['dct:license']=license_uri
        if c.get('derivation'): pub['ex:derivation']=str(c['derivation'])
        for key,items in [('head',[head]),('assertion',[assertion]),('provenance',provenance),('pubinfo',[pub])]:
            graphs.append({'@id':graph[key],'@graph':items})
    return {'@context':context,'@graph':graphs}


def build(index, payload, out, creator=None, license_uri=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    records, validation = audit(index, payload['claims'], bind_evidence=True)
    if not payload.get('case_id'):
        validation['errors'].append({'code': 'case_id_missing'})
        validation['passed'] = False
    usable = sum(c.get('status') in ('supported', 'inferred') for c in records)
    unresolved = any(c.get('status') not in ('supported', 'inferred') for c in records)
    state = 'success' if validation['passed'] and records and not unresolved and not index.get('unavailable') else 'partial'
    if not usable:
        state = 'unable_to_determine'
    now = datetime.now(timezone.utc).isoformat()
    result = {'schema_version': VERSION, 'case_id': payload.get('case_id'), 'status': state,
              'assertions': records, 'sources': index['sources'], 'unavailable': index.get('unavailable', []),
              'uncertainties': payload.get('uncertainties', []), 'change_log': payload.get('change_log', []),
              'validation': validation, 'created_at': now, 'creator': creator,
              'publication_status': 'local_unsigned_drafts', 'source_index_sha256': digest(canonical(index).encode('utf-8'))}
    write(out/'result.json', result)
    write(out/'validation.json', validation)
    (out/'claims.jsonl').write_text(''.join(canonical(c)+'\n' for c in records), encoding='utf-8')
    with (out/'claims.csv').open('w', encoding='utf-8', newline='') as f:
        keys = ['id', 'nanopub_id', 'text', 'subject', 'predicate', 'object', 'polarity', 'modality', 'qualifiers', 'evidence', 'confidence', 'status']
        writer = csv.DictWriter(f, fieldnames=keys, extrasaction='ignore')
        writer.writeheader()
        for c in records:
            writer.writerow({k: canonical(c[k]) if isinstance(c.get(k), (dict, list)) else c.get(k) for k in keys})
    # Invalid records remain in JSON for repair; export RDF only after checks pass.
    rdf_path = out/'nanopubs.trig'
    if validation['passed']:
        rdf_path.write_text(trig(records, index['sources'], creator, license_uri, now), encoding='utf-8')
        write(out/'nanopubs.jsonld',jsonld(records,index['sources'],creator,license_uri,now))
    elif rdf_path.exists():
        rdf_path.unlink()
    if not validation['passed'] and (out/'nanopubs.jsonld').exists():
        (out/'nanopubs.jsonld').unlink()
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    ix = sub.add_parser('index')
    ix.add_argument('paths', nargs='+'); ix.add_argument('--out', required=True); ix.add_argument('--metadata')
    ad = sub.add_parser('add-block')
    for x in ('index', 'source-id', 'text', 'locator', 'method', 'review'):
        ad.add_argument('--'+x, required=True)
    ad.add_argument('--page', type=int, required=True)
    md=sub.add_parser('metadata')
    md.add_argument('--index',required=True); md.add_argument('--values',required=True)
    bu = sub.add_parser('build')
    for x in ('index', 'claims', 'out'):
        bu.add_argument('--'+x, required=True)
    bu.add_argument('--creator'); bu.add_argument('--license')
    ve = sub.add_parser('verify')
    ve.add_argument('--index', required=True); ve.add_argument('--result', required=True); ve.add_argument('--out')
    args = p.parse_args()
    if args.command=='metadata':
        idx,values=read(args.index),read(args.values)
        for source in idx['sources']:
            update=values.get(source['id'],values.get(source['path'],values.get(Path(source['path']).name,{})))
            source['metadata'].update(update)
            source['metadata_missing']={k:'not reported or not verified from source' for k,v in source['metadata'].items() if v is None or v==[] or v==''}
        write(args.index,idx)
        print(canonical({'status':'metadata_updated','note':'Agent-supplied metadata; source bytes unchanged; rebuild claims before finalizing'}));return 0
    if args.command == 'index':
        result = index_sources(args.paths, read(args.metadata) if args.metadata else None)
        write(args.out, result)
        print(canonical({'sources': len(result['sources']), 'blocks': sum(len(s['blocks']) for s in result['sources']), 'unavailable': result['unavailable']}))
        return 0 if result['sources'] and not result['unavailable'] else 2
    if args.command == 'add-block':
        idx = read(args.index)
        source = next(s for s in idx['sources'] if s['id'] == args.source_id)
        if args.page < 1:
            raise ValueError('physical page must be positive')
        transcript = Path(args.text).resolve()
        raw = transcript.read_bytes()
        text = raw.decode('utf-8-sig')
        if not text.strip() or not args.review.strip():
            raise ValueError('empty transcript/review')
        bid = 'derived-' + digest((args.locator + canonical(args.page) + text).encode('utf-8'))[:20]
        if any(b['id'] == bid for b in source['blocks']):
            raise ValueError('derived block already exists')
        source['blocks'].append({'id': bid, 'page': args.page, 'kind': 'derived_transcript', 'text': text,
                                 'locator': args.locator, 'extraction': args.method, 'review': args.review,
                                 'derived_path': str(transcript), 'derived_sha256': digest(raw)})
        write(args.index, idx)
        print(bid)
        return 0
    index = read(args.index)
    if args.command == 'build':
        result = build(index, read(args.claims), args.out, args.creator, args.license)
        print(canonical({'status': result['status'], **result['validation']}))
        return 0 if result['validation']['passed'] else 2
    result = read(args.result)
    _, report = audit(index, result['assertions'])
    expected = digest(canonical(index).encode('utf-8'))
    if result.get('source_index_sha256') != expected:
        report['errors'].append({'code': 'source_index_changed'})
    if not result.get('case_id'):
        report['errors'].append({'code': 'case_id_missing'})
    if result.get('sources') != index['sources']:
        report['errors'].append({'code': 'exported_source_inventory_changed'})
    for c in result['assertions']:
        if c.get('nanopub_id') != identity(c):
            report['errors'].append({'code': 'proposition_id_mismatch', 'claim_id': c.get('id')})
    report['passed'] = not report['errors']
    if args.out:
        write(args.out, report)
    print(canonical(report))
    return 0 if report['passed'] else 2


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, TypeError, StopIteration) as error:
        print(canonical({'status': 'partial', 'error': str(error), 'action': 'correct input or retain unresolved item'}), file=sys.stderr)
        sys.exit(2)

#!/usr/bin/env python3
"""Generated development controls, not official cases or a base/Skill comparison."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import random
import sys
import time
import zipfile
from xml.etree import ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import library
import sync
import docx_adapter
import materials
import support


def run(out):
    out = Path(out)
    out.mkdir(parents=True,exist_ok=True)
    checks = []

    def test(name,condition,detail=None):
        checks.append({'name':name,'passed':bool(condition),'detail':detail})
        print(('PASS ' if condition else 'FAIL ')+name,flush=True)

    def rejects(name,callback):
        try:
            callback()
        except (ValueError,KeyError) as exc:
            test(name,True,str(exc))
        else:
            test(name,False,'Did not reject')

    bib = '''@string{venue = "Test " # "Journal"}
@article{alpha, title={Protected {DNA} study}, author={Smith, Ada and {Clinical Research and Methods Group}}, year={2021}, journal=venue, volume={4}, number={2}, pages={10--19}, doi={https://doi.org/10.1234/EXAMPLE.A}, note={Comma, and {nested {text}}}}
@article{alpha-copy, title={Protected DNA study}, author={Smith, Ada and {Clinical Research and Methods Group}}, year=2021, journal={Test Journal}, doi={DOI: 10.1234/example.a}, url={https://example.invalid/a}}
@article{beta, title={Different population}, author={Zhang, Wei}, year={2022}, journal={Other Journal}, doi={10.1234/example.b}, eid={e314}}
@article{conflict, title={Unrelated title}, author={Brown, Bea}, year=2023, journal={Other Journal}, doi={10.1234/example.b}}
@book{uncited, title={Uncited source}, author={王明}, year=2020, publisher={Example Publisher}}
'''
    (out/'library.bib').write_text(bib,encoding='utf-8')
    records,warnings = library.load_file(out/'library.bib')
    test('BibTeX nested fields and strings',len(records)==5 and records[0]['container-title']=='Test Journal' and 'nested {text}' in records[0]['raw_fields']['note'])
    test('Corporate author with and remains one author',records[0]['author'][1]=={'literal':'Clinical Research and Methods Group'})
    test('Chinese author preserved without guessed splitting',records[-1]['author']==[{'literal':'王明'}])
    test('Page range and article number remain distinct',records[0]['page']=='10--19' and records[2]['article-number']=='e314')
    graph = library.deduplicate(copy.deepcopy(records))
    test('Equal DOI merges with provenance',len(graph['records'])==4 and graph['aliases']['alpha-copy']=='alpha' and len(graph['merge_decisions'])==1)
    test('Conflicting equal DOI kept separate',graph['aliases']['beta']=='beta' and graph['aliases']['conflict']=='conflict' and any(x['reason']=='same_doi_with_conflict' for x in graph['merge_candidates']))
    test('Original raw records retained',len(graph['original_records'])==5 and graph['original_records'][0]['source']['sha256']==hashlib.sha256((out/'library.bib').read_bytes()).hexdigest())
    duplicate_ids = copy.deepcopy(records)
    duplicate_ids[-1]['id']='alpha'
    rejects('Duplicate IDs rejected',lambda:library.deduplicate(duplicate_ids))
    for seed in range(5):
        shuffled = copy.deepcopy(records)
        random.Random(seed).shuffle(shuffled)
        other = library.deduplicate(shuffled)
        test('Representative independent of order '+str(seed),other['aliases']==graph['aliases'])
    no_doi = copy.deepcopy(records[:2])
    no_doi[0]['DOI']=no_doi[1]['DOI']=''
    no_doi_graph=library.deduplicate(no_doi)
    test('Same title without DOI is review only',len(no_doi_graph['records'])==2 and len(no_doi_graph['merge_candidates'])==1)

    keyed = '# Draft\n\nFirst source [@beta]. Reused and duplicate [@alpha-copy; @beta].\n\n'
    keyed += '| Table | Evidence |\n|---|---|\n| value | [@alpha] |\n\n'
    keyed += 'Figure caption [@alpha].\n\n## Appendix\n\nLater [@beta].\n\n'
    keyed += 'Code `[@not-a-citation]`, link [2](https://example.invalid), math $x=[99]$.\n'
    text,mapping,format_warnings=sync.compile_manuscript(keyed,graph)
    test('Numbering derives from final first occurrence',mapping['number_by_key']=={'beta':1,'alpha':2} and 'First source [1]' in text)
    test('Duplicate aliases and repeated citation converge','duplicate [1, 2]' in text and mapping['occurrences'][1]['canonical_keys']==['alpha','beta'])
    test('Captions tables appendices included',len(mapping['occurrences'])==5)
    test('Code math and links preserved','`[@not-a-citation]`' in text and '$x=[99]$' in text and '[2](https://example.invalid)' in text)
    test('Uncited retained in library but not cited list',set(mapping['uncited_keys'])=={'uncited','conflict'} and len(mapping['references'])==2)
    check=sync.check(text,mapping,graph)
    test('Independent mechanical audit passes',check['status']=='passed',check)
    test('Audit never claims source entailment',check['claim_support_checked'] is False and check['style_conformance_certified'] is False)
    tampered=text.replace('First source [1]','First source [2]')
    test('Tampered manuscript detected',sync.check(tampered,mapping,graph)['status']=='failed')
    altered=text.replace('[1] Zhang','[8] Zhang')
    test('Tampered bibliography label detected',sync.check(altered,mapping,graph)['status']=='failed')
    test('Same keyed source compiles deterministically',sync.compile_manuscript(keyed,graph)[0]==text)
    # Feed the keyed source plus its previous managed list; list is replaced once.
    previous=keyed+'\n\n'+sync.START+text.split(sync.START,1)[1]
    repeated=sync.compile_manuscript(previous,graph)[0]
    test('Rerun replaces rather than duplicates managed list',repeated==text and repeated.count(sync.START)==1)
    reordered='Moved [@alpha].\n'+keyed
    moved,mm,_=sync.compile_manuscript(reordered,graph)
    test('Moving paragraphs updates every citation',mm['number_by_key']=={'alpha':1,'beta':2} and 'First source [2]' in moved)
    rejects('Unresolved key rejected',lambda:sync.compile_manuscript('Unknown [@absent]',graph))
    cyclic=copy.deepcopy(graph)
    cyclic['aliases'].update({'one':'two','two':'one'})
    rejects('Alias cycle rejected',lambda:sync.compile_manuscript('Bad [@one]',cyclic))
    staged,edits=sync.stage('Text [1–2, 4]. Code `[1]`. $x=[1]$. [1](url)',{'1':'alpha','2':'beta','4':'alpha-copy'})
    test('Legacy ranges staged atomically','[@alpha; @beta; @alpha-copy]' in staged and len(edits)==1)
    rejects('Missing legacy map rejected',lambda:sync.stage('Citation [5]',{'1':'alpha'}))
    rejects('Reversed numeric range rejected',lambda:sync.numbers('3-1'))
    rejects('Oversized range rejected',lambda:sync.numbers('1-10000'))

    twins=[{'id':'x','title':'Zeta finding','author':[{'family':'Jones','given':'Amy'}],'year':'2020','type':'article','container-title':'J'},
           {'id':'y','title':'Alpha finding','author':[{'family':'Jones','given':'Amy'}],'year':'2020','type':'article','container-title':'J'}]
    twin_graph=library.deduplicate(copy.deepcopy(twins))
    apa,am,_=sync.compile_manuscript('Findings [@x; @y].',twin_graph,'apa7')
    test('APA same-author-year suffixes follow title order','(Jones, 2020b; Jones, 2020a)' in apa and am['suffix_by_key']=={'x':'b','y':'a'})
    test('APA independent audit',sync.check(apa,am,twin_graph)['status']=='passed')
    gb,gm,gw=sync.compile_manuscript('Study [@alpha].',graph,'gb7714')
    test('GB journal marker and DOI retained','[J]' in gb and 'https://doi.org/10.1234/example.a' in gb)
    test('Style limitations explicit',any(w.get('scope')=='limited_formatter' for w in gw))
    (out/'roundtrip.bib').write_text(sync.export_bib(graph['records']),encoding='utf-8')
    again,_=library.load_file(out/'roundtrip.bib')
    test('BibTeX canonical roundtrip',[(r['id'],r['DOI'],r.get('page',''),r.get('article-number','')) for r in again]==[(r['id'],r['DOI'],r.get('page',''),r.get('article-number','')) for r in graph['records']])
    test('BibTeX unknown fields preserved',again[0]['raw_fields']['note']==records[0]['raw_fields']['note'])
    (out/'roundtrip.ris').write_text(sync.export_ris(graph['records']),encoding='utf-8')
    ris,_=library.load_file(out/'roundtrip.ris')
    test('RIS canonical metadata roundtrip',[(r['id'],r['DOI'],r['title']) for r in ris]==[(r['id'],r['DOI'],r['title']) for r in graph['records']])
    (out/'endnote.enw').write_text('%0 Journal Article\n%A Smith, Ada\n%A 王明\n%T Tagged title\n%D 2024\n%J Journal\n%R 10.1234/test\n\n',encoding='utf-8')
    endnote,_=library.load_file(out/'endnote.enw')
    test('EndNote repeated authors and DOI',len(endnote[0]['author'])==2 and endnote[0]['DOI']=='10.1234/test')
    (out/'cnki.txt').write_text('Reference Type: Journal Article\nAuthor: 王明; 李青\nTitle: 中文测试\nYear: 2023\nJournal: 示例期刊\nPages: 11-20\n',encoding='utf-8')
    cnki,_=library.load_file(out/'cnki.txt')
    test('CNKI tagged Chinese records',cnki[0]['title']=='中文测试' and len(cnki[0]['author'])==2)
    (out/'cnki-refworks.txt').write_text('RT Journal Article\nA1 王明;李青\nT1 中文测试\nJF 示例期刊\nYR 2023\nDO 10.1234/refworks\n',encoding='utf-8')
    refworks,_=library.load_file(out/'cnki-refworks.txt')
    test('CNKI Refworks grammar preserved',refworks[0]['title']=='中文测试' and refworks[0]['year']=='2023' and len(refworks[0]['author'])==2)

    # Minimal editable Office fixture: real OOXML package, distinct run styles and a table.
    xml='''<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" mc:Ignorable="w14"><w:body><w:p><w:r><w:rPr><w:b/></w:rPr><w:t>Text [</w:t></w:r><w:r><w:t>12</w:t></w:r><w:r><w:t>] remains 42.</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Caption [12]</w:t></w:r></w:p></w:tc></w:tr></w:tbl><w:sectPr/></w:body></w:document>'''
    foot='''<w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:footnote w:id="1"><w:p><w:r><w:t>Note [12]</w:t></w:r></w:p></w:footnote></w:footnotes>'''
    source=out/'original.docx'
    with zipfile.ZipFile(source,'w') as z:
        z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/document.xml',xml)
        z.writestr('word/footnotes.xml',foot)
        z.writestr('word/media/retained.bin',b'opaque-image-bytes')
    original_hash=hashlib.sha256(source.read_bytes()).hexdigest()
    dump=docx_adapter.inspect(source)
    test('DOCX extraction includes tables and footnotes',len(dump['parts']['word/document.xml'])==2 and dump['parts']['word/footnotes.xml'][0]['text']=='Note [12]')
    edits=[{'paragraph':0,'before':'[12]','after':'[1]'}, {'paragraph':1,'before':'[12]','after':'[1]'},
           {'part':'word/footnotes.xml','paragraph':0,'before':'[12]','after':'[1]'}]
    doc_report=docx_adapter.patch(source,edits,out/'revised.docx')
    new_dump=docx_adapter.inspect(out/'revised.docx')
    test('Citation across runs patched without prose loss',new_dump['parts']['word/document.xml'][0]['text']=='Text [1] remains 42.')
    test('Table and footnote citations patched',new_dump['parts']['word/document.xml'][1]['text']=='Caption [1]' and new_dump['parts']['word/footnotes.xml'][0]['text']=='Note [1]')
    test('DOCX original bytes unchanged',hashlib.sha256(source.read_bytes()).hexdigest()==original_hash)
    with zipfile.ZipFile(out/'revised.docx') as z:
        newxml=z.read('word/document.xml')
        test('Drawings and other package members retained',z.read('word/media/retained.bin')==b'opaque-image-bytes')
        test('Bold formatting retained',ET.fromstring(newxml).find('.//w:b',docx_adapter.NS) is not None)
        test('Ignorable namespace binding retained',b'xmlns:w14=' in newxml and b'Ignorable="w14"' in newxml)
    rejects('DOCX source overwrite rejected',lambda:docx_adapter.patch(source,edits,source))
    rejects('DOCX mismatched edit rejected',lambda:docx_adapter.patch(source,[{'paragraph':0,'before':'absent','after':'x'}],out/'invalid.docx'))
    p=ET.fromstring('<w:p xmlns:w="'+docx_adapter.W+'"><w:r><w:instrText> ADDIN ZOTERO_ITEM </w:instrText><w:t>[1]</w:t></w:r></w:p>')
    rejects('DOCX manager fields rejected for dedicated handling',lambda:docx_adapter.replace_runs(p,'[1]','[2]'))
    p=ET.fromstring('<w:p xmlns:w="'+docx_adapter.W+'"><w:r><w:t>[1] [1]</w:t></w:r></w:p>')
    rejects('Ambiguous repeated Word match rejected',lambda:docx_adapter.replace_runs(p,'[1]','[2]'))
    docx_adapter.replace_runs(p,'[1]','[2]',1)
    test('Explicit repeated Word occurrence supported',docx_adapter.paragraph_text(p)=='[1] [2]')
    with zipfile.ZipFile(out/'unsafe.zip','w') as z:
        z.writestr('../escape.txt','never extract')
    rejects('ZIP traversal rejected',lambda:materials.extract_zip(out/'unsafe.zip',out/'staged'))
    test('ZIP traversal writes nothing outside staging',not (out/'escape.txt').exists())
    rejects('Malformed bibliography rejected',lambda:library.parse_bib('@article{x,title={oops}'))

    (out/'source.txt').write_text('The measured value was 42 under condition A. Causality was not established.',encoding='utf-8')
    claims=[{'claim_id':'claim-1','revised_text':'The measured value was 42 under condition A.',
             'cited_keys':['alpha'],'judgment':'supports','reasoning':'Matches the source sentence under the same condition.',
             'evidence':[{'key':'alpha','path':str((out/'source.txt').resolve()),'quote':'The measured value was 42 under condition A.'}]}]
    support_result=support.audit(claims,claims[0]['revised_text'],{'order':['alpha']})
    test('Real observed excerpt and revised claim verified',support_result['status']=='passed' and support_result['source_observations'][0]['status']=='excerpt_observed')
    test('Excerpt match does not claim semantic certification',support_result['semantic_entailment_certified'] is False)
    fabricated=copy.deepcopy(claims)
    fabricated[0]['evidence'][0]['quote']='The measured value was 1000.'
    test('Fabricated excerpt rejected',support.audit(fabricated,claims[0]['revised_text'])['status']=='failed')
    wrong_hash=copy.deepcopy(claims)
    wrong_hash[0]['evidence'][0]['sha256']='0'*64
    test('Changed source snapshot rejected',support.audit(wrong_hash,claims[0]['revised_text'])['status']=='failed')
    test('Missing actual manuscript claim rejected',support.audit(claims,'Unrelated text')['status']=='failed')
    test('Nonexistent citation support key rejected',support.audit(claims,claims[0]['revised_text'],{'order':['other']})['status']=='failed')
    no_source=copy.deepcopy(claims)
    no_source[0]['evidence']=[]
    test('Unsupported success rejected',support.audit(no_source,claims[0]['revised_text'])['status']=='failed')
    unresolved=copy.deepcopy(no_source)
    unresolved[0]['judgment']='unresolved'
    test('Honest unresolved claim retained',support.audit(unresolved,claims[0]['revised_text'])['status']=='passed' and support.audit(unresolved,claims[0]['revised_text'])['warnings'])
    try:
        import fitz
        doc=fitz.open()
        page=doc.new_page()
        page.insert_text((50,60),'Measured value 42; condition A.')
        doc.save(out/'source.pdf')
        doc.close()
        pdf_claims=copy.deepcopy(claims)
        pdf_claims[0]['evidence']=[{'key':'alpha','path':str((out/'source.pdf').resolve()),'page':1,'quote':'Measured value 42; condition A.'}]
        test('Actual PDF page excerpt checked',support.audit(pdf_claims,claims[0]['revised_text'])['status']=='passed')
        pdf_claims[0]['evidence'][0]['page']=2
        test('Out-of-range PDF page rejected',support.audit(pdf_claims,claims[0]['revised_text'])['status']=='failed')
    except ImportError:
        checks.append({'name':'PDF excerpt tests','passed':False,'detail':'PyMuPDF absent on development host'})

    library.save(out/'library.json',graph)
    (out/'manuscript-keyed.md').write_text(keyed,encoding='utf-8')
    (out/'manuscript.md').write_text(text,encoding='utf-8')
    library.save(out/'citation-map.json',mapping)
    library.save(out/'docx-changes.json',doc_report)
    result={'passed':sum(c['passed'] for c in checks),'total':len(checks),'checks':checks,
            'scope':'Generated development fixtures only; no official cases, benchmark scores, semantic entailment or base/Skill Agent gain claimed.',
            'docx_preview_status':'Not rendered by this test; separate actual renderer inspection required.'}
    library.save(out/'verification.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='checks'}),flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True)
    a=p.parse_args()
    result=run(a.out)
    raise SystemExit(0 if result['passed']==result['total'] else 1)

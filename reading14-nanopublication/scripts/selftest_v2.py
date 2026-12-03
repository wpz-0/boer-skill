#!/usr/bin/env python3
"""V2 regression controls, including real case-contract variations and mutations."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

def module(name,filename):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(filename))
    value=importlib.util.module_from_spec(spec); spec.loader.exec_module(value); return value
st=module('legacy_tests','selftest.py'); flow=module('np_workflow','workflow.py'); risks=module('np_risks','risks.py')
np=st.np


class WorkflowChecks(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name)
        self.index,self.payload=st.make_fixture(self.root)
        self.case={'case_id':self.payload['case_id'],'materials':['toy-source.txt'],'output_contract':{
            'type':'object','required':['case_id','status','claims','audit_note'],
            'properties':{'case_id':{'type':'string'},'status':{'enum':['success','partial']},
                          'claims':{'type':'array','minItems':20},'audit_note':{'type':'string','minLength':5}},'additionalProperties':False}}
        np.write(self.root/'case.json',self.case); np.write(self.root/'index.json',self.index)

    def tearDown(self): self.temp.cleanup()
    def codes(self):
        _,r=np.audit(self.index,self.payload['claims'],True)
        return {x['code'] for x in r['errors']}
    def finalize(self,values=None):
        np.build(self.index,self.payload,self.root/'canonical')
        return flow.finalize(self.root/'case.json',self.root/'index.json',self.root/'canonical/result.json',self.root/'output',values)

    def test_prepare_writes_partial(self):
        r=flow.prepare(self.root/'case.json',self.root/'work',self.root/'output')
        self.assertEqual(r['sources'],1)
        self.assertEqual(np.read(self.root/'output/result.json')['status'],'partial')
        self.assertTrue((self.root/'work/candidates.md').exists())

    def test_prepare_missing_source_preserved(self):
        self.case['materials']=['missing.pdf']; np.write(self.root/'case.json',self.case)
        r=flow.prepare(self.root/'case.json',self.root/'work',self.root/'output')
        self.assertEqual(r['sources'],0); self.assertTrue(r['unavailable'])
        self.assertTrue((self.root/'output/result.json').exists())

    def test_candidates_are_exact_spans(self):
        cand=flow.candidates(self.index,100)
        self.assertGreaterEqual(len(cand),18)
        _,blocks=np.source_maps(self.index)
        for c in cand: self.assertEqual(blocks[(c['source_id'],c['block_id'])]['text'][c['start']:c['end']],c['quote'])

    def test_contract_missing_field_is_visible(self):
        report=self.finalize()
        self.assertFalse(report['passed'])
        self.assertTrue(any('audit_note' in e['message'] for e in report['contract_errors']))
        self.assertEqual(np.read(self.root/'output/result.json')['status'],'partial')

    def test_strict_contract_exact_keys(self):
        report=self.finalize({'audit_note':'Reviewed all authored toy controls; no official case used.'})
        self.assertTrue(report['passed'],report)
        r=np.read(self.root/'output/result.json')
        self.assertEqual(set(r),{'case_id','status','claims','audit_note'})
        self.assertEqual(len(r['claims']),20)

    def test_contract_wrong_nested_type(self):
        self.assertTrue(flow.validate_schema({'x':[1,'bad']},{'type':'object','properties':{'x':{'type':'array','items':{'type':'integer'}}}}))

    def test_schema_boolean_is_not_integer(self):
        self.assertTrue(flow.validate_schema(True,{'type':'integer'}))

    def test_contract_local_reference(self):
        schema={'$defs':{'item':{'type':'string'}},'type':'array','items':{'$ref':'#/$defs/item'}}
        self.assertEqual(flow.validate_schema(['a'],schema),[])
        self.assertTrue(flow.validate_schema([2],schema))

    def test_case_id_cannot_be_overwritten(self):
        r=self.finalize({'audit_note':'Reviewed toy controls.','case_id':'wrong'})
        self.assertFalse(r['passed'])
        self.assertIn('contract_case_id_mismatch',{e['code'] for e in r['canonical_validation']['errors']})

    def test_partial_cannot_be_promoted(self):
        self.payload['claims'][0]['status']='unresolved'; self.payload['claims'][0]['evidence']=[]
        self.finalize({'audit_note':'Unresolved item retained.','status':'success'})
        self.assertEqual(np.read(self.root/'output/result.json')['status'],'partial')

    def test_number_mutation_detected(self):
        self.payload['claims'][0]['text']=self.payload['claims'][0]['text'].replace('300 K','301 K')
        self.assertIn('number_not_supported',self.codes())

    def test_negative_sign_mutation_detected(self):
        self.payload['claims'][13]['text']=self.payload['claims'][13]['text'].replace('-0.5','0.5')
        self.assertIn('number_not_supported',self.codes())

    def test_scientific_equivalent_values(self):
        self.assertEqual(risks.numbers('3e-5'),risks.numbers('0.00003'))
        self.assertEqual(risks.numbers('3 × 10^-5'),risks.numbers('0.00003'))
        self.assertNotEqual(risks.numbers('3e-5'),risks.numbers('3e5'))

    def test_percent_not_bare_number(self):
        self.assertNotEqual(risks.numbers('52%'),risks.numbers('52'))

    def test_tentative_upgrade_detected(self):
        self.payload['claims'][11]['modality']='asserted'
        self.assertIn('hedging_may_be_lost',self.codes())

    def test_negation_loss_detected(self):
        self.payload['claims'][10]['polarity']='positive'
        self.assertIn('negation_scope_review',self.codes())

    def test_association_causal_upgrade_detected(self):
        self.payload['claims'][4]['predicate']='causes'
        self.assertIn('association_to_causation',self.codes())

    def test_population_scope_loss_detected(self):
        self.payload['claims'][2]['qualifiers']['population']='mice'
        self.assertIn('qualifier_alignment_review',self.codes())

    def test_wrong_entity_detected(self):
        self.payload['claims'][2]['subject']='treatment WRONG'
        self.assertIn('entity_alignment_review',self.codes())

    def test_specific_risk_review_recorded(self):
        c=self.payload['claims'][11]; c['modality']='asserted'
        c['risk_reviews']={'hedging_may_be_lost':{'decision':'accepted_with_reason','basis':'Toy-only waiver test. This is not a valid scientific repair and is retained as a warning.'}}
        _,report=np.audit(self.index,self.payload['claims'],True)
        self.assertIn('reviewed_hedging_may_be_lost',{e['code'] for e in report['warnings']})

    def test_docx_has_no_fabricated_physical_page(self):
        path=self.root/'test.docx'
        xml='<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>A reduced X by 5%.</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Value</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>3 mV</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>'
        with zipfile.ZipFile(path,'w') as z: z.writestr('word/document.xml',xml)
        idx=np.index_sources([path]); self.assertEqual(idx['sources'][0]['blocks'][0]['page'],None)
        self.assertIn('Value\t3 mV','\n'.join(b['text'] for b in idx['sources'][0]['blocks']))

    def test_html_script_text_excluded(self):
        path=self.root/'test.html'; path.write_text('<p>A decreased X by 5%.</p><script>fabricated finding</script>',encoding='utf-8')
        idx=np.index_sources([path]); text=' '.join(b['text'] for b in idx['sources'][0]['blocks'])
        self.assertIn('5%',text); self.assertNotIn('fabricated',text)

    def test_rdf_identifiers_are_http_drafts(self):
        np.build(self.index,self.payload,self.root/'out')
        t=(self.root/'out/nanopubs.trig').read_text(encoding='utf-8')
        self.assertIn('<http://purl.org/nanopub/temp/np',t)
        self.assertNotIn('<urn:',t)

    def test_jsonld_four_graphs(self):
        np.build(self.index,self.payload,self.root/'out')
        dataset=np.read(self.root/'out/nanopubs.jsonld')
        self.assertEqual(len(dataset['@graph']),80)
        self.assertTrue(all(g['@id'].startswith('http://') for g in dataset['@graph']))

    def test_source_tamper_before_finalize(self):
        np.build(self.index,self.payload,self.root/'canonical')
        (self.root/'toy-source.txt').write_text('changed',encoding='utf-8')
        report=flow.finalize(self.root/'case.json',self.root/'index.json',self.root/'canonical/result.json',self.root/'output',{'audit_note':'Retain source change failure.'})
        self.assertFalse(report['passed'])
        self.assertEqual(np.read(self.root/'output/result.json')['status'],'partial')

    def test_descriptive_contract_fields(self):
        schema=flow.schema_for({'output_contract':{'fields':['case_id','claims']}})
        self.assertEqual(set(schema['required']),{'case_id','claims'})

    def test_candidate_reference_build(self):
        flow.prepare(self.root/'case.json',self.root/'work',self.root/'output')
        candidate=next(x for x in np.read(self.root/'work/candidates.json') if x['quote']==self.payload['claims'][0]['text'])
        payload=copy.deepcopy(self.payload); payload['claims']=payload['claims'][:1]
        payload['claims'][0]['evidence']=[{'candidate_id':candidate['candidate_id'],'role':'supports','type':'direct'}]
        np.write(self.root/'work/claims.json',payload)
        r=flow.build_work(self.root/'work',self.root/'output/np')
        self.assertTrue(r['validation']['passed'],r['validation'])
        self.assertEqual(r['assertions'][0]['evidence'][0]['quote'],candidate['quote'])

    def test_candidate_location_cannot_be_forged(self):
        flow.prepare(self.root/'case.json',self.root/'work',self.root/'output')
        self.payload['claims'][0]['evidence']=[{'candidate_id':'CAND0001','source_id':'invented','role':'supports','type':'direct'}]
        np.write(self.root/'work/claims.json',self.payload)
        with self.assertRaisesRegex(ValueError,'location mismatch'):
            flow.build_work(self.root/'work',self.root/'output/np')

    def test_numeric_conflict_must_be_reviewed(self):
        original=self.payload['claims'][0]
        rival=copy.deepcopy(original); rival['id']='C21'; rival['qualifiers']['value']='2.1 g/cm3'
        self.payload['claims'].append(rival)
        self.assertIn('numeric_conflict_requires_review',self.codes())

    def test_conflict_reference_must_resolve(self):
        self.payload['claims'][0]['conflicts_with']=['C999']
        self.assertIn('invalid_conflict_reference',self.codes())

    def test_fallback_schema_checks_nested_and_extra(self):
        original=__import__
        def blocked(name,*args,**kwargs):
            if name=='jsonschema': raise ImportError('deliberately absent')
            return original(name,*args,**kwargs)
        schema={'type':'object','required':['x'],'properties':{'x':{'type':'array','items':{'type':'integer'},'minItems':1}},'additionalProperties':False}
        with mock.patch('builtins.__import__',side_effect=blocked):
            self.assertEqual(flow.validate_schema({'x':[1]},schema),[])
            self.assertTrue(flow.validate_schema({'x':[True],'extra':2},schema))

    def test_fallback_schema_does_not_silently_skip(self):
        original=__import__
        def blocked(name,*args,**kwargs):
            if name=='jsonschema': raise ImportError('deliberately absent')
            return original(name,*args,**kwargs)
        with mock.patch('builtins.__import__',side_effect=blocked):
            self.assertTrue(flow.validate_schema('a',{'type':'string','format':'email'}))


if __name__=='__main__':
    suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(st.EvidenceChecks),unittest.defaultTestLoader.loadTestsFromTestCase(WorkflowChecks)])
    outcome=unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if outcome.wasSuccessful() else 1)

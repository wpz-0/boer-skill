#!/usr/bin/env python3
"""Adversarial software controls using authored toy text; no official scores."""
import copy
import csv
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('evidence_np', Path(__file__).with_name('np.py'))
np = importlib.util.module_from_spec(spec)
spec.loader.exec_module(np)

EXAMPLES = [
    ('At 300 K, sample A had a density of 2 g/cm3.', 'sample A', 'has_value', 'density', {'temperature':'300 K','value':'2 g/cm3'}),
    ('At 350 K, sample A had a density of 1.9 g/cm3.', 'sample A', 'has_value', 'density', {'temperature':'350 K','value':'1.9 g/cm3'}),
    ('In cells C, treatment T decreased marker M relative to vehicle at 24 h.', 'treatment T', 'decreases', 'marker M', {'population':'cells C','comparator':'vehicle','time':'24 h'}),
    ('In cells C, treatment T increased viability relative to vehicle at 24 h.', 'treatment T', 'increases', 'viability', {'population':'cells C','comparator':'vehicle','time':'24 h'}),
    ('In cohort Q, exposure E was associated with outcome O after adjustment for age.', 'exposure E', 'associated_with', 'outcome O', {'population':'cohort Q','adjustment':'age'}),
    ('In randomized toy trial R, intervention I caused a reduction in response Y relative to control.', 'intervention I','causes','reduction in response Y',{'design':'randomized toy trial R','comparator':'control'}),
    ('Under assay B, compound D inhibited enzyme Z.', 'compound D','inhibits','enzyme Z',{'assay':'B'}),
    ('Under assay B, compound F activated receptor Z.', 'compound F','activates','receptor Z',{'assay':'B'}),
    ('On dataset J, model H outperformed model G on accuracy by 2 percentage points.', 'model H','outperforms','model G',{'dataset':'J','metric':'accuracy','difference':'2 percentage points'}),
    ('Under setting K, groups A and B showed no significant difference in survival.', 'groups A and B','no_significant_difference','survival',{'setting':'K'}),
    ('In culture N, compound V did not increase signal S.', 'compound V','increases','signal S',{'culture':'N'}),
    ('Under condition L, method P may increase sensitivity.', 'method P','increases','sensitivity',{'condition':'L'}),
    ('If assumption A holds, the model predicts that B could decrease C.', 'B','decreases','C',{'assumption':'A holds','method':'model prediction'}),
    ('At 10 min, group U had a mean response of -0.5 mV (95% CI -0.8 to -0.2).', 'group U','has_value','mean response',{'time':'10 min','value':'-0.5 mV','CI':'95% CI -0.8 to -0.2 mV'}),
    ('At pH 7, catalyst W had a rate of 3e-5 mol/s.', 'catalyst W','has_value','rate',{'pH':'7','value':'3e-5 mol/s'}),
    ('In the toy experiment, protein P increased transcript X.', 'protein P','increases','transcript X',{'setting':'toy experiment'}),
    ('In the toy experiment, protein P decreased transcript Y.', 'protein P','decreases','transcript Y',{'setting':'toy experiment'}),
    ('The toy authors report an association between X and Y in subgroup Z only.', 'X','associated_with','Y',{'population':'subgroup Z only','attribution':'toy authors'}),
    ('The toy model supports hypothesis H under boundary condition B.', 'toy model','supports','hypothesis H',{'boundary_condition':'B'}),
    ('In sample R, treatment N decreased signal S compared with untreated R.', 'treatment N','decreases','signal S',{'population':'sample R','comparator':'untreated R'}),
]


def make_fixture(root):
    root = Path(root)
    source = root/'toy-source.txt'
    source.write_text('\n\n'.join(e[0] for e in EXAMPLES), encoding='utf-8')
    index = np.index_sources([source], {source.name:{'title':'Authored synthetic software fixture', 'authors':['wpz-0'], 'year':2026, 'version':'toy-v1'}})
    sid = index['sources'][0]['id']
    claims = []
    for j, (text, subject, predicate, obj, qualifiers) in enumerate(EXAMPLES, 1):
        claims.append({'id':f'C{j}', 'text':text, 'subject':subject, 'predicate':predicate, 'object':obj,
            'polarity':'negative' if j == 11 else 'positive',
            'modality':{12:'tentative',13:'hypothetical'}.get(j,'asserted'), 'qualifiers':copy.deepcopy(qualifiers),
            'status':'supported', 'evidence':[{'source_id':sid,'block_id':f'p1-b{j}','quote':text,'role':'supports','type':'direct'}],
            'confidence':{'level':'high','basis':f'Synthetic authored sentence {j}; exact scope is explicit.'},
            'review':{**{k:True for k in np.DIMENSIONS},'basis':f'Toy sentence {j} explicitly names {subject}, relation {predicate}, outcome {obj} and the listed scope.'}})
    return index, {'case_id':'synthetic-development-only','claims':claims}


class EvidenceChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.index, self.payload = make_fixture(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def errors(self, payload=None, index=None):
        _, report = np.audit(index or self.index, (payload or self.payload)['claims'], True)
        return {e['code'] for e in report['errors']}

    def test_twenty_round_trip(self):
        result = np.build(self.index, self.payload, self.root/'out')
        self.assertEqual(result['status'], 'success')
        self.assertEqual(len(result['assertions']),20)
        self.assertEqual(len({c['nanopub_id'] for c in result['assertions']}),20)
        self.assertEqual(len([json.loads(x) for x in (self.root/'out/claims.jsonl').read_text(encoding='utf-8').splitlines()]),20)
        rows = list(csv.DictReader(io.StringIO((self.root/'out/claims.csv').read_text(encoding='utf-8'))))
        self.assertEqual(len(rows),20)
        self.assertEqual(json.loads(rows[13]['qualifiers'])['value'],'-0.5 mV')

    def test_every_selector_resolves(self):
        result = np.build(self.index, self.payload, self.root/'out')
        sources, blocks = np.source_maps(self.index)
        for c in result['assertions']:
            for e in c['evidence']:
                self.assertEqual(blocks[(e['source_id'],e['block_id'])]['text'][e['start']:e['end']],e['quote'])

    def test_fabricated_quote(self):
        self.payload['claims'][0]['evidence'][0]['quote'] = 'Unreported invented finding'
        self.assertIn('evidence_binding_failed',self.errors())

    def test_wrong_offset(self):
        self.payload['claims'][0]['evidence'][0]['start'] = 1
        self.assertIn('evidence_binding_failed',self.errors())

    def test_wrong_exclusive_end(self):
        self.payload['claims'][0]['evidence'][0]['end'] = 4
        self.assertIn('evidence_binding_failed',self.errors())

    def test_source_changed(self):
        (self.root/'toy-source.txt').write_text('different version',encoding='utf-8')
        self.assertIn('source_hash_mismatch',self.errors())

    def test_missing_source(self):
        (self.root/'toy-source.txt').unlink()
        self.assertIn('source_unavailable',self.errors())

    def test_context_not_support(self):
        self.payload['claims'][0]['evidence'][0]['role'] = 'context'
        self.assertIn('no_supporting_evidence',self.errors())

    def test_contradiction_not_silently_accepted(self):
        self.payload['claims'][0]['evidence'].append({**self.payload['claims'][0]['evidence'][0],'role':'contradicts'})
        self.assertIn('unresolved_contradiction',self.errors())

    def test_missing_semantic_review(self):
        self.payload['claims'][0]['review']['scope'] = False
        self.assertIn('semantic_review_incomplete',self.errors())

    def test_inference_requires_premises(self):
        self.payload['claims'][0]['status'] = 'inferred'
        self.assertIn('inference_premises_missing',self.errors())

    def test_explicit_inference_accepted(self):
        c = self.payload['claims'][0]
        c['status']='inferred'; c['evidence'][0]['type']='indirect'
        c['derivation']='Curator inference for a toy control from the cited premise; not a real finding.'
        self.assertEqual(self.errors(),set())

    def test_registry(self):
        self.payload['claims'][0]['predicate']='proves_everything'
        self.assertIn('predicate_not_controlled',self.errors())

    def test_ambiguous_quote_requires_start(self):
        source = self.root/'repeated.txt'; source.write_text('A is B. A is B.',encoding='utf-8')
        idx = np.index_sources([source]); ss, bb = np.source_maps(idx)
        e={'source_id':idx['sources'][0]['id'],'block_id':'p1-b1','quote':'A is B.','type':'direct','role':'supports'}
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            np.bind(e,ss,bb)
        self.assertEqual(np.bind({**e,'start':8,'end':15},ss,bb)['start'],8)

    def test_unknown_metadata_not_invented(self):
        idx = np.index_sources([self.root/'toy-source.txt'])
        self.assertIsNone(idx['sources'][0]['metadata']['year'])
        self.assertEqual(idx['sources'][0]['metadata']['authors'],[])

    def test_scope_changes_identity(self):
        c = copy.deepcopy(self.payload['claims'][0]); original=np.identity(c)
        c['qualifiers']['temperature']='400 K'
        self.assertNotEqual(original,np.identity(c))

    def test_polarity_changes_identity(self):
        c = copy.deepcopy(self.payload['claims'][0]); original=np.identity(c)
        c['polarity']='negative'
        self.assertNotEqual(original,np.identity(c))

    def test_modality_changes_identity(self):
        c = copy.deepcopy(self.payload['claims'][0]); original=np.identity(c)
        c['modality']='tentative'
        self.assertNotEqual(original,np.identity(c))

    def test_duplicate_report_keeps_evidence(self):
        self.payload['claims'].append({**copy.deepcopy(self.payload['claims'][0]),'id':'C21'})
        records, report = np.audit(self.index,self.payload['claims'],True)
        self.assertIn('duplicate_candidate',{e['code'] for e in report['warnings']})
        self.assertEqual(len(records),21)

    def test_no_unconditional_positive_rdf(self):
        result=np.build(self.index,self.payload,self.root/'out')
        rdf=(self.root/'out/nanopubs.trig').read_text(encoding='utf-8')
        self.assertEqual(rdf.count('a np:Nanopublication'),20)
        self.assertEqual(rdf.count('a ex:QualifiedAssertion'),20)
        self.assertIn('ex:polarity "negative"',rdf)
        self.assertIn('ex:modality "hypothetical"',rdf)

    def test_invalid_build_removes_stale_rdf(self):
        np.build(self.index,self.payload,self.root/'out')
        self.payload['claims'][0]['evidence'][0]['quote']='invented'
        result=np.build(self.index,self.payload,self.root/'out')
        self.assertEqual(result['status'],'partial')
        self.assertFalse((self.root/'out/nanopubs.trig').exists())
        self.assertTrue((self.root/'out/result.json').exists())

    def test_unresolved_not_success(self):
        c=self.payload['claims'][0]; c['status']='insufficient_evidence'; c['evidence']=[]
        result=np.build(self.index,self.payload,self.root/'out')
        self.assertEqual(result['status'],'partial')
        self.assertEqual(result['assertions'][0]['status'],'insufficient_evidence')

    def test_unicode_selector_codepoints(self):
        source=self.root/'unicode.txt'; source.write_text('μM 条件下 A降低X。',encoding='utf-8')
        idx=np.index_sources([source]); ss,bb=np.source_maps(idx)
        e={'source_id':idx['sources'][0]['id'],'block_id':'p1-b1','quote':'A降低X','role':'supports','type':'direct'}
        self.assertEqual(np.bind(e,ss,bb)['start'],7)

    def test_duplicate_claim_id_is_error(self):
        self.payload['claims'][1]['id']='C1'
        self.assertIn('duplicate_claim_id',self.errors())

    def test_blank_source_is_unusable(self):
        source=self.root/'blank.txt'; source.write_text('',encoding='utf-8')
        idx=np.index_sources([source])
        self.assertEqual(idx['sources'][0]['blocks'],[])
        self.assertEqual(idx['sources'][0]['warnings'][0]['code'],'no_text')

    def test_edited_index_not_original(self):
        self.index['sources'][0]['blocks'][0]['text']='Fabricated replacement'
        self.assertIn('indexed_text_not_original',self.errors())

    def test_malformed_claim_not_accepted(self):
        self.payload['claims'].append('not a claim object')
        self.assertIn('claim_not_object',self.errors())

    def test_malformed_evidence_not_accepted(self):
        self.payload['claims'][0]['evidence']=['not an evidence object']
        self.assertIn('evidence_binding_failed',self.errors())


if __name__ == '__main__':
    unittest.main(verbosity=2)

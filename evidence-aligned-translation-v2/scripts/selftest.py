#!/usr/bin/env python3
"""Synthetic software controls. Never official cases or translation benchmarks."""
import argparse
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('lt', Path(__file__).with_name('lt.py'))
lt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lt)


def issues(source, target, terms=None, state='translated'):
    s = {'src': source, 'action': 'translate', 'kind': 'para'}
    return {x[0] for x in lt.check_segment(s, {'tgt': target, 'state': state}, terms or [], True)}


class Fidelity(unittest.TestCase):
    def test_negative_loss(self):
        self.assertIn('number_missing', issues('The value is −3.2.', '该值为 3.2。'))

    def test_minus_alias(self):
        self.assertEqual(lt.nums('−3.2'), lt.nums('-3.2'))

    def test_exponent_sign(self):
        self.assertIn('number_missing', issues('Concentration 3e-5 M.', '浓度 3e5 M。'))

    def test_exponent_value(self):
        self.assertIn('number_missing', issues('Value 1.2e-4.', '值为 1.2e-3。'))

    def test_exponent_faithful(self):
        self.assertEqual(lt.nums('Value 1.2e-4.'), lt.nums('值为 1.2e-4。'))

    def test_leading_decimal_sign(self):
        self.assertNotEqual(lt.nums('−.5'), lt.nums('.5'))

    def test_number_multiplicity(self):
        self.assertIn('number_missing', issues('Values 3, 3 and 7.', '值为 3 和 7。'))

    def test_unit_change(self):
        self.assertIn('unit_mismatch', issues('Length 5 nm.', '长度 5 mm。'))

    def test_citation_loss(self):
        self.assertIn('citation_missing', issues('See [2, 4].', '参见 [2]。'))

    def test_citation_added(self):
        self.assertIn('citation_extra', issues('See [2].', '参见 [2] 和 [3]。'))

    def test_inline_math_change(self):
        self.assertIn('math_altered', issues('Use $x^2+y$.', '使用 $x^3+y$。'))

    def test_display_math_change(self):
        self.assertIn('math_altered', issues(r'Use \[x^2+y\].', r'使用 \[x^3+y\]。'))

    def test_label_correct(self):
        self.assertNotIn('ref_label_missing', issues('Fig. 2 shows a value.', '图 2 显示一个数值。'))

    def test_label_preserved_english(self):
        self.assertEqual(lt.ref_labels('Fig. 2', True), lt.ref_labels('Fig. 2', False))

    def test_label_change(self):
        self.assertIn('ref_label_missing', issues('Fig. 2 shows a value.', '图 3 显示一个数值。'))

    def test_locked_english_bypass(self):
        terms = [{'src': 'band gap', 'tgt': '带隙', 'avoid': ['能隙']}]
        self.assertIn('term_missing', issues('The band gap is 2 eV.', 'band gap 为 2 eV。', terms))

    def test_locked_target(self):
        terms = [{'src': 'band gap', 'tgt': '带隙', 'avoid': ['能隙']}]
        self.assertNotIn('term_missing', issues('The band gap is 2 eV.', '带隙为 2 eV。', terms))

    def test_forbidden_variant(self):
        terms = [{'src': 'band gap', 'tgt': '带隙', 'avoid': ['能隙']}]
        self.assertIn('term_variant', issues('The band gap is 2 eV.', '带隙（能隙）为 2 eV。', terms))

    def test_keep_not_success(self):
        self.assertIn('untranslated_keep', issues('Required prose.', 'Required prose.', state='kept'))

    def test_negation_loss(self):
        self.assertIn('negation_dropped', issues('The sample did not react.', '样品发生了反应。'))

    def test_nonadjacent_pages_not_joined(self):
        rows = lt.build_segments([(2, 'The result depends on'), (4, 'the parameter.')], {})
        self.assertEqual(len(rows), 2)

    def test_adjacent_continuation(self):
        rows = lt.build_segments([(2, 'The result depends on'), (3, 'the parameter.')], {})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['pages'], [2, 3])

    def test_front_matter_not_skipped(self):
        rows = lt.build_segments([(1, 'A research title'), (1, 'Only a small effect was observed.')], {})
        self.assertEqual(rows[1]['action'], 'translate')

    def test_table_not_skipped(self):
        rows = lt.build_segments([(2, '3 4 5 6 7 8 9 0 1 2 3 4')], {})
        self.assertEqual(rows[0]['action'], 'translate')

    def test_invalid_page_range(self):
        with self.assertRaises(SystemExit):
            lt.parse_pages('4-2')


class Workflow(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        lt.WORK, lt.OUT = str(self.root / 'work'), str(self.root / 'out')
        self.source = self.root / 'source.txt'
        self.source.write_text('# Results\n\nThe band gap is 2 eV.\n\nThe value is −3.2.', encoding='utf8')
        self.call(lt.cmd_extract, input=str(self.source), src='en', tgt='zh', pages=None, ocr=False, ocr_lang='eng')

    def tearDown(self):
        self.temp.cleanup()

    def call(self, fn, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            return fn(argparse.Namespace(**kwargs))

    def ingest(self, text):
        path = self.root / 'batch.txt'
        path.write_text(text, encoding='utf8')
        self.call(lt.cmd_ingest, file=str(path))

    def check(self):
        self.call(lt.cmd_check, verbose=False, limit=100, fail_on_error=False)
        return lt.jload(lt.CHK())

    def test_complete_workflow(self):
        self.ingest('@@S0001\n结果\n@@S0002\n带隙为 2 eV。\n@@S0003\n该值为 −3.2。')
        self.assertEqual(self.check()['summary']['errors'], 0)
        self.call(lt.cmd_render, pdf=False)
        self.call(lt.cmd_result, case=None, case_id='synthetic-only', status=None, extra=None, note='Synthetic interface control')
        result = lt.jload(str(self.root / 'out' / 'result.json'))
        self.assertEqual(result['case_id'], 'synthetic-only')
        self.assertEqual(result['status'], 'success')
        self.assertTrue((self.root / 'out' / 'bilingual.html').is_file())

    def test_duplicate_atomic(self):
        self.ingest('@@S0001\n结果')
        before = Path(lt.TRN()).read_bytes()
        with self.assertRaises(SystemExit):
            self.ingest('@@S0002\n带隙为 2 eV。\n@@S0002\n重复')
        self.assertEqual(Path(lt.TRN()).read_bytes(), before)

    def test_unknown_atomic(self):
        with self.assertRaises(SystemExit):
            self.ingest('@@S0001\n结果\n@@S9999\n未知')
        self.assertFalse(Path(lt.TRN()).exists())

    def test_order_atomic(self):
        with self.assertRaises(SystemExit):
            self.ingest('@@S0002\n带隙为 2 eV。\n@@S0001\n结果')
        self.assertFalse(Path(lt.TRN()).exists())

    def test_empty_atomic(self):
        with self.assertRaises(SystemExit):
            self.ingest('@@S0001\n结果\n@@S0002\n')
        self.assertFalse(Path(lt.TRN()).exists())

    def test_missing_segment(self):
        self.ingest('@@S0001\n结果')
        self.assertIn('not_translated', {i['type'] for i in self.check()['issues']})

    def test_source_mutation(self):
        self.ingest('@@S0002\n带隙为 2 eV。')
        data = lt.load_segs()
        data['segments'][1]['src'] = 'The band gap is 3 eV.'
        lt.jsave(lt.SEG(), data)
        self.assertIn('source_changed', {i['type'] for i in self.check()['issues']})

    def test_existing_ledger_protected(self):
        before = Path(lt.SEG()).read_bytes()
        with self.assertRaises(SystemExit):
            self.call(lt.cmd_extract, input=str(self.source), src='en', tgt='zh', pages=None, ocr=False, ocr_lang='eng')
        self.assertEqual(Path(lt.SEG()).read_bytes(), before)

    def test_stale_check_not_trusted(self):
        lt.jsave(lt.CHK(), {'summary': {'errors': 0}, 'issues': []})
        self.call(lt.cmd_result, case=None, case_id='synthetic', status=None, extra=None, note='')
        result = lt.jload(str(self.root / 'out' / 'result.json'))
        self.assertEqual(result['status'], 'partial')
        self.assertGreater(result['uncertainty']['unresolved_error_count'], 0)

    def test_formfeed_pages(self):
        lt.WORK = str(self.root / 'paginated')
        self.source.write_text('First paragraph.\fSecond paragraph.', encoding='utf8')
        self.call(lt.cmd_extract, input=str(self.source), src='en', tgt='zh', pages='2', ocr=False, ocr_lang='eng')
        segs = lt.load_segs()['segments']
        self.assertEqual(segs[0]['pages'], [2])
        self.assertEqual(segs[0]['src'], 'Second paragraph.')

    def test_no_fake_text_pages(self):
        lt.WORK = str(self.root / 'unpaginated')
        with self.assertRaises(SystemExit):
            self.call(lt.cmd_extract, input=str(self.source), src='en', tgt='zh', pages='2', ocr=False, ocr_lang='eng')


if __name__ == '__main__':
    unittest.main(verbosity=2)

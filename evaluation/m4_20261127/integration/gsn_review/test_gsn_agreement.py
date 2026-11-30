"""Regression tests for the GSN review agreement script, on constructed forms (not real reviews).

    python -m unittest discover -s evaluation/m4_20261127/integration/gsn_review -p 'test_gsn_agreement.py'
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gsn_agreement as G  # noqa: E402

BASE = ['yes', 'yes', 'yes', 'yes', 'no', 'yes']


def write_form(path, reviewer, changes=None):
    rows = []
    for obj in G.OBJECTS:
        answers, note = (changes or {}).get(obj, (BASE, ''))
        rows.append(','.join([obj] + answers + [note]))
    path.write_text(f'reviewer: {reviewer}\nreview_date: 2026-11-29\n\n' + ','.join(G.COLUMNS) + '\n'
                    + '\n'.join(rows) + '\n', encoding='utf-8')
    return path


class Agreement(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_undefined_kappa_is_reported_as_undefined(self):
        a = write_form(self.dir / 'a.csv', 'A')
        b = write_form(self.dir / 'b.csv', 'B')
        report, issues = G.agreement(a, b)
        self.assertEqual(issues, [])
        for q in G.QUESTIONS:  # identical constant answers: chance agreement 1
            self.assertEqual(report['per_question'][q]['cohens_kappa'], 'undefined')
            self.assertEqual((report['per_question'][q]['agree'], report['per_question'][q]['of']), (5, 5))
        self.assertNotIn('cohens_kappa_pooled', report)
        self.assertEqual(report['all_items_raw_agreement'], {'agree': 30, 'of': 30})

    def test_disagreement_counts_and_defined_kappa(self):
        a = write_form(self.dir / 'a.csv', 'A', {'milk_1': (['yes', 'no', 'yes', 'yes', 'no', 'yes'], 'S1 to U1 is weak')})
        b = write_form(self.dir / 'b.csv', 'B')
        report, _ = G.agreement(a, b)
        row = report['per_question']['logical_consistency']
        self.assertEqual((row['agree'], row['of']), (4, 5))
        self.assertEqual(row['cohens_kappa'], 0.0)  # defined: one reviewer varied
        self.assertEqual([(d['object_id'], d['question']) for d in report['disagreements']],
                         [('milk_1', 'logical_consistency')])

    def test_invalid_forms_are_refused(self):
        bad = write_form(self.dir / 'bad.csv', 'C', {'milk_1': (['yes', 'maybe', 'yes', 'yes', 'no', 'yes'], '')})
        self.assertTrue(any('yes, no or uncertain' in i for i in G.read_form(bad)[2]))
        no_note = write_form(self.dir / 'nonote.csv', 'D', {'milk_1': (['yes', 'no', 'yes', 'yes', 'no', 'yes'], '')})
        self.assertTrue(any('notes required' in i for i in G.read_form(no_note)[2]))
        same = write_form(self.dir / 'same.csv', 'A')
        self.assertEqual(G.agreement(same, same)[1], ['the two forms name the same reviewer'])

    def test_sources_match_the_binding(self):
        self.assertEqual(G.check_sources(), [])


RESULTS = Path(__file__).resolve().parent / 'results'


class CommittedResults(unittest.TestCase):
    """The committed agreement and final counts are exactly what the script computes from the committed forms."""

    def test_agreement_and_final_judgments_recompute(self):
        a, b = RESULTS / 'GSN_REVIEW_Alex_Hashemi.csv', RESULTS / 'GSN_REVIEW_Ryiad_Alelaioy.csv'
        for form in (a, b):
            self.assertEqual(G.read_form(form)[2], [], form.name)
        report, issues = G.agreement(a, b)
        self.assertEqual(issues, [])
        self.assertEqual(report, json.loads((RESULTS / 'AGREEMENT.json').read_text(encoding='utf-8')))
        final, issues = G.summarize(RESULTS / 'GSN_REVIEW_RECONCILED.csv')
        self.assertEqual(issues, [])
        self.assertEqual(final, json.loads((RESULTS / 'FINAL_JUDGMENTS.json').read_text(encoding='utf-8')))


if __name__ == '__main__':
    unittest.main()

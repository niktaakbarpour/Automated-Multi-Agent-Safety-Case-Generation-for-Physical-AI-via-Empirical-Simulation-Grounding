"""Critic -> Revision -> second Critic for R1 v3, end to end on CPU. No model is called.

    python3 -m unittest integration.tests.test_revision_r1v3_pipeline -v

The second-Critic reports with an unresolved target or a new problem are constructed test inputs (the deterministic
R1 v3 Critic would not produce them here); they exercise the follow-up comparison, not the Critic.
"""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from drafter.revision import r1v3 as RV
from drafter.validation import ContractError
from evaluation.r1_v4.provenance import digest
from integration import revision_r1v3 as RUN
from drafter.tests.test_revision_r1v3 import TEST_APPROVAL


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        cls.genuine = RUN.run('genuine', 'template', cls.out / 'genuine')
        cls.planted = RUN.run('planted', 'template', cls.out / 'planted', approvals=[TEST_APPROVAL])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def load(self, case, name):
        return json.loads((self.out / case / name).read_text(encoding='utf-8'))

    def test_no_actionable_findings_skips_revision_and_second_critic(self):
        self.assertEqual(self.genuine['stages'], {'critic_1': 'completed', 'actionable_findings': 0,
                                                  'awaiting_human_decision': [],
                                                  'revision': 'skipped_no_actionable_findings',
                                                  'second_critic': 'not_applicable', 'followup': 'not_applicable'})
        self.assertFalse((self.out / 'genuine' / 'CRITIC_REPORT_2.json').exists())
        self.assertEqual(RUN.verify(self.out / 'genuine'), [])

    def test_planted_defect_is_fixed_without_new_problem_and_scope_is_kept(self):
        self.assertEqual(self.planted['stages']['revision'], 'revised')
        followup = self.load('planted', 'FOLLOWUP.json')
        self.assertTrue(followup['all_answered_findings_resolved'])
        self.assertFalse(followup['new_problem_flagged_by_second_critic'])
        self.assertTrue(followup['scope_and_evidence_preserved'], followup['scope_checks'])
        second = self.load('planted', 'CRITIC_REPORT_2.json')
        self.assertEqual((second['review_status'], second['criticisms'], second['test_fixture']),
                         ('completed', [], True))
        self.assertEqual(second['summary']['accepted_execution_outcome'], 'insufficient_information')
        self.assertEqual(RUN.verify(self.out / 'planted'), [])

    def test_finding_without_recorded_decision_waits_for_a_person(self):
        manifest = RUN.run('planted', 'template', self.out / 'no-approval')
        self.assertEqual(manifest['stages']['awaiting_human_decision'], ['CRIT-001'])
        self.assertEqual(manifest['stages']['revision'], 'skipped_no_actionable_findings')
        self.assertEqual(RUN.verify(self.out / 'no-approval'), [])

    def test_verify_detects_a_changed_output(self):
        changed = self.out / 'changed'
        RUN.run('planted', 'template', changed, approvals=[TEST_APPROVAL])
        result = self.load('changed', 'REVISION_RESULT.json')
        result['edits'][0]['after'] = 'Edited after the run, which verify must notice.'
        (changed / 'REVISION_RESULT.json').write_text(json.dumps(result), encoding='utf-8')
        self.assertTrue(any('REVISION_RESULT.json' in i for i in RUN.verify(changed)))

    def test_outputs_are_never_silently_replaced(self):
        RUN.run('planted', 'template', self.out / 'planted', approvals=[TEST_APPROVAL])  # identical: allowed
        from integration.orchestrator import OrchestrationError
        with self.assertRaises(OrchestrationError):
            RUN.run('genuine', 'template', self.out / 'planted')

    def test_model_method_requires_explicit_authorization(self):
        with self.assertRaises(RUN.RunError):
            RUN.make_method('model', 'config.json', authorized=False)


class Followup(unittest.TestCase):
    """Constructed second-Critic reports: the comparison logic, not the Critic."""

    @classmethod
    def setUpClass(cls):
        files, _ = RUN.pipeline('planted', RV.TemplateMethod(), approvals=[TEST_APPROVAL])
        cls.files = files
        cls.revision_request = files['REVISION_REQUEST.json']
        cls.result = files['REVISION_RESULT.json']
        cls.second_request = files['CRITIC_REQUEST_2.json']
        cls.second_report = files['CRITIC_REPORT_2.json']

    def followup(self, report):
        return RV.followup(self.revision_request, self.result, self.second_request, report)

    def test_target_still_flagged_is_reported(self):
        report = deepcopy(self.second_report)
        report['criticisms'] = deepcopy(self.revision_request['critic_report']['criticisms'])
        out = self.followup(report)
        self.assertFalse(out['all_answered_findings_resolved'])
        self.assertTrue(out['answered_findings'][0]['still_flagged'])

    def test_new_problem_is_reported(self):
        report = deepcopy(self.second_report)
        new = deepcopy(self.revision_request['critic_report']['criticisms'][0])
        new.update(criticism_id='CRIT-001', object_id='butter_1', node_id='butter_1:S1')
        report['criticisms'] = [new]
        out = self.followup(report)
        self.assertTrue(out['all_answered_findings_resolved'])
        self.assertTrue(out['new_problem_flagged_by_second_critic'])
        self.assertEqual(out['new_findings'][0]['fingerprint'][2:], ['butter_1', 'butter_1:S1'])

    def test_second_critic_must_review_this_revision(self):
        other = deepcopy(self.second_request)
        other['derivation'] = RUN.planted_derivation(RUN.load_inputs()[2])
        with self.assertRaises(ContractError):
            self.followup_for(other)

    def followup_for(self, request):
        report = {**self.second_report, 'request_id': request['request_id']}
        report['provenance'] = {**report['provenance'], 'critic_request_sha256': digest(request)}
        return RV.followup(self.revision_request, self.result, request, report)


if __name__ == '__main__':
    unittest.main()

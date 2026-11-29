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
from unittest.mock import patch

from critic.llm import ScriptedLLM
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

    def test_approved_model_finding_reuses_first_report_and_runs_second_critic(self):
        first = self.load('planted', 'CRITIC_REQUEST_1.json')
        target = RUN.PLANTED
        valid = {'category': 'C06', 'object_id': target['object_id'], 'node_id': target['node_id'],
                 'claim_quote': target['after'], 'explanation': 'The claim exceeds admitted evidence.',
                 'evidence_ids': [], 'suggested_action': 'State the outcome as unresolved.'}
        invalid = {**valid, 'node_id': 'milk_1:unknown'}
        report = RUN.critic(first, first['drafter_request']['requirement_configuration']['protected_objects'],
                            ScriptedLLM(json.dumps({'findings': [invalid, valid]})))
        self.assertEqual(len(report['rejected_llm_findings']), 1)
        proposal = next(row for row in report['criticisms'] if row['finding_source'] == 'llm_proposed')
        self.assertEqual(proposal['evidence_ids'], [])
        approval = {**TEST_APPROVAL, 'criticism_id': proposal['criticism_id'], 'critic_report_sha256': digest(report)}

        second = ScriptedLLM('{"findings":[]}')
        with patch.object(second, 'complete', wraps=second.complete) as complete:
            pending, stages = RUN.pipeline('planted', RV.TemplateMethod(), critic_llm=second,
                                           first_critic_report=report)
            self.assertEqual(stages['actionable_findings'], 0)
            self.assertNotIn('CRITIC_REPORT_2.json', pending)
            complete.assert_not_called()
            files, stages = RUN.pipeline('planted', RV.TemplateMethod(), critic_llm=second,
                                         first_critic_report=report, approvals=[approval])
            complete.assert_called_once()
            self.assertNotIn(target['after'], complete.call_args.args[1])

        self.assertEqual(stages['actionable_findings'], 1)
        self.assertEqual(stages['revision'], 'revised')
        self.assertEqual(files['CRITIC_REPORT_1.json'], report)
        self.assertTrue(files['CRITIC_REPORT_2.json']['llm']['called'])
        self.assertNotEqual(report['request_id'], files['CRITIC_REPORT_2.json']['request_id'])
        self.assertTrue(files['FOLLOWUP.json']['scope_and_evidence_preserved'])
        self.assertEqual(files['CRITIC_REPORT_2.json']['summary']['accepted_execution_outcome'],
                         'insufficient_information')
        destination = self.out / 'saved-model-first'
        RUN.run('planted', 'template', destination, first_critic_report=report, approvals=[approval])
        model_second = files['CRITIC_REPORT_2.json']
        saved_second = self.out / 'model-second.json'
        saved_second.write_text(json.dumps(model_second), encoding='utf-8')
        model_followup = self.out / 'model-followup.json'
        baseline_followup = (destination / 'FOLLOWUP.json').read_bytes()
        self.assertEqual(RUN.main(['followup', '--run-dir', str(destination), '--second-critic-report',
                                   str(saved_second), '--out', str(model_followup)]), 0)
        self.assertEqual(json.loads(model_followup.read_text(encoding='utf-8')), files['FOLLOWUP.json'])
        self.assertEqual((destination / 'FOLLOWUP.json').read_bytes(), baseline_followup)
        tampered = {**model_second, 'checker_admission': [{'admission_status': 'admitted'}]}
        with self.assertRaisesRegex(RUN.RunError, 'model_findings_differ_from_recheck'):
            RUN.validate_saved_critic_report(files['CRITIC_REQUEST_2.json'], tampered,
                                            first['drafter_request']['requirement_configuration']['protected_objects'])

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
        report['criticisms'][0]['check_id'] = 'LLM'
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

    def test_second_critic_must_keep_the_first_request_evidence(self):
        changed = {**self.second_request, 'checker_assessments': [{'fixture': 'not-in-first-request'}]}
        with self.assertRaisesRegex(ContractError, 'second_critic_request_not_for_this_revision'):
            self.followup_for(changed)

    def followup_for(self, request):
        report = {**self.second_report, 'request_id': request['request_id']}
        report['provenance'] = {**report['provenance'], 'critic_request_sha256': digest(request)}
        return RV.followup(self.revision_request, self.result, request, report)


if __name__ == '__main__':
    unittest.main()

"""Critic -> Revision -> second Critic for R1 v3, end to end on CPU. No model is called.

    python3 -m unittest integration.tests.test_revision_r1v3_pipeline -v

The second-Critic reports with an unresolved target or a new problem are constructed test inputs (the deterministic
R1 v3 Critic would not produce them here); they exercise the follow-up comparison, not the Critic.
"""
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from critic.llm import OpenAICompatibleLLM, ScriptedLLM
from drafter.llm import CompletionResult, ModelDiscoveryResult
from drafter.revision import r1v3 as RV
from drafter.validation import ContractError
from evaluation.r1_v4.provenance import digest
from integration import revision_r1v3 as RUN
from integration.orchestrator import OrchestrationError
from drafter.tests.test_revision_r1v3 import TEST_APPROVAL, good_reply
from drafter.tests.test_generation import reply as completion_reply

CONFIG = RUN.ROOT / 'evaluation/m4_20261127/integration/task8b_revision_r1v3/QWEN3_32B_REVISION_MODEL_CONFIG.json'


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
        prepared = self.out / 'prepared-model-first'
        self.assertEqual(RUN.main(['prepare', '--case', 'planted', '--out-dir', str(prepared)]), 0)
        self.assertEqual(json.loads((prepared / 'CRITIC_REQUEST_1.json').read_bytes()), first)
        saved_first = prepared / 'CRITIC_REPORT_1.json'
        saved_first.write_text(json.dumps(report), encoding='utf-8')
        blank_decisions = prepared / 'APPROVALS.blank.json'
        self.assertEqual(RUN.main(['prepare-approvals', '--case', 'planted', '--first-critic-report',
                                   str(saved_first), '--out', str(blank_decisions)]), 0)
        rows = json.loads(blank_decisions.read_bytes())
        self.assertEqual({row['criticism_id'] for row in rows}, {'CRIT-001', proposal['criticism_id']})
        for row in rows:
            self.assertEqual(row, {**approval, 'criticism_id': row['criticism_id'], 'decision': '', 'approver': '',
                                   'approved_on': '', 'attestation': ''})
        with self.assertRaisesRegex(OrchestrationError, 'critic_report_contract_or_request_mismatch'):
            RUN.prepare_approvals('genuine', report)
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
        self.assertEqual(RUN.verify(destination), [])
        tampered = {**model_second, 'checker_admission': [{'admission_status': 'admitted'}]}
        with self.assertRaisesRegex(RUN.RunError, 'model_findings_differ_from_recheck'):
            RUN.validate_saved_critic_report(files['CRITIC_REQUEST_2.json'], tampered,
                                            first['drafter_request']['requirement_configuration']['protected_objects'])

    def test_hestia_path_requires_completed_critic_calls_with_matching_settings(self):
        first = self.load('planted', 'CRITIC_REQUEST_1.json')
        objects = first['drafter_request']['requirement_configuration']['protected_objects']
        model = 'Qwen/Qwen3-32B'
        backend = OpenAICompatibleLLM(base_url='http://127.0.0.1:1/v1', model=model, api_key='test')
        message = {'model': model, 'choices': [{'finish_reason': 'stop', 'message': {'content': '{"findings":[]}'}}]}
        with self.assertRaisesRegex(RUN.RunError, 'completed_model_critic_review_required'):
            RUN.prepare_approvals('planted', self.load('planted', 'CRITIC_REPORT_1.json'), require_model_review=True)
        with patch('critic.llm.urllib.request.urlopen', return_value=BytesIO(json.dumps(message).encode())):
            first_report = RUN.critic(first, objects, backend)
        blank, = RUN.prepare_approvals('planted', first_report, require_model_review=True)
        self.assertEqual(blank['critic_report_sha256'], digest(first_report))
        approval = {**TEST_APPROVAL, 'critic_report_sha256': blank['critic_report_sha256']}
        destination = self.out / 'hestia-model'
        RUN.run('planted', 'template', destination, first_critic_report=first_report, approvals=[approval],
                require_model_review=True)
        second = self.load('hestia-model', 'CRITIC_REQUEST_2.json')
        followup = destination / 'model-second' / 'FOLLOWUP_MODEL.json'
        with self.assertRaisesRegex(RUN.RunError, 'completed_model_critic_review_required'):
            RUN.attach_second_critic_report(destination, RUN.critic(second, objects), followup,
                                            require_model_review=True)
        with patch('critic.llm.urllib.request.urlopen', return_value=BytesIO(json.dumps(message).encode())):
            second_report = RUN.critic(second, objects, backend)
        edited = deepcopy(second_report)
        edited['llm']['settings']['temperature'] = 0.7
        with self.assertRaisesRegex(RUN.RunError, 'second_critic_model_settings_differ'):
            RUN.attach_second_critic_report(destination, edited, followup, require_model_review=True)
        self.assertFalse(followup.exists())
        result = RUN.attach_second_critic_report(destination, second_report, followup, require_model_review=True)
        self.assertTrue(result['scope_and_evidence_preserved'])
        self.assertEqual(RUN.verify(destination), [])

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

    def test_output_directory_must_be_outside_the_repository(self):
        with self.assertRaises(RUN.RunError):
            RUN.run('genuine', 'template', RUN.ROOT / 'artifacts' / 'task8b-inside-repo')
        self.assertFalse((RUN.ROOT / 'artifacts' / 'task8b-inside-repo').exists())

    def test_model_method_requires_explicit_authorization(self):
        with self.assertRaises(RUN.RunError):
            RUN.make_method('model', 'config.json', authorized=False)

    def test_model_revision_and_failed_reply_replay(self):
        config = RUN.ROOT / RUN.FIXTURE.with_name('QWEN3_32B_REVISION_MODEL_CONFIG.json')
        revision = self.load('planted', 'REVISION_REQUEST.json')
        reply = RV.TemplateMethod().propose(RV.permitted_information(revision))['reply']
        completions = {
            'revised': CompletionResult(status='ok', text=json.dumps(reply), parsed_json=reply),
            'missing': CompletionResult(status='error', text='invalid JSON', error_code='invalid_completion_json'),
        }
        discovery = ModelDiscoveryResult(status='ok', configured_model_available=True)
        with patch('drafter.llm.LocalModelClient.discover_models', return_value=discovery):
            for status, completion in completions.items():
                with self.subTest(status=status), patch('drafter.llm.LocalModelClient.complete',
                                                       return_value=completion) as complete:
                    destination = self.out / ('model-' + status)
                    manifest = RUN.run('planted', 'model', destination, approvals=[TEST_APPROVAL],
                                       model_config=config, authorized=True)
                    self.assertEqual(manifest['stages']['revision'], status)
                    self.assertTrue(manifest['model_inference']['request_sent'])
                    self.assertEqual(manifest['model_inference']['status'],
                                     'completed' if status == 'revised' else 'attempted_failed')
                    self.assertEqual(RUN.verify(destination), [])
                    complete.assert_called_once()
        with patch('drafter.llm.LocalModelClient.discover_models') as discover:
            manifest = RUN.run('genuine', 'model', self.out / 'model-skipped', model_config=config, authorized=True)
        discover.assert_not_called()
        self.assertEqual(manifest['model_inference'], {'status': 'skipped_no_actionable_findings',
                                                      'request_sent': False, 'completion_ok': False})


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



def run_model(case, out, *, available=True, completion='ok', seed=None, approvals=None):
    """Run with the model method and a patched client (no network). Returns (manifest, client class mock)."""
    with patch('drafter.llm.LocalModelClient') as client_class:
        client = client_class.return_value
        client.discover_models.return_value = ModelDiscoveryResult(
            status='ok', model_ids=('Qwen/Qwen3-32B',), configured_model_available=available)
        client.complete.return_value = (completion_reply(good_reply()) if completion == 'ok' else
                                        CompletionResult(status='error', error_code='timeout',
                                                         message='The model-server request timed out.'))
        manifest = RUN.run(case, 'model', out, model_config=CONFIG, authorized=True, seed=seed,
                           approvals=[TEST_APPROVAL] if approvals is None else approvals)
    return manifest, client_class


class ModelExecutionStatus(unittest.TestCase):
    """The manifest records what happened at the model, from the trace, not the method that was chosen."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def check(self, manifest, status, request_sent, completion_ok, revision):
        self.assertEqual(manifest['model_inference'], {'status': status, 'request_sent': request_sent,
                                                       'completion_ok': completion_ok})
        self.assertEqual(manifest['stages']['revision'], revision)

    def test_skipped_when_nothing_is_actionable(self):
        manifest, client_class = run_model('genuine', self.out / 'genuine', approvals=[])
        self.check(manifest, 'skipped_no_actionable_findings', False, False, 'skipped_no_actionable_findings')
        client_class.assert_not_called()
        self.assertEqual(manifest['model_configuration']['model_id'], 'Qwen/Qwen3-32B')
        self.assertEqual(RUN.verify(self.out / 'genuine'), [])

    def test_completed(self):
        manifest, client_class = run_model('planted', self.out / 'completed')
        self.check(manifest, 'completed', True, True, 'revised')
        self.assertEqual(client_class.return_value.complete.call_count, 1)
        self.assertEqual(RUN.verify(self.out / 'completed'), [])

    def test_failed_before_request(self):
        manifest, client_class = run_model('planted', self.out / 'unavailable', available=False)
        self.check(manifest, 'failed_before_request', False, False, 'missing')
        client_class.return_value.complete.assert_not_called()
        self.assertEqual(RUN.verify(self.out / 'unavailable'), [])

    def test_attempted_failed(self):
        manifest, _ = run_model('planted', self.out / 'timeout', completion='error')
        self.check(manifest, 'attempted_failed', True, False, 'missing')
        self.assertEqual(RUN.verify(self.out / 'timeout'), [])

    def test_template_has_no_model_inference(self):
        manifest = RUN.run('planted', 'template', self.out / 'template', approvals=[TEST_APPROVAL])
        self.check(manifest, 'not_applicable_no_model_method', False, False, 'revised')
        self.assertIsNone(manifest['model_configuration'])

    def test_predefined_seed_is_used_and_recorded(self):
        manifest, client_class = run_model('planted', self.out / 'seed43', seed=43)
        self.assertEqual(client_class.call_args.args[0].seed, 43)
        self.assertEqual(manifest['model_configuration']['seed'], 43)
        result = json.loads((self.out / 'seed43' / 'REVISION_RESULT.json').read_text())
        self.assertEqual(result['trace']['configuration']['seed'], 43)
        self.assertEqual(RUN.verify(self.out / 'seed43'), [])
        with self.assertRaises(RUN.RunError):
            RUN.make_method('template', seed=43)


class ManifestVerification(unittest.TestCase):
    """verify() must catch a manifest that disagrees with the outputs, the recomputation or the checkout."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name) / 'base'
        run_model('planted', cls.base)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def tampered(self, name, change, **verify_args):
        target = Path(self.tmp.name) / name
        shutil.copytree(self.base, target)
        manifest = json.loads((target / 'RUN_MANIFEST.json').read_text())
        change(manifest, target)
        (target / 'RUN_MANIFEST.json').write_text(json.dumps(manifest))
        return RUN.verify(target, **verify_args)

    def test_untouched_copy_verifies(self):
        self.assertEqual(self.tampered('same', lambda m, d: None), [])

    def test_each_inconsistency_is_detected(self):
        cases = {
            'artifact_set': (lambda m, d: m['artifacts'].pop('FOLLOWUP.json'), 'manifest_artifact_set'),
            'artifact_hash': (lambda m, d: m['artifacts'].update({'CRITIC_REPORT_2.json': '0' * 64}),
                              'artifact_hash:CRITIC_REPORT_2.json'),
            'extra_file': (lambda m, d: (d / 'EXTRA.json').write_text('{}'), 'saved_artifact_set'),
            'stages': (lambda m, d: m['stages'].update(revision='abstained'),
                       'manifest_stages_differ_from_recomputation'),
            'approvals': (lambda m, d: m.update(approvals_sha256='0' * 64), 'manifest_approvals_digest'),
            'source': (lambda m, d: m['source_snapshot'].update(commit='0' * 40),
                       'verified_on_different_source_than_run'),
            'method': (lambda m, d: m['method'].update(version='another-revision'), 'manifest_method'),
            'config': (lambda m, d: m['model_configuration'].update(temperature=0.1),
                       'manifest_model_configuration_differs_from_trace'),
            'inference': (lambda m, d: m['model_inference'].update(status='skipped_no_actionable_findings'),
                          'manifest_model_inference_status'),
            'safety': (lambda m, d: m.update(safety_claim_verified=True), 'manifest_safety_claim_verified'),
            'interpretation': (lambda m, d: m.update(interpretation='A general effectiveness estimate.'),
                               'manifest_interpretation'),
            'extra_key': (lambda m, d: m.update(note='added later'), 'manifest_fields'),
        }
        for name, (change, expected) in cases.items():
            self.assertIn(expected, self.tampered(name, change), name)

    def test_other_source_can_be_allowed_explicitly(self):
        change = lambda m, d: m['source_snapshot'].update(commit='0' * 40)
        self.assertEqual(self.tampered('other-source', change, allow_other_source=True), [])


if __name__ == '__main__':
    unittest.main()

"""Regressions for the review of the integrated chain. CPU only, no model call.

    python3 -m unittest integration.tests.test_revision_r1v3_regressions -v

Covers: output collisions and input overlaps refused before any request; invalid Revision outcomes counted as
failures even when the completion itself succeeded; empty or incomplete approval forms never reaching Revision or a
completed status; and the fresh Drafter report passed through the verify and followup commands.
"""
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from drafter.tests.test_revision_r1v3 import good_reply
from integration import framework as F
from integration import revision_r1v3 as RUN
from integration.tests.test_framework import Base, drafter_completion, discovery
from integration.tests.test_revision_r1v3_chain import CONFIG, approve
from integration.tests.test_revision_r1v3_production import URL, chat, model_first_report
from drafter.tests.test_generation import reply as completion_reply


class Fixture(Base):
    @classmethod
    def setUpClass(cls):
        cls.first = model_first_report()
        cls.blank = RUN.prepare_approvals('planted', cls.first, require_model_review=True)
        cls.approvals = approve(cls.blank)

    def chain(self, run_root, critic_replies=(), revision=None, **kwargs):
        args = dict(prompt='remediation-v2', seeds=[42], model_config=CONFIG, authorized=True,
                    first_critic_report=self.first, approvals=self.approvals, require_model_review=True)
        args.update(kwargs)
        case = args.pop('case', 'planted')
        with patch('drafter.llm.LocalModelClient') as client_class, patch(URL, side_effect=list(critic_replies)) as url:
            client = client_class.return_value
            client.discover_models.return_value = discovery()
            client.complete.return_value = completion_reply(revision or good_reply())
            try:
                return RUN.run_chain(case, run_root, **args)
            finally:
                self.calls = (client.complete.call_count, url.call_count)


class Collisions(Fixture):
    def test_an_existing_seed_output_is_refused_before_the_first_critic_runs(self):
        (self.root / 'planted/qwen-v2-seed43').mkdir(parents=True)
        with self.assertRaises(RUN.RunError):
            self.chain(self.root, [chat()], seeds=[42, 43], first_critic_report=None, approvals=None,
                       base_url='http://127.0.0.1:8000/v1')
        self.assertEqual(self.calls, (0, 0))
        self.assertFalse((self.root / 'planted/first').exists())

    def test_an_existing_first_critic_output_or_summary_is_refused_before_any_request(self):
        (self.root / 'a/planted/first').mkdir(parents=True)
        (self.root / 'a/planted/first/CRITIC_REPORT_1.json').write_text('{}')
        with self.assertRaises(RUN.RunError):
            self.chain(self.root / 'a', [chat()], first_critic_report=None, approvals=None,
                       base_url='http://127.0.0.1:8000/v1')
        (self.root / 'b/planted').mkdir(parents=True)
        (self.root / 'b/planted/CHAIN_SUMMARY_qwen-v2.json').write_text('{}')
        with self.assertRaises(RUN.RunError):
            self.chain(self.root / 'b')
        self.assertEqual(self.calls, (0, 0))

    def test_inputs_and_outputs_may_not_overlap(self):
        original = self.root / 'original'
        report = original / 'planted/first/CRITIC_REPORT_1.json'
        for run_root in (original / 'new', self.root):  # inside the input run, or containing it
            with self.assertRaises(RUN.RunError):
                self.chain(run_root, protected_paths=RUN._input_run_roots(report))
        self.assertEqual(self.calls, (0, 0))

    def test_the_framework_refuses_a_used_run_root_or_overlapping_inputs_before_the_drafter(self):
        used = self.root / 'used'
        used.mkdir()
        (used / 'anything').write_text('x')
        with self.assertRaises(F.FrameworkError):
            self.framework(used, [], case='genuine', drafter='generate', drafter_model_config=CONFIG)
        sealed = self.root / 'fresh' / 'checker-execution'
        with self.assertRaises(F.FrameworkError):
            self.framework(self.root / 'fresh', [], case='genuine', drafter='generate', drafter_model_config=CONFIG,
                           checker='replay', checker_execution=sealed, protected_paths=[sealed])
        with self.assertRaises(F.FrameworkError):  # a saved approval cannot be reused for a new draft
            self.framework(self.root / 'new', [], case='genuine', drafter='generate', drafter_model_config=CONFIG,
                           approvals=[])
        self.assertEqual(self.calls, {'revision': 0, 'drafter': 0, 'critic': 0})


    def test_a_report_inside_an_earlier_framework_run_protects_that_whole_run(self):
        earlier = self.root / 'earlier'
        (earlier / 'drafter').mkdir(parents=True)
        (earlier / 'FRAMEWORK_MANIFEST.awaiting_decision.json').write_text('{}')
        report = earlier / 'drafter/DRAFTER_GENERATION_REPORT.json'
        report.write_text('{}')
        self.assertEqual(RUN._input_run_roots(report), [earlier.resolve()])
        first = earlier / 'task8b/planted/first/CRITIC_REPORT_1.json'
        first.parent.mkdir(parents=True)
        first.write_text('{}')
        self.assertEqual(RUN._input_run_roots(first), [earlier.resolve()])

    def test_a_run_root_that_contains_the_repository_is_refused(self):
        with self.assertRaises(RUN.RunError):
            self.chain(F.ROOT.parent)
        with self.assertRaises(F.FrameworkError):
            self.framework(F.ROOT.parent, [])
        self.assertEqual(self.calls, {'revision': 0, 'drafter': 0, 'critic': 0})

    def test_the_framework_checks_every_model_configuration_before_the_drafter(self):
        bad = self.root / 'bad.json'
        bad.write_text('{}')
        other = self.root / 'other.json'
        other.write_text(json.dumps({**json.loads(Path(CONFIG).read_text()), 'model_id': 'some/other-model'}))
        for kwargs in ({'revision_model_config': bad}, {'drafter_model_config': bad},
                       {'drafter_model_config': other}, {'revision_model_config': other},
                       {'drafter_model_config': None}):
            args = dict(case='genuine', drafter='generate', drafter_model_config=CONFIG)
            args.update(kwargs)
            with self.assertRaises(F.FrameworkError):
                self.framework(self.root / ('run' + str(len(str(kwargs)))), [], **args)
            self.assertEqual(self.calls, {'revision': 0, 'drafter': 0, 'critic': 0})
        with self.assertRaises(F.FrameworkError):  # the planted case is refused before any stage runs
            self.framework(self.root / 'planted', [], drafter='file', drafter_generation_report=bad)


class InvalidOutcomes(Fixture):
    def test_a_completed_call_with_an_invalid_reply_is_a_failure(self):
        summary = self.chain(self.root, revision={'edits': 'not a list'})
        [row] = summary['runs']
        self.assertEqual(row['model_inference']['status'], 'completed')  # the completion itself was fine
        self.assertEqual((row['revision'], row['revision_outcome']), ('invalid_malformed', 'invalid_or_missing'))
        self.assertEqual((summary['status'], summary['failed_seeds']), ('completed_with_failures', [42]))

    def test_an_abstention_is_a_valid_outcome_not_a_failure(self):
        decline = {'edits': [], 'declined': [{'criticism_id': 'CRIT-001', 'reason': 'insufficient_evidence',
                                              'note': 'A scripted decline.'}]}
        summary = self.chain(self.root, revision=decline)
        [row] = summary['runs']
        self.assertEqual((row['revision'], row['revision_outcome'], summary['status']),
                         ('abstained', 'valid', 'completed'))


class ApprovalGate(Fixture):
    def test_an_empty_form_keeps_the_run_at_the_gate(self):
        self.assertTrue(self.blank)
        summary = self.chain(self.root, approvals=[])
        self.assertEqual((summary['status'], summary['pending_findings']),
                         ('awaiting_human_decision', [row['criticism_id'] for row in self.blank]))
        self.assertEqual(self.calls, (0, 0))
        self.assertFalse((self.root / 'planted/qwen-v2-seed42').exists())
        self.assertFalse((self.root / 'planted/CHAIN_SUMMARY_qwen-v2.json').exists())

    def test_incomplete_or_mis_bound_forms_are_refused(self):
        for broken in ([{**self.approvals[0], 'decision': ''}], [{**self.approvals[0], 'approver': ' '}],
                       [{**self.approvals[0], 'attestation': 'ok'}], self.blank,
                       [{**self.approvals[0], 'critic_report_sha256': '0' * 64}],
                       [{k: v for k, v in self.approvals[0].items() if k != 'approved_on'}]):
            with self.assertRaises(RUN.RunError):
                self.chain(self.root, approvals=broken)
        self.assertEqual(self.calls, (0, 0))

    def test_the_cli_exits_3_for_an_empty_form(self):
        report, form = self.root / 'in/planted/first/CRITIC_REPORT_1.json', self.root / 'in/planted/first/APPROVALS.json'
        report.parent.mkdir(parents=True)
        report.write_text(json.dumps(self.first))
        form.write_text('[]')
        with patch('drafter.llm.LocalModelClient') as client_class, patch(URL) as url, redirect_stdout(io.StringIO()):
            code = RUN.main(['run-chain', '--case', 'planted', '--run-root', str(self.root / 'out'),
                             '--revision-prompt', 'remediation-v2', '--seeds', '42', '--model-config', str(CONFIG),
                             '--first-critic-report', str(report), '--approvals', str(form),
                             '--authorize-model-execution'])
        self.assertEqual((code, client_class.return_value.complete.call_count, url.call_count), (3, 0, 0))


class PreInferenceChecksAndStops(Fixture):
    def run_now(self, run_root, **kwargs):
        return self.chain(run_root, [chat()], first_critic_report=None, approvals=None,
                          base_url='http://127.0.0.1:8000/v1', **kwargs)

    def test_a_missing_invalid_or_mismatched_model_config_spends_no_critic_request(self):
        bad = self.root / 'bad.json'
        bad.write_text('{"not": "a model configuration"}')
        other = self.root / 'other.json'
        other.write_text(json.dumps({**json.loads(Path(CONFIG).read_text()), 'model_id': 'some/other-model'}))
        for config in (None, bad, other):
            with self.assertRaises(RUN.RunError):
                self.run_now(self.root / str(id(config)), model_config=config)
            self.assertEqual(self.calls, (0, 0))

    def test_an_unreproducible_second_critic_configuration_stops_before_any_revision(self):
        with patch.object(RUN, 'critic_llm_from_settings', side_effect=RUN.RunError('settings')):
            with self.assertRaises(RUN.RunError):
                self.chain(self.root)
        self.assertEqual(self.calls, (0, 0))
        self.assertFalse((self.root / 'planted/qwen-v2-seed42').exists())

    def test_an_integrity_stop_still_records_the_requests_already_sent(self):
        with patch.object(RUN, 'verify', return_value=['scripted_integrity_failure']):
            with self.assertRaises(RUN.RunError):
                self.chain(self.root, seeds=[42, 43])
        self.assertEqual(self.calls, (1, 0))  # stopped after the first seed's one Revision call
        summary = json.loads((self.root / 'planted/CHAIN_SUMMARY_qwen-v2.json').read_text())
        self.assertEqual((summary['status'], summary['stopped_at_seed'], summary['not_run_seeds'],
                          summary['failed_seeds']), ('stopped', 42, [43], [42]))
        self.assertIn('scripted_integrity_failure', summary['stop_reason'])

    def test_the_framework_records_its_stages_when_the_chain_stops(self):
        with patch.object(RUN, 'verify', return_value=['scripted_integrity_failure']):
            with self.assertRaises(RUN.RunError):
                self.framework(self.root / 'run', [chat()], case='genuine', drafter='generate',
                               drafter_model_config=CONFIG)
        manifest = json.loads((self.root / 'run/FRAMEWORK_MANIFEST.stopped.json').read_text())
        self.assertEqual(manifest['final_status'], 'stopped')
        self.assertTrue(manifest['stages']['drafter']['model_inference_this_run'])  # the spent Drafter call


class FreshDrafterReproducibility(Fixture):
    def test_verify_and_followup_take_the_drafter_report(self):
        # a genuine run on a fresh Drafter report: verify fails without it and passes with it
        with patch('drafter.r1v3_generation.LocalModelClient') as drafter:
            drafter.return_value.discover_models.return_value = discovery()
            drafter.return_value.complete.return_value = drafter_completion()
            record, fresh = F.drafter_stage(F.ROOT, 'generate', self.root / 'framework', case='genuine',
                                            protocol='development', model_config=CONFIG, authorized=True)
        self.assertEqual(record['status'], 'accepted')
        summary = self.chain(self.root / 'chain', [chat()], case='genuine', first_critic_report=None,
                             approvals=None, base_url='http://127.0.0.1:8000/v1', generation_report=fresh)
        out = summary['runs'][0]['out_dir']
        with redirect_stdout(io.StringIO()):
            self.assertEqual(RUN.main(['verify', '--out-dir', out]), 1)
            self.assertEqual(RUN.main(['verify', '--out-dir', out, '--drafter-generation-report',
                                       record['generation_report']]), 0)
        # followup: a planted run on the saved Drafter run accepts the saved report and refuses another one
        planted = self.chain(self.root / 'planted', [chat()])
        run_dir = planted['runs'][0]['out_dir']
        second = Path(run_dir) / 'model-second/CRITIC_REPORT_2_MODEL.json'
        with redirect_stdout(io.StringIO()):
            self.assertEqual(RUN.main(['followup', '--run-dir', run_dir, '--second-critic-report', str(second),
                                       '--out', str(self.root / 'f1.json'), '--require-model-review',
                                       '--drafter-generation-report', str(F.ROOT / RUN.RUN)]), 0)
        with self.assertRaises(RUN.RunError), redirect_stdout(io.StringIO()):
            RUN.main(['followup', '--run-dir', run_dir, '--second-critic-report', str(second),
                      '--out', str(self.root / 'f2.json'), '--require-model-review',
                      '--drafter-generation-report', record['generation_report']])


if __name__ == '__main__':
    unittest.main()

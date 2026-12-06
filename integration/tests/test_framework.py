"""The full-framework entry point (integration.framework). CPU only, no model call.

    python3 -m unittest integration.tests.test_framework -v

Model endpoints are patched with scripted chat completions so the production Critic client and checks run. The
fresh-Drafter test replays the saved genuine Task 8A plan as a scripted reply. Scripted replies are test inputs,
never results.
"""
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from drafter.llm import CompletionResult, ModelDiscoveryResult
from drafter.tests.test_generation import reply as revision_completion
from drafter.tests.test_revision_r1v3 import good_reply
from integration import framework as F
from integration import revision_r1v3 as RUN
from integration.tests.test_revision_r1v3_chain import CONFIG, approve
from integration.tests.test_revision_r1v3_production import MODEL, URL, chat

SAVED = json.loads((F.ROOT / RUN.RUN).read_text())


def drafter_completion():
    """The saved genuine Task 8A plan, returned as a scripted reply to a fresh Drafter request."""
    plan = SAVED['trace']['completion']['parsed_json']
    text = json.dumps(plan, separators=(',', ':'), sort_keys=True)
    raw = {'model': MODEL, 'choices': [{'message': {'role': 'assistant', 'content': text}, 'finish_reason': 'stop'}]}
    return CompletionResult(status='ok', text=text, parsed_json=plan, raw_response=raw, finish_reason='stop',
                            effective_model_id=MODEL, request_sha256='1' * 64,
                            response_sha256=hashlib.sha256(json.dumps(raw).encode()).hexdigest())


def discovery():
    return ModelDiscoveryResult(status='ok', model_ids=(MODEL,), configured_model_available=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def framework(self, run_root, critic_replies, revision_reply=None, *, cli_args=None, **kwargs):
        args = dict(case='planted', critic_base_url='http://127.0.0.1:8000/v1', revision_prompt='remediation-v2',
                    seeds=[42], revision_model_config=CONFIG, authorized=True)
        args.update(kwargs)
        with patch('drafter.llm.LocalModelClient') as revision, patch('drafter.r1v3_generation.LocalModelClient') as \
                drafter, patch(URL, side_effect=critic_replies) as url:
            for client, reply in ((revision, revision_completion(revision_reply or good_reply())),
                                  (drafter, drafter_completion())):
                client.return_value.discover_models.return_value = discovery()
                client.return_value.complete.return_value = reply
            try:
                if cli_args is not None:
                    with redirect_stdout(io.StringIO()):
                        return F.main(cli_args)
                return F.run(run_root, **args)
            finally:
                self.calls = {'revision': revision.return_value.complete.call_count,
                              'drafter': drafter.return_value.complete.call_count, 'critic': url.call_count}


class Upstream(Base):
    def test_upstream_stages_rebuild_or_reuse_their_validated_outputs(self):
        requirements = F.requirements_stage(F.ROOT)
        self.assertEqual((requirements['status'], requirements['requirement_id']), ('rebuilt_and_matched', 'R1'))
        retrieval = F.retrieval_stage(F.ROOT, 'reuse', self.root)
        self.assertEqual((retrieval['status'], retrieval['admitted_to_drafter_request']),
                         ('reused_validated_saved_record', False))
        checker = F.checker_stage(F.ROOT, 'reuse', self.root)
        self.assertEqual((checker['status'], checker['admission']),
                         ('reused_frozen_assessment_bound_to_committed_checker', 'not_admitted'))
        record, report = F.drafter_stage(F.ROOT, 'saved', self.root, case='planted', protocol='condition-b')
        self.assertEqual((record['status'], report), ('accepted_genuine_saved_run', None))

    def test_unsafe_or_incomplete_requests_are_refused_before_any_model_call(self):
        with self.assertRaises(F.FrameworkError):  # planted defect is bound to the saved Task 8A argument
            F.drafter_stage(F.ROOT, 'generate', self.root, case='planted', protocol='development',
                            model_config=CONFIG, authorized=True)
        with self.assertRaises(F.FrameworkError):
            F.drafter_stage(F.ROOT, 'file', self.root, case='genuine', protocol='condition-b', generation_report='x')
        with self.assertRaises(F.FrameworkError):
            F.drafter_stage(F.ROOT, 'generate', self.root, case='genuine', protocol='development',
                            model_config=CONFIG, authorized=False)
        with self.assertRaises(F.FrameworkError):
            F.retrieval_stage(F.ROOT, 'run', self.root)
        index = self.root / 'index.sqlite'
        index.write_bytes(b'not the pinned index')
        with self.assertRaises(F.FrameworkError):
            F.retrieval_stage(F.ROOT, 'run', self.root, index=index, index_sha256='0' * 64, requests=index)
        with self.assertRaises(F.FrameworkError):
            F.checker_stage(F.ROOT, 'replay', self.root)
        sealed = self.root / 'execution'
        sealed.mkdir()
        (sealed / 'PREDICTION_SEAL.json').write_text('{}')
        with self.assertRaises(F.FrameworkError):  # not the sealed execution the assessment was made from
            F.checker_stage(F.ROOT, 'replay', self.root, execution=sealed)
        with self.assertRaises(F.FrameworkError):
            F.run(F.ROOT / 'inside', case='genuine', revision_prompt='remediation-v2', seeds=[42],
                  revision_model_config=CONFIG)
        with self.assertRaises(F.FrameworkError):
            F.run(self.root / 'r', case='genuine', revision_prompt='remediation-v2', seeds=[42],
                  revision_model_config=CONFIG, drafter='generate', first_critic_report={})


class FullRun(Base):
    def test_planted_run_stops_for_a_human_decision_then_runs_to_the_second_critic(self):
        first_root, second_root = self.root / 'phase1', self.root / 'phase2'
        common = ['--case', 'planted', '--revision-prompt', 'remediation-v2', '--seeds', '42',
                  '--revision-model-config', str(CONFIG), '--authorize-model-execution']
        first_args = ['run', '--run-root', str(first_root), *common, '--critic-base-url', 'http://127.0.0.1:8000/v1']
        self.assertEqual(self.framework(first_root, [chat()], cli_args=first_args), 3)
        self.assertEqual(self.calls, {'revision': 0, 'drafter': 0, 'critic': 1})
        self.assertTrue((first_root / 'FRAMEWORK_MANIFEST.awaiting_decision.json').exists())
        report_path = first_root / 'task8b/planted/first/CRITIC_REPORT_1.json'
        blank = json.loads((first_root / 'task8b/planted/first/APPROVALS.blank.json').read_text())
        first = json.loads(report_path.read_text())
        with self.assertRaises(F.FrameworkError):  # the resumed run may not write into the run it reads from
            self.framework(first_root / 'again', [], first_critic_report=first, approvals=approve(blank),
                           critic_base_url=None, protected_paths=RUN._input_run_roots(report_path))
        approvals_path = report_path.with_name('APPROVALS.json')
        approvals_path.write_text(json.dumps(approve(blank)))
        resume_args = ['run', '--run-root', str(second_root), *common, '--first-critic-report', str(report_path),
                       '--approvals', str(approvals_path)]
        self.assertEqual(self.framework(second_root, [chat()], cli_args=resume_args), 0)
        done = json.loads((second_root / 'FRAMEWORK_MANIFEST.json').read_text())
        self.assertEqual(self.calls, {'revision': 1, 'drafter': 0, 'critic': 1})
        self.assertEqual(done['final_status'], 'completed')
        [row] = done['chain']['runs']
        self.assertEqual((row['revision'], row['second_critic']), ('revised', 'completed'))
        saved = json.loads((second_root / 'FRAMEWORK_MANIFEST.json').read_text())
        self.assertEqual(sorted(saved['stages']), ['checker', 'drafter', 'requirements', 'retrieval'])
        self.assertEqual((saved['safety_claim_verified'], saved['human_gates']['physical_evidence_admission']),
                         (False, 'not_admitted'))

    def test_genuine_run_with_a_fresh_drafter_generation(self):
        done = self.framework(self.root / 'fresh', [chat()], case='genuine', drafter='generate',
                              drafter_model_config=CONFIG)
        self.assertEqual(self.calls, {'revision': 0, 'drafter': 1, 'critic': 1})
        self.assertEqual(done['stages']['drafter']['status'], 'accepted')
        self.assertTrue(done['stages']['drafter']['model_inference_this_run'])
        self.assertEqual(done['final_status'], 'completed')
        [row] = done['chain']['runs']
        self.assertEqual(row['revision'], 'skipped_no_actionable_findings')  # no actionable finding: Revision and second Critic skipped
        self.assertEqual(row['second_critic'], 'not_applicable')
        self.assertEqual(done['chain']['drafter_generation_report_sha256'],
                         done['stages']['drafter']['generation_report_sha256'])
        self.assertEqual(RUN.verify(Path(row['out_dir']), generation_report=json.loads(
            Path(done['stages']['drafter']['generation_report']).read_text())), [])


if __name__ == '__main__':
    unittest.main()

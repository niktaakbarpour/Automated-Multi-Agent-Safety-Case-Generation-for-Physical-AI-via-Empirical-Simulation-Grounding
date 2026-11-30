from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from critic.llm import OpenAICompatibleLLM
from drafter.llm import CompletionResult, ModelDiscoveryResult
from drafter.revision import r1v3 as revision
from evaluation.r1_v4.provenance import digest
from integration import evaluate_critic_r1v3 as evaluation
from integration import revision_r1v3 as runner
from integration.orchestrator import _source_snapshot


class CriticEvaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name) / 'runs'
        cls.root.mkdir()
        cls.commit, tree = subprocess.check_output(
            ['git', 'log', '-1', '--format=%H %T'], cwd=runner.ROOT, text=True,
        ).split()
        (cls.root / 'SOURCE_COMMIT_AND_TREE.txt').write_text(f'{cls.commit} {tree}\n')
        cls.config = runner.ROOT / runner.FIXTURE.with_name('QWEN3_32B_REVISION_MODEL_CONFIG.json')
        request, report, argument = runner.load_inputs()
        cls.objects = request['requirement_configuration']['protected_objects']
        cls.first = {}
        for case in ('genuine', 'planted'):
            first = runner.first_critic_request(case, request, report, argument)
            cls.first[case] = first
            folder = cls.root / case / 'first'
            folder.mkdir(parents=True)
            cls.save(folder / 'CRITIC_REQUEST_1.json', first)
            reviewed = cls.model_report(first)
            cls.save(folder / 'CRITIC_REPORT_1.json', reviewed)
            approvals = runner.prepare_approvals(case, reviewed, require_model_review=True)
            for row in approvals:
                row.update(decision='approved', approver='CPU test fixture', approved_on='2026-11-29',
                           attestation=revision.APPROVAL_ATTESTATION)
            cls.save(folder / 'APPROVALS.json', approvals)
            destination = cls.root / case / ('qwen-r1' if case == 'genuine' else 'qwen-seed43')
            product = revision.build_request(first, reviewed, revision_id=case + '-revision-1', approvals=approvals)
            reply = revision.TemplateMethod().propose(revision.permitted_information(product))['reply']
            snapshot = {**_source_snapshot(runner.ROOT), 'working_tree_dirty': False,
                        'changed_file_count': 0, 'working_tree_changes_sha256': digest({})}
            with patch('integration.orchestrator._source_snapshot', return_value=snapshot), \
                    patch('drafter.llm.LocalModelClient.discover_models', return_value=ModelDiscoveryResult(
                        status='ok', configured_model_available=True)), \
                    patch('drafter.llm.LocalModelClient.complete', return_value=CompletionResult(
                        status='ok', text=json.dumps(reply), parsed_json=reply)):
                runner.run(case, 'model', destination, model_config=cls.config, authorized=True,
                           seed=42 if case == 'genuine' else 43, first_critic_report=reviewed,
                           approvals=approvals, require_model_review=True)
            second_path = destination / 'CRITIC_REQUEST_2.json'
            if second_path.exists():
                second_report = cls.model_report(evaluation.read(second_path))
                output = destination / 'model-second'
                output.mkdir()
                cls.save(output / 'CRITIC_REPORT_2_MODEL.json', second_report)
                cls.save(output / 'FOLLOWUP_MODEL.json', runner.confirmed_second_critic_followup(
                    destination, second_report, require_model_review=True))
        cls.packet = evaluation.collect(cls.root, cls.commit)
        cls.temp = Path(temp.name)

    @staticmethod
    def save(path, value):
        path.write_text(json.dumps(value), encoding='utf-8')

    @classmethod
    def model_report(cls, request, finish='stop'):
        model = 'Qwen/Qwen3-32B'
        backend = OpenAICompatibleLLM(
            base_url='http://127.0.0.1:8000/v1', model=model, api_key='fixture',
            extra_body={'response_format': {'type': 'json_object'},
                        'chat_template_kwargs': {'enable_thinking': False}},
        )
        reply = {'model': model, 'choices': [{'finish_reason': finish, 'message': {'content': '{"findings":[]}'}}]}
        with patch('critic.llm.urllib.request.urlopen', return_value=BytesIO(json.dumps(reply).encode())):
            from critic.r1v3 import review
            return review(request, backend)

    def test_packet_separates_cases_and_keeps_zero_finding_reports(self):
        packet = self.packet
        self.assertEqual([r['item_id'] for r in packet['reports']], ['genuine/first', 'planted/first',
                                                                      'planted/qwen-seed43'])
        self.assertEqual(packet['reports'][0]['criticisms'], [])
        self.assertEqual(packet['reports'][1]['criticisms'][0]['target_statement'], runner.PLANTED['after'])
        self.assertEqual(packet['reports'][0]['critic_outcomes']['accepted_execution_outcome'],
                         'insufficient_information')
        self.assertEqual(packet['first_passes']['planted']['missing_planned_revision_seeds'], [42, 44])
        self.assertEqual(packet['revision_runs'][0]['model_second']['status'], 'not_applicable')
        self.assertTrue(packet['revision_runs'][1]['model_followup']['scope_and_evidence_preserved'])

    def test_summary_records_judgments_and_preserves_unanswered_items(self):
        form = evaluation.blank_review(self.packet)
        form['reviewer'] = 'Test reviewer'
        finding, = form['reports'][1]['findings']
        finding.update(finding_valid='yes', evidence_correct='not_applicable', target_correct='yes',
                       scope_correct='yes', unsupported_objection='no', actionable='yes',
                       notes='The milk goal claims guaranteed safety without admitted evidence.')
        form['reports'][1].update(missed_defects=0, appropriate_abstention='yes')
        summary = evaluation.summarize(self.packet, form)
        self.assertEqual(summary['reports'][1]['finding_counts']['actionable'], {'yes': 1})
        self.assertEqual(summary['reports'][1]['pending_answers'], 0)
        self.assertEqual(summary['reports'][1]['findings'][0]['notes'], finding['notes'])
        self.assertEqual(summary['reports'][1]['findings'][0]['node_id'], 'milk_1:G1')
        self.assertEqual(summary['reports'][0]['pending_answers'], 2)
        self.assertEqual(summary['review_sha256'], digest(form))
        form['reports'][1]['report_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'report identity'):
            evaluation.summarize(self.packet, form)

    def test_incomplete_report_has_no_human_finding_candidates(self):
        path = self.temp / 'truncated.json'
        first = self.first['planted']
        self.save(path, self.model_report(first, finish='length'))
        report, receipt = evaluation.observe_report(first, path)
        self.assertIsNone(report)
        self.assertEqual(receipt['status'], 'completed_llm_failed')

    def test_rejects_tampered_followup(self):
        original = evaluation.read(self.root / 'planted/qwen-seed43/model-second/FOLLOWUP_MODEL.json')
        altered = {**original, 'scope_and_evidence_preserved': False}
        followup = self.root / 'planted/qwen-seed43/model-second/FOLLOWUP_MODEL.json'
        self.save(followup, altered)
        self.addCleanup(self.save, followup, original)
        with self.assertRaisesRegex(ValueError, 'follow-up differs'):
            evaluation.collect(self.root, self.commit)

    def test_rejects_changed_packet_before_scoring(self):
        packet = deepcopy(self.packet)
        form = evaluation.blank_review(packet)
        form['reviewer'] = 'Test reviewer'
        packet['first_passes']['genuine']['status'] = 'missing'
        with self.assertRaisesRegex(ValueError, 'packet digest'):
            evaluation.summarize(packet, form)

    def test_rejects_unpinned_critic_settings(self):
        saved = evaluation.read(self.root / 'genuine/first/CRITIC_REPORT_1.json')
        saved['llm']['settings']['temperature'] = 0.9
        pinned = evaluation.execution_file(self.commit, evaluation.REVISION_CONFIG)
        with self.assertRaisesRegex(ValueError, 'settings differ'):
            evaluation.critic_settings(saved, pinned)

    def test_rejects_inconsistent_clean_checkout_receipt(self):
        folder = self.root / 'genuine/qwen-r1'
        manifest_path = folder / 'RUN_MANIFEST.json'
        original = manifest_path.read_bytes()
        self.addCleanup(manifest_path.write_bytes, original)
        manifest = evaluation.read(manifest_path)
        manifest['source_snapshot']['changed_file_count'] = 1
        self.save(manifest_path, manifest)
        with self.assertRaisesRegex(ValueError, 'clean, recorded execution checkout'):
            evaluation.read_run(folder, 'genuine', self.commit, 'model')

    def test_cli_prepares_and_summarizes_the_saved_artifacts(self):
        args = ['--run-root', str(self.root), '--execution-commit', self.commit]
        output = self.temp / 'cli'
        self.assertEqual(evaluation.main(['prepare', *args, '--out-dir', str(output)]), 0)
        form = evaluation.read(output / 'REVIEW_FORM.blank.json')
        self.assertEqual(form['packet_sha256'], digest(self.packet))
        form['reviewer'] = 'Test reviewer'
        review = output / 'REVIEW_FORM.completed.json'
        self.save(review, form)
        summary = output / 'REVIEW_SUMMARY.json'
        self.assertEqual(evaluation.main(['summarize', *args, '--review', str(review),
                                          '--out', str(summary)]), 0)
        result = evaluation.read(summary)
        self.assertEqual(result['completed_critic_reports'], 3)
        self.assertEqual(result['pending_human_answers'], 12)


if __name__ == '__main__':
    unittest.main()

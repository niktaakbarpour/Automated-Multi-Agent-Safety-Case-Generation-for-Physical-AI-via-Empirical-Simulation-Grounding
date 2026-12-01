"""The Task 8B chain on the production validation path (require_model_review=True). CPU only, no model call.

    python3 -m unittest integration.tests.test_revision_r1v3_production -v

The Critic's HTTP call and the Revision client are patched to return scripted chat completions, so the real
OpenAI-compatible Critic client, its response checks, the saved-report checks and the follow-up all run as they
would on Hestia. Scripted replies are test inputs, never results.
"""
from io import BytesIO
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

from drafter.llm import ModelDiscoveryResult
from drafter.revision import r1v3 as RV
from drafter.tests.test_generation import reply as completion_reply
from drafter.tests.test_revision_r1v3 import good_reply
from evaluation.r1_v4.provenance import canonical, digest
from integration import revision_r1v3 as RUN
from integration.tests.test_revision_r1v3_chain import CONFIG, approve

MODEL = 'Qwen/Qwen3-32B'
URL = 'critic.llm.urllib.request.urlopen'


def chat(content='{"findings": []}', finish='stop', model=MODEL):
    """One OpenAI-compatible chat completion as the Critic client reads it."""
    return BytesIO(canonical({'id': 'scripted', 'model': model, 'usage': {},
                              'choices': [{'finish_reason': finish, 'message': {'content': content}}]}))


def http_error():
    """Raised by the patched urlopen in place of a reply."""
    return urllib.error.HTTPError('http://127.0.0.1:8000/v1/chat/completions', 500, 'server error', {},
                                  BytesIO(b'scripted failure'))


def model_first_report(case='planted'):
    """A completed model-backed first Critic report, made with the real client and a scripted HTTP reply."""
    request, report, argument = RUN.load_inputs()
    first_request = RUN.first_critic_request(case, request, report, argument)
    with patch(URL, return_value=chat()) as sent:
        first = RUN.critic(first_request, request['requirement_configuration']['protected_objects'],
                           RUN.new_critic_llm('http://127.0.0.1:8000/v1'))
    assert sent.call_count == 1 and first['review_status'] == 'completed', first['review_status']
    return first


class ProductionPath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = model_first_report()
        cls.approvals = approve(RUN.prepare_approvals('planted', cls.first, require_model_review=True))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def chain(self, critic_replies, seeds=(42, 43, 44), revision=None, **kwargs):
        with patch('drafter.llm.LocalModelClient') as client_class, patch(URL, side_effect=critic_replies) as url:
            client = client_class.return_value
            client.discover_models.return_value = ModelDiscoveryResult(
                status='ok', model_ids=(MODEL,), configured_model_available=True)
            client.complete.return_value = completion_reply(revision or good_reply())
            try:
                return RUN.run_chain('planted', self.root, prompt='remediation-v2', seeds=list(seeds),
                                     model_config=CONFIG, authorized=True, first_critic_report=self.first,
                                     approvals=self.approvals, require_model_review=True, **kwargs)
            finally:
                self.revision_calls, self.critic_calls = client.complete.call_count, url.call_count
                self.critic_requests = [json.loads(call.args[0].data) for call in url.call_args_list]

    def test_completed_failed_and_incomplete_second_critics_are_all_kept_and_reported(self):
        edit = good_reply()['edits'][0]
        finding = {'category': 'C09', 'object_id': 'milk_1', 'node_id': edit['node_id'],
                   'evidence_ids': [], 'explanation': 'The goal could say which evidence is missing.',
                   'suggested_action': 'Name the missing initial-support evidence.'}
        stale = {**finding, 'claim_quote': RUN.PLANTED['after']}
        current = {**finding, 'claim_quote': edit['statement']}
        summary = self.chain([http_error(), chat(finish='length'), chat(json.dumps({'findings': [stale, current]}))])
        self.assertEqual((self.revision_calls, self.critic_calls), (3, 3))  # one call each, no retry
        self.assertEqual(summary['status'], 'completed_with_failures')
        self.assertEqual(summary['failed_seeds'], [42, 43])
        self.assertEqual([row['revision'] for row in summary['runs']], ['revised'] * 3)
        self.assertEqual([row['second_critic'] for row in summary['runs']], ['failed', 'incomplete', 'completed'])
        self.assertEqual([row['second_critic_review_status'] for row in summary['runs']],
                         ['completed_llm_failed', 'completed_llm_failed', 'completed'])
        self.assertEqual(summary['runs'][2]['followup'], {'all_answered_findings_resolved': True,
                                                          'new_problem_flagged_by_second_critic': True,
                                                          'scope_and_evidence_preserved': True})
        for row, wire in zip(summary['runs'], self.critic_requests):
            out = Path(row['out_dir'])
            self.assertEqual(RUN.verify(out), [])  # the Revision run itself verifies on the production path
            report = RUN._load(out / 'model-second/CRITIC_REPORT_2_MODEL.json')
            request = RUN._load(out / 'CRITIC_REQUEST_2.json')
            self.assertEqual(report['llm']['request_sha256'], digest(request))
            self.assertEqual(report['llm']['settings'], self.first['llm']['settings'])
            self.assertEqual(report['llm']['input_sha256'], digest(wire['messages']))
            view = json.loads(wire['messages'][-1]['content'].split('Input JSON:\n', 1)[1])
            graph = next(graph for graph in view['graphs'] if graph['object_id'] == 'milk_1')
            goal = next(node for node in graph['nodes'] if node['id'] == edit['node_id'])
            self.assertEqual(goal['statement'], edit['statement'])
            failure = out / 'model-second/SECOND_CRITIC_FAILURE.json'
            self.assertEqual(failure.exists(), row['second_critic'] != 'completed')
            self.assertEqual((out / 'model-second/FOLLOWUP_MODEL.json').exists(), row['second_critic'] == 'completed')
        failed = RUN._load(Path(summary['runs'][0]['out_dir']) / 'model-second/SECOND_CRITIC_FAILURE.json')
        self.assertEqual((failed['status'], failed['retried'], failed['safety_claim_verified']), ('failed', False, False))
        self.assertIn('HTTP 500', failed['detail'])
        cut = RUN._load(Path(summary['runs'][1]['out_dir']) / 'model-second/CRITIC_REPORT_2_MODEL.json')
        self.assertEqual(cut['llm']['response']['finish_reason'], 'length')
        completed = RUN._load(Path(summary['runs'][2]['out_dir']) / 'model-second/CRITIC_REPORT_2_MODEL.json')
        [rejected] = completed['rejected_llm_findings']
        self.assertEqual(rejected['finding'], stale)
        self.assertIn('quotation does not match', rejected['reason'])
        [accepted] = completed['criticisms']
        self.assertEqual((accepted['category'], accepted['node_id']), ('C09', edit['node_id']))
        self.assertIn(current['claim_quote'], accepted['explanation'])
        self.assertTrue(accepted['human_review_required'])
        self.assertFalse(completed['safety_claim_verified'])
        saved = json.loads((self.root / 'planted/CHAIN_SUMMARY_qwen-v2.json').read_text())
        self.assertEqual(saved, summary)

    def test_a_second_critic_answering_as_another_model_is_rejected_not_used(self):
        summary = self.chain([chat(model='some/other-model')], seeds=(42,))
        [row] = summary['runs']
        self.assertEqual((row['second_critic'], summary['status']), ('failed', 'completed_with_failures'))
        self.assertIsNone(row['followup'])

    def test_a_failed_revision_call_is_reported_and_the_next_seed_still_runs(self):
        with patch('drafter.llm.LocalModelClient') as client_class, patch(URL, side_effect=[chat()]):
            client = client_class.return_value
            client.discover_models.return_value = ModelDiscoveryResult(
                status='ok', model_ids=(MODEL,), configured_model_available=True)
            client.complete.side_effect = [completion_reply('not json at all'), completion_reply(good_reply())]
            summary = RUN.run_chain('planted', self.root, prompt='remediation-v2', seeds=[42, 43],
                                    model_config=CONFIG, authorized=True, first_critic_report=self.first,
                                    approvals=self.approvals, require_model_review=True)
        self.assertEqual(client.complete.call_count, 2)
        self.assertNotEqual(summary['runs'][0]['revision'], 'revised')
        self.assertEqual(summary['runs'][0]['second_critic'], 'not_applicable')
        self.assertEqual((summary['runs'][1]['revision'], summary['runs'][1]['second_critic']), ('revised', 'completed'))

    def test_the_production_path_refuses_a_rule_only_first_report(self):
        request, report, argument = RUN.load_inputs()
        rule_only = RUN.critic(RUN.first_critic_request('planted', request, report, argument),
                               request['requirement_configuration']['protected_objects'])
        with self.assertRaises(RUN.RunError):
            RUN.run_chain('planted', self.root, prompt='remediation-v2', seeds=[42], model_config=CONFIG,
                          authorized=True, first_critic_report=rule_only, approvals=self.approvals,
                          require_model_review=True)


class ConditionBBindings(unittest.TestCase):
    """The pre-inference binding check against the frozen remediation package."""

    @classmethod
    def setUpClass(cls):
        cls.first = model_first_report()
        cls.approvals = approve(RUN.prepare_approvals('planted', cls.first, require_model_review=True))
        request, report, argument = RUN.load_inputs()
        cls.planned = RV.build_request(RUN.first_critic_request('planted', request, report, argument), cls.first,
                                       revision_id='planted-revision-1', approvals=cls.approvals)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.saved_request_path = self.root / 'REVISION_REQUEST.json'
        self.saved_request_path.write_bytes(canonical(self.planned) + b'\n')

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, package=None, clean=True, **kwargs):
        """The working tree here holds uncommitted changes, so the clean-checkout result is set explicitly."""
        args = dict(prompt_version=RV.REMEDIATION_PROMPT_VERSION, model_config=CONFIG, seeds=[42, 43, 44],
                    package=package, saved_request_path=self.saved_request_path)
        args.update(kwargs)
        planned = args.pop('planned_request', self.planned)
        with patch.object(RUN, 'checkout_status', return_value=('0' * 40, clean)):
            return RUN.condition_b_bindings(planned, self.first, self.approvals, **args)

    def consistent_package(self, name='package'):
        """A copy of the package re-bound to this CPU first report and approval, which the real package does not
        contain (the real ones are only on Hestia). Everything else is the frozen package as committed."""
        package = self.root / name
        shutil.copytree(RUN.ROOT / RUN.CONDITION_B_PACKAGE, package)
        registry = json.loads((package / 'REGISTRY.json').read_text())
        registry['approval_binding'].update(report_sha256=digest(self.first), approval_sha256=digest(self.approvals))
        import hashlib
        request_raw_sha256 = hashlib.sha256(self.saved_request_path.read_bytes()).hexdigest()
        for row in registry['condition_a']['saved_responses']:
            row['request_sha256'] = request_raw_sha256
        (package / 'REGISTRY.json').write_text(json.dumps(registry))
        readiness = json.loads((package / 'CPU_READINESS.json').read_text())
        info = RV.permitted_information(self.planned)
        readiness.update(permitted_information_sha256=digest(info), response_schema_sha256=digest(RV.reply_schema(info)))
        (package / 'CPU_READINESS.json').write_text(json.dumps(readiness))
        self.refresh_manifest(package)
        return package

    @staticmethod
    def refresh_manifest(package):
        import hashlib
        lines = []
        for line in (package / 'SHA256SUMS.txt').read_text().splitlines():
            if line.strip():
                name = line.split(None, 1)[1].strip()
                lines.append(hashlib.sha256((package / name).read_bytes()).hexdigest() + '  ' + name)
        (package / 'SHA256SUMS.txt').write_text('\n'.join(lines) + '\n')

    def issues(self, **kwargs):
        with self.assertRaises(RUN.RunError) as caught:
            self.check(**kwargs)
        return str(caught.exception).split(': ', 1)[1].split(', ')

    def test_the_committed_package_binds_everything_that_can_be_checked_without_hestia(self):
        # Only the three Hestia-only items differ for a CPU-made first report; prompt, package, schema shape,
        # messages, model configuration, seeds and the unchanged sources all pass.
        self.assertEqual(set(self.issues()) - {'permitted_information', 'response_schema'},
                         {'first_critic_report', 'approvals', 'approval_row', 'revision_request_file_sha256'})

    def test_a_consistent_package_passes_and_records_what_it_checked(self):
        check = self.check(package=self.consistent_package())
        self.assertEqual((check['status'], check['model_requests_sent']), ('pass', 0))
        self.assertEqual(check['prompt_sha256'], 'b8ac64fe067666e8c7549b79189e3bb729be315bb169a17c135d97d9906b07ae')
        self.assertEqual(check['second_critic_settings']['temperature'], 0.6)
        self.assertTrue(all(check['sources'][rel]['equal_to_pinned'] for rel in RUN.CONDITION_B_UNCHANGED_SOURCES))
        self.assertNotEqual(check['revision_request_raw_file_sha256'], check['revision_request_canonical_sha256'])
        self.assertEqual(check['revision_request_raw_file_sha256'],
                         check['revision_request_registry_raw_file_sha256'])
        self.assertEqual(check['revision_request_canonical_sha256'],
                         check['saved_revision_request_canonical_sha256'])
        self.assertTrue(check['revision_request_raw_file_matches_registry'])
        self.assertTrue(check['revision_request_canonical_matches_saved'])

    def test_wrong_registry_raw_file_hash_is_rejected(self):
        package = self.consistent_package()
        registry_path = package / 'REGISTRY.json'
        registry = json.loads(registry_path.read_text())
        for row in registry['condition_a']['saved_responses']:
            row['request_sha256'] = '0' * 64
        registry_path.write_text(json.dumps(registry))
        self.refresh_manifest(package)
        self.assertIn('revision_request_file_sha256', self.issues(package=package))

    def test_formatting_change_with_same_json_fails_raw_integrity_only(self):
        package = self.consistent_package()
        reformatted = json.dumps(self.planned, indent=2, ensure_ascii=False).encode() + b'\n'
        self.saved_request_path.write_bytes(reformatted)
        self.assertIn('revision_request_file_sha256', self.issues(package=package))
        self.assertNotIn('revision_request_canonical', self.issues(package=package))

    def test_modified_saved_semantics_fail_canonical_even_if_new_raw_hash_is_registered(self):
        package = self.consistent_package()
        changed = dict(self.planned)
        changed['revision_id'] = 'different-revision'
        changed_bytes = canonical(changed) + b'\n'
        self.saved_request_path.write_bytes(changed_bytes)
        registry_path = package / 'REGISTRY.json'
        registry = json.loads(registry_path.read_text())
        import hashlib
        raw_sha256 = hashlib.sha256(changed_bytes).hexdigest()
        for row in registry['condition_a']['saved_responses']:
            row['request_sha256'] = raw_sha256
        registry_path.write_text(json.dumps(registry))
        self.refresh_manifest(package)
        self.assertIn('revision_request_canonical', self.issues(package=package))
        self.assertNotIn('revision_request_file_sha256', self.issues(package=package))

    def test_modified_rebuilt_semantics_fail_canonical_equivalence(self):
        package = self.consistent_package()
        changed = dict(self.planned)
        changed['revision_id'] = 'different-revision'
        self.assertIn('revision_request_canonical', self.issues(package=package, planned_request=changed))

    def test_missing_or_malformed_saved_request_is_rejected(self):
        package = self.consistent_package()
        missing = self.root / 'missing-request.json'
        self.assertIn('revision_request_file_missing_or_invalid',
                      self.issues(package=package, saved_request_path=missing))
        malformed = self.root / 'malformed-request.json'
        malformed.write_text('{')
        self.assertIn('revision_request_file_missing_or_invalid',
                      self.issues(package=package, saved_request_path=malformed))

    def test_portable_preflight_checks_raw_file_and_canonical_request(self):
        from evaluation.m4_20261127.integration.task8b_revision_r1v3.preflight_v2.CPU_PREFLIGHT import \
            verify_saved_request_files

        package = self.consistent_package()
        registry = json.loads((package / 'REGISTRY.json').read_text())
        runs = self.root / 'runs'
        for seed in (42, 43, 44):
            seed_dir = runs / 'planted' / f'qwen-seed{seed}'
            seed_dir.mkdir(parents=True)
            (seed_dir / 'REVISION_REQUEST.json').write_bytes(self.saved_request_path.read_bytes())
        checks = verify_saved_request_files(self.planned, registry, runs)
        self.assertEqual(len(checks), 3)
        self.assertNotEqual(checks[0]['raw_file_sha256'], checks[0]['canonical_sha256'])

        target = runs / 'planted/qwen-seed42/REVISION_REQUEST.json'
        target.write_bytes(json.dumps(self.planned, indent=2).encode() + b'\n')
        with self.assertRaisesRegex(ValueError, 'condition_a_request_raw_sha256_mismatch:seed42'):
            verify_saved_request_files(self.planned, registry, runs)

    def test_each_kind_of_drift_is_caught(self):
        package = self.consistent_package()
        self.assertIn('prompt_version', self.issues(package=package, prompt_version=RV.PROMPT_VERSION))
        self.assertIn('seeds', self.issues(package=package, seeds=[42, 43]))
        changed = self.root / 'config.json'
        config = json.loads(Path(CONFIG).read_text())
        changed.write_text(json.dumps({**config, 'temperature': 0.5}))
        self.assertIn('model_configuration:seed42', self.issues(package=package, model_config=changed))
        with patch.object(RV, 'prompt_text', side_effect=lambda v=None: 'edited'):
            self.assertIn('prompt_text', self.issues(package=package))
        (package / 'RUNBOOK.md').write_text('edited')
        self.assertIn('package_file_changed:RUNBOOK.md', self.issues(package=package))

    def test_a_dirty_execution_checkout_is_refused(self):
        self.assertIn('execution_checkout_not_clean', self.issues(package=self.consistent_package(), clean=False))

    def test_only_the_approved_replacement_sources_may_run(self):
        record = json.loads((RUN.ROOT / RUN.CONDITION_B_SOURCE_APPROVAL).read_text())
        for rel, row in record['approved_replacement_blobs'].items():  # the record matches the files as committed
            self.assertEqual(RUN._git_blob(RUN.ROOT / rel), row['blob'], rel)
        package = self.consistent_package()
        original = RUN._git_blob
        edited = lambda path: '0' * 40 if str(path).endswith('drafter/revision/r1v3.py') else original(path)
        with patch.object(RUN, '_git_blob', side_effect=edited):
            self.assertIn('source_not_approved:drafter/revision/r1v3.py', self.issues(package=package))
        added = record['approved_new_sources']['integration/framework.py']
        self.assertEqual(RUN._git_blob(RUN.ROOT / 'integration/framework.py'), added['blob'])
        self.assertEqual(self.check(package=package)['status'], 'pass')  # every runtime change here is approved
        for changed, issue in ((['critic/checks.py'], 'unapproved_change_since_pinned_commit:critic/checks.py'),
                               (None, 'pinned_commit_unavailable')):
            with patch.object(RUN, 'changed_since', return_value=changed):
                self.assertIn(issue, self.issues(package=package))
        with patch.object(RUN, 'CONDITION_B_SOURCE_APPROVAL', Path(self.root / 'missing-record.json')):
            with self.assertRaises(Exception):
                self.check(package=package)

    def test_condition_b_runs_refuse_before_any_model_call(self):
        with patch('drafter.llm.LocalModelClient') as client_class, patch(URL) as url:
            with self.assertRaises(RUN.RunError):
                RUN.run_chain('planted', self.root / 'run', prompt='remediation-v2', seeds=[42, 43, 44],
                              model_config=CONFIG, authorized=True, first_critic_report=self.first,
                              approvals=self.approvals, protocol='condition-b')
            with self.assertRaises(RUN.RunError):  # the protocol fixes the case, prompt and saved inputs
                RUN.run_chain('genuine', self.root / 'run2', prompt='remediation-v2', seeds=[42, 43, 44],
                              model_config=CONFIG, authorized=True, first_critic_report=self.first,
                              approvals=self.approvals, protocol='condition-b')
            malformed_request = self.root / 'malformed-run-request.json'
            malformed_request.write_text('{')
            reformatted_request = self.root / 'reformatted-run-request.json'
            reformatted_request.write_text(json.dumps(self.planned, indent=2) + '\n')
            changed = dict(self.planned)
            changed['revision_id'] = 'changed'
            semantic_request = self.root / 'semantic-run-request.json'
            semantic_request.write_bytes(canonical(changed) + b'\n')
            bad_registry_package = self.consistent_package('bad-registry-package')
            registry_path = bad_registry_package / 'REGISTRY.json'
            registry = json.loads(registry_path.read_text())
            for row in registry['condition_a']['saved_responses']:
                row['request_sha256'] = '0' * 64
            registry_path.write_text(json.dumps(registry))
            self.refresh_manifest(bad_registry_package)

            cases = [
                ('missing', self.root / 'missing-run-request.json', self.consistent_package('missing-package'),
                 'revision_request_file_missing_or_invalid'),
                ('malformed', malformed_request, self.consistent_package('malformed-package'),
                 'revision_request_file_missing_or_invalid'),
                ('formatting', reformatted_request, self.consistent_package('format-package'),
                 'revision_request_file_sha256'),
                ('semantics', semantic_request, self.consistent_package('semantic-package'),
                 'revision_request_canonical'),
                ('registry', self.saved_request_path, bad_registry_package, 'revision_request_file_sha256'),
            ]
            for name, request_path, package, issue in cases:
                with self.subTest(binding=name), patch.object(RUN, 'CONDITION_B_PACKAGE', package):
                    with self.assertRaisesRegex(RUN.RunError, issue):
                        RUN.run_chain('planted', self.root / f'run-{name}', prompt='remediation-v2',
                                      seeds=[42, 43, 44], model_config=CONFIG, authorized=True,
                                      first_critic_report=self.first, approvals=self.approvals,
                                      protocol='condition-b', saved_request_path=request_path)
        self.assertEqual((client_class.return_value.complete.call_count, url.call_count), (0, 0))
        self.assertFalse(any((self.root / f'run-{name}').exists() for name in
                             ('missing', 'malformed', 'formatting', 'semantics', 'registry')))


if __name__ == '__main__':
    unittest.main()

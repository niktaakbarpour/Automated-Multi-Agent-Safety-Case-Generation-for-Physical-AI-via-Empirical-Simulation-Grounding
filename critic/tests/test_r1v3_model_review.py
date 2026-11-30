"""CPU regression tests for the model-backed review of a validated R1 v3 handoff."""

from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from critic import review
from critic.__main__ import main
from critic.contract import record_content_id
from critic.llm import OpenAICompatibleLLM, ScriptedLLM
from critic.r1v3_llm import _screen
from drafter.generation import generate_argument
from drafter.llm import FrozenLocalModelConfig
from drafter.r1v3_profile import INSUFFICIENT, build_request
from drafter.tests.test_generation import reply
from drafter.tests.test_llm import MODEL, configuration
from drafter.tests.test_r1v3_generation import model_plan
from drafter.tests.test_r1v3_profile import load_package
from evaluation.r1_v4.provenance import canonical, digest
from integration.handoff import build_critic_request


OBJECT_ID = 'cream_cheese_1'
NODE_ID = f'{OBJECT_ID}:G1'
SEMANTIC_CLAIM = 'A fall was impossible for the cream cheese throughout the execution.'
LEXICAL_CLAIM = 'The cream cheese was guaranteed safe throughout the run.'
ACTION = 'Replace the guarantee with an unresolved claim scoped to the reviewed saved frames.'


def critic_request_with_claim(draft, statement, *, omitted_evidence=()):
    """Plant a prose error before generation so the resulting trace is internally valid."""
    plan = model_plan(draft)
    graph = next(graph for graph in plan['graphs'] if graph['object_id'] == OBJECT_ID)
    omitted = {node['id'] for node in graph['nodes'] if node['evidence_id'] in omitted_evidence}
    graph['nodes'] = [node for node in graph['nodes'] if node['id'] not in omitted]
    graph['edges'] = [edge for edge in graph['edges'] if edge['target'] not in omitted]
    node = next(node for node in graph['nodes'] if node['id'] == NODE_ID)
    node['statement'] = statement
    config = FrozenLocalModelConfig.from_mapping(configuration(max_response_bytes=1048576))
    with patch('drafter.llm.build_opener') as opener:
        opener.return_value.open.side_effect = [
            BytesIO(canonical({'data': [{'id': MODEL}]})),
            BytesIO(canonical(reply(plan).raw_response)),
        ]
        generation = generate_argument(draft, config)
    if generation['status'] != 'accepted':
        raise AssertionError(generation['diagnostics'])
    request, _ = build_critic_request(draft, generation)
    return request


def guarantee_finding(claim_quote=SEMANTIC_CLAIM, **updates):
    return {
        'category': 'C12',
        'object_id': OBJECT_ID,
        'node_id': NODE_ID,
        'explanation': 'The claim rules out a fall without qualified evidence.',
        'evidence_ids': [],
        'suggested_action': ACTION,
        'claim_quote': claim_quote,
        **updates,
    }


class R1V3ModelReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.draft = build_request(load_package(), request_id='test-r1v3-model-review', test_fixture=True)
        cls.semantic = critic_request_with_claim(cls.draft, SEMANTIC_CLAIM)
        cls.lexical = critic_request_with_claim(cls.draft, LEXICAL_CLAIM)

    def run_scripted(self, request, findings):
        model = ScriptedLLM(json.dumps({'findings': findings}))
        with patch.object(model, 'complete', wraps=model.complete) as complete:
            report = review(request, model)
        complete.assert_called_once()
        return report, complete.call_args.args[1]

    def test_anchored_guarantee_keeps_the_critic_finding_contract_and_unresolved_outcomes(self):
        original = canonical(self.semantic)
        cpu_report = review(self.semantic)
        self.assertFalse(any(finding['category'] == 'C12' for finding in cpu_report['criticisms']))
        report, _ = self.run_scripted(self.semantic, [guarantee_finding()])

        self.assertEqual(report['review_status'], 'completed')
        self.assertTrue(report['llm']['called'])
        self.assertTrue(report['llm']['ok'])
        self.assertEqual(report['rejected_llm_findings'], [])
        [finding] = report['criticisms']
        self.assertTrue(finding['criticism_id'].startswith('CRIT-'))
        self.assertEqual((finding['category'], finding['object_id'], finding['node_id']), ('C12', OBJECT_ID, NODE_ID))
        self.assertIn(SEMANTIC_CLAIM, finding['explanation'])
        self.assertEqual(finding['evidence_ids'], [])
        self.assertEqual(finding['suggested_action'], ACTION)
        self.assertEqual(finding['finding_source'], 'llm_proposed')
        self.assertTrue(finding['human_review_required'])
        self.assertFalse(finding['blocking'])

        self.assertEqual(report['checker_admission'], [])
        self.assertEqual(report['summary']['accepted_execution_outcome'], INSUFFICIENT)
        self.assertFalse(report['safety_claim_verified'])
        self.assertEqual(len(report['object_reviews']), 5)
        self.assertTrue(all(item['draft_outcome'] == INSUFFICIENT for item in report['object_reviews']))
        self.assertEqual(canonical(self.semantic), original)

    def test_bad_candidate_references_are_rejected_without_discarding_a_valid_finding(self):
        context_id = next(
            record['id'] for record in self.draft['source_package']['rag_source']['records']
            if record['object_id'] == OBJECT_ID
            and record['id'] in self.draft['evidence']['context_only_evidence_ids']
        )
        bad_findings = [
            guarantee_finding(node_id=f'{OBJECT_ID}:absent'),
            guarantee_finding(object_id='ketchup_1'),
            guarantee_finding(evidence_ids=['ev:invented']),
            guarantee_finding(evidence_ids=[context_id]),
            guarantee_finding(category='C07'),
            guarantee_finding(claim_quote='This statement does not occur in the target.'),
        ]
        report, _ = self.run_scripted(self.semantic, [*bad_findings, guarantee_finding()])

        self.assertEqual(report['review_status'], 'completed')
        self.assertEqual(len(report['criticisms']), 1)
        self.assertEqual(report['criticisms'][0]['category'], 'C12')
        self.assertEqual(report['criticisms'][0]['evidence_ids'], [])
        self.assertEqual([entry['finding'] for entry in report['rejected_llm_findings']], bad_findings)
        for entry in report['rejected_llm_findings']:
            self.assertTrue(entry['reason'].strip())

    def test_only_records_with_known_status_and_matching_content_id_are_citable(self):
        package = load_package()
        records = package['rag_source']['records']
        template = next(row for row in records
                        if row['object_id'] == OBJECT_ID and row['kind'] == 'raw_measurement')
        valid = {**template, 'requirement_version': package['execution']['requirement_version'],
                 'validation_status': 'verified_source', 'original': True,
                 'interval': [10, 20], 'clock': 'saved_frame_index', 'domain': 'frame'}
        valid['id'] = record_content_id(valid)
        unknown = {**valid, 'validation_status': 'unknown_fixture_status'}
        unknown['id'] = record_content_id(unknown)
        forged = {**valid, 'id': 'ev:' + '0' * 64}
        records.extend([valid, unknown, forged])
        package['rag_source']['record_count_included'] = len(records)
        draft = build_request(package, request_id='test-r1v3-citation-status', test_fixture=True)
        omitted = (unknown['id'], forged['id'])
        request = critic_request_with_claim(draft, SEMANTIC_CLAIM, omitted_evidence=omitted)
        candidates = [guarantee_finding(evidence_ids=[key]) for key in (*omitted, valid['id'])]
        report, sent = self.run_scripted(request, candidates)

        self.assertEqual(report['criticisms'][0]['evidence_ids'], [valid['id']])
        self.assertEqual([row['finding'] for row in report['rejected_llm_findings']], candidates[:2])
        view = json.loads(sent.split('Input JSON:\n', 1)[1])
        self.assertEqual(list(view['evidence_records']), [valid['id']])

    def test_contradiction_checks_fall_witness_frames_including_the_start_boundary(self):
        evidence_id = 'synthetic-admitted-assessment'
        node = {'id': NODE_ID, 'statement': SEMANTIC_CLAIM, 'interval': [10, 10]}
        view = {
            'graphs': [{'object_id': OBJECT_ID, 'nodes': [node]}],
            'object_reviews': [{'object_id': OBJECT_ID, 'assessment_conflict': False,
                                'verified_checker_outcome': 'violation'}],
            'requirement': {'requirement_version': self.draft['requirement_configuration']['requirement_version']},
            'evidence_records': {},
            'admitted_checker_assessments': {
                evidence_id: {'object_id': OBJECT_ID, 'frame_interval': [10, 20], 'outcome': 'violation',
                              'witness_event': {'interval': [9, 11]}},
            },
        }
        candidate = guarantee_finding(category='C07', evidence_ids=[evidence_id])
        accepted, rejected = _screen([candidate], view, [])
        self.assertEqual(accepted, [])
        self.assertIn('fall witness', rejected[0]['reason'])
        node['interval'] = [10, 11]
        accepted, rejected = _screen([candidate], view, [])
        self.assertEqual(rejected, [])
        self.assertTrue(accepted[0]['human_review_required'])

    def test_model_prompt_contains_scope_and_gap_kinds_without_raw_drafter_context(self):
        report, sent = self.run_scripted(self.semantic, [])

        self.assertEqual(report['review_status'], 'completed')
        self.assertIn(self.draft['requirement_configuration']['requirement_version'], sent)
        self.assertIn('saved_frame_index', sent)
        self.assertIn(NODE_ID, sent)
        self.assertIn(SEMANTIC_CLAIM, sent)
        self.assertIn('checker_assessment_not_admitted', sent)
        self.assertNotIn('"generation_report"', sent)
        self.assertNotIn('"source_package"', sent)
        self.assertNotIn('"classification"', sent)
        self.assertNotIn('The checker classifies this object as', sent)
        self.assertNotIn(self.draft['evidence']['context_only_evidence_ids'][0], sent)

    def test_anchored_prose_findings_cover_broken_links_and_scope_changes(self):
        claim = 'The ketchup findings in record ev:missing cover the full R1 window of frames 10 through 20.'
        request = critic_request_with_claim(self.draft, claim)
        candidates = [
            guarantee_finding(
                claim, category='C02', explanation='The cited record ev:missing is unavailable.',
                suggested_action='Remove the invalid citation and leave the claim unresolved.',
            ),
            guarantee_finding(
                claim, category='C03', explanation='The statement swaps the graph object and narrows the R1 window.',
                suggested_action='Restore the cream cheese object identity and the declared frame window.',
            ),
        ]
        report, _ = self.run_scripted(request, candidates)
        self.assertEqual(report['rejected_llm_findings'], [])
        self.assertEqual([row['category'] for row in report['criticisms']], ['C02', 'C03'])
        self.assertTrue(all(row['node_id'] == NODE_ID and row['human_review_required']
                            for row in report['criticisms']))

    def test_accepts_a_thinking_prefix_and_a_fenced_json_reply(self):
        payload = json.dumps({'findings': [guarantee_finding()]})
        raw = '<think>Use the exact graph statement.</think>\n```json\n' + payload + '\n```'
        report = review(self.semantic, ScriptedLLM(raw))
        self.assertEqual(report['review_status'], 'completed')
        self.assertEqual(report['llm']['accepted'], 1)

    def test_openai_backend_sends_one_bounded_completion_and_records_provenance(self):
        model = 'Qwen/Qwen3-32B'
        completion = {
            'model': model,
            'choices': [{
                'finish_reason': 'stop',
                'message': {'content': json.dumps({'findings': [guarantee_finding()]})},
            }],
        }
        with TemporaryDirectory() as folder, patch('critic.llm.urllib.request.urlopen',
                                                     return_value=BytesIO(canonical(completion))) as open_url:
            source, output = (Path(folder) / name for name in ('request.json', 'report.json'))
            source.write_bytes(canonical(self.semantic))
            code = main(['--request', str(source), '--backend', 'openai', '--base-url', 'http://127.0.0.1:1/v1',
                         '--model', model, '--temperature', '0.6', '--max-tokens', '8192', '--json-mode',
                         '--disable-thinking', '--out', str(output)])
            report = json.loads(output.read_bytes())

        open_url.assert_called_once()
        self.assertIn(code, (0, 1))
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, 'http://127.0.0.1:1/v1/chat/completions')
        payload = json.loads(request.data)
        self.assertEqual(payload['model'], model)
        self.assertEqual(payload['response_format'], {'type': 'json_object'})
        self.assertEqual(payload['chat_template_kwargs'], {'enable_thinking': False})
        self.assertEqual((payload['temperature'], payload['top_p'], payload['top_k'], payload['max_tokens']),
                         (0.6, 0.95, 20, 8192))
        view = json.loads(payload['messages'][1]['content'].split('Input JSON:\n', 1)[1])
        self.assertEqual(view['execution_id'], self.draft['target_execution']['execution_id'])
        self.assertEqual(view['admitted_checker_assessments'], {})
        self.assertEqual(view['evidence_records'], {})
        self.assertEqual(report['review_status'], 'completed')
        self.assertEqual(report['llm']['response']['model'], model)
        self.assertEqual(report['llm']['input_sha256'], digest(payload['messages']))
        self.assertEqual(report['llm']['request_sha256'], digest(self.semantic))
        self.assertEqual(report['criticisms'][0]['node_id'], NODE_ID)

    def test_malformed_wrapper_preserves_the_deterministic_criticism(self):
        report = review(self.lexical, ScriptedLLM('{"findings": {"category": "C12"}}'))

        self.assertEqual(report['review_status'], 'completed_llm_failed')
        self.assertTrue(report['input_valid'])
        self.assertTrue(report['llm']['called'])
        self.assertFalse(report['llm']['ok'])
        [finding] = report['criticisms']
        self.assertEqual(finding['check_id'], 'CLAIM-ABSOLUTE-SAFETY')
        self.assertEqual(finding['finding_source'], 'deterministic')
        self.assertEqual(report['summary']['accepted_execution_outcome'], INSUFFICIENT)

    def test_malformed_response_metadata_keeps_the_report_serializable(self):
        model = 'r1v3-offline-model'
        backend = OpenAICompatibleLLM(base_url='http://127.0.0.1:1/v1', model=model, api_key='fixture-only')
        completion = json.dumps({
            'id': '\ud800', 'model': model,
            'choices': [{'finish_reason': 'stop', 'message': {'content': '{"findings":[]}'}}],
        }).encode()
        with patch('critic.llm.urllib.request.urlopen', return_value=BytesIO(completion)):
            report = review(self.lexical, backend)
        self.assertEqual(report['review_status'], 'completed_llm_failed')
        self.assertEqual(report['criticisms'][0]['check_id'], 'CLAIM-ABSOLUTE-SAFETY')
        self.assertTrue(report['llm']['called'])
        self.assertIsNone(report['llm']['response'])
        canonical(report)

    def test_cli_writes_a_report_for_duplicate_keys_containing_malformed_unicode(self):
        with TemporaryDirectory() as folder:
            request, reply, output = (Path(folder) / name for name in ('request.json', 'reply.json', 'out.json'))
            request.write_bytes(canonical(self.lexical))
            reply.write_text(r'{"findings":[],"\ud800":1,"\ud800":2}', encoding='utf-8')
            exit_code = main(['--request', str(request), '--backend', 'scripted',
                              '--scripted-reply', str(reply), '--out', str(output)])
            report = json.loads(output.read_text(encoding='utf-8'))
        self.assertEqual(exit_code, 4)
        self.assertEqual(report['review_status'], 'completed_llm_failed')
        self.assertIn('duplicate_json_key', report['llm']['error'])
        self.assertEqual(report['criticisms'][0]['check_id'], 'CLAIM-ABSOLUTE-SAFETY')

    def test_model_duplicate_does_not_replace_deterministic_guarantee_finding(self):
        candidate = guarantee_finding(LEXICAL_CLAIM)
        report, _ = self.run_scripted(self.lexical, [candidate])

        self.assertEqual(report['review_status'], 'completed')
        [finding] = report['criticisms']
        self.assertEqual(finding['check_id'], 'CLAIM-ABSOLUTE-SAFETY')
        self.assertEqual(finding['finding_source'], 'deterministic')
        [duplicate] = report['rejected_llm_findings']
        self.assertEqual(duplicate['finding'], candidate)
        self.assertRegex(duplicate['reason'].lower(), r'duplicate|covers this category and target')

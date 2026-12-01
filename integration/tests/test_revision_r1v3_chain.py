"""The single-entry R1 v3 chain and the versioned Revision prompts. CPU only; scripted replies, no model call.

    python3 -m unittest integration.tests.test_revision_r1v3_chain -v

Scripted Critic and Revision replies are test inputs. They exercise the chain's stages and bindings, not model
behaviour, and are never results.
"""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from critic.llm import ScriptedLLM
from drafter.llm import ModelDiscoveryResult
from drafter.revision import r1v3 as RV
from drafter.tests.test_generation import reply as completion_reply
from drafter.tests.test_revision_r1v3 import good_reply
from integration import revision_r1v3 as RUN

PACKAGE = RUN.ROOT / 'evaluation/m4_20261127/integration/task8b_revision_r1v3/prompt_remediation_v1'
PROMPTS = RUN.ROOT / 'drafter/revision/prompts'
NO_MODEL_FINDINGS = json.dumps({'findings': []})
CONFIG = RUN.ROOT / 'evaluation/m4_20261127/integration/task8b_revision_r1v3/QWEN3_32B_REVISION_MODEL_CONFIG.json'
DECLINE = {'edits': [], 'declined': [{'criticism_id': 'CRIT-001', 'reason': 'insufficient_evidence',
                                      'note': 'A scripted decline for the abstention path.'}]}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def approve(rows):
    return [{**row, 'decision': 'approved', 'approver': 'unit-test (not a human decision)',
             'approved_on': '2026-11-30', 'attestation': RV.APPROVAL_ATTESTATION} for row in rows]


class Prompts(unittest.TestCase):
    def test_frozen_prompt_is_unchanged_and_the_clarified_prompt_is_separate(self):
        self.assertEqual(sha(PROMPTS / 'revision_r1v3_v1.md'),
                         'fa70d377a77768bc4e69b42864c1ff5e6a500bc3e2c50c901a62f3e28d52783c')
        self.assertEqual(sha(PROMPTS / 'revision_r1v3_v1.md'),
                         sha(PACKAGE / 'condition_a_saved_baseline/FROZEN_PROMPT.md'))
        self.assertEqual(sha(PROMPTS / 'revision_r1v3_v2.md'),
                         'b8ac64fe067666e8c7549b79189e3bb729be315bb169a17c135d97d9906b07ae')
        self.assertEqual(sha(PROMPTS / 'revision_r1v3_v2.md'),
                         sha(PACKAGE / 'condition_b_clarified_prompt/REVISION_PROMPT.md'))
        self.assertEqual(RV.messages({})[0]['content'], RV.prompt_text(RV.PROMPT_VERSION))  # default is frozen
        self.assertIn('Clarification about claim direction', RV.prompt_text(RV.REMEDIATION_PROMPT_VERSION))
        self.assertNotIn('Clarification about claim direction', RV.prompt_text())

    def test_model_method_records_the_selected_prompt(self):
        request, report, argument = RUN.load_inputs()
        critic_request = RUN.first_critic_request('planted', request, report, argument)
        first = RUN.critic(critic_request, request['requirement_configuration']['protected_objects'])
        approvals = approve(RUN.prepare_approvals('planted', first))
        revision_request = RV.build_request(critic_request, first, revision_id='t', approvals=approvals)
        config = RUN.make_method('model', RUN.ROOT / 'evaluation/m4_20261127/integration/task8b_revision_r1v3/'
                                 'QWEN3_32B_REVISION_MODEL_CONFIG.json', True).config
        for version in (None, RV.REMEDIATION_PROMPT_VERSION):
            with patch('drafter.llm.LocalModelClient') as client_class:
                client = client_class.return_value
                client.discover_models.return_value = ModelDiscoveryResult(
                    status='ok', model_ids=('Qwen/Qwen3-32B',), configured_model_available=True)
                client.complete.return_value = completion_reply(good_reply())
                result = RV.revise(revision_request, RV.ModelMethod(config, prompt_version=version))
                sent = client.complete.call_args.args[0]
            self.assertEqual(result['trace']['prompt_version'], version or RV.PROMPT_VERSION)
            self.assertEqual(sent[0]['content'], RV.prompt_text(version))
        with self.assertRaises(Exception):
            RV.ModelMethod(config, prompt_version='revision-r1v3-prompt/9.9.9')

    def test_second_critic_settings_reproduce_the_first(self):
        llm = RUN.new_critic_llm('http://127.0.0.1:8000/v1')
        self.assertEqual(RUN.critic_llm_from_settings(llm.settings()).settings(), llm.settings())
        changed = {**llm.settings(), 'max_tokens': 4096, 'timeout_s': 600}
        self.assertEqual(RUN.critic_llm_from_settings(changed).settings()['max_tokens'], 4096)


class Chain(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def chain(self, case, reply, **kwargs):
        """The real ModelMethod and prompt selection, with the HTTP client patched to return a scripted reply."""
        with patch('drafter.llm.LocalModelClient') as client_class:
            client = client_class.return_value
            client.discover_models.return_value = ModelDiscoveryResult(
                status='ok', model_ids=('Qwen/Qwen3-32B',), configured_model_available=True)
            client.complete.return_value = completion_reply(reply)
            try:
                summary = RUN.run_chain(case, self.root, prompt='remediation-v2', seeds=[42], model_config=CONFIG,
                                        authorized=True, require_model_review=False,
                                        critic_llm=ScriptedLLM(NO_MODEL_FINDINGS), **kwargs)
            finally:
                self.sent = [call.args[0] for call in client.complete.call_args_list]
        return summary

    def planted_with_approval(self):
        waiting = self.chain('planted', good_reply())
        self.assertEqual(waiting['status'], 'awaiting_human_decision')
        blank = json.loads(Path(waiting['approval_form']).read_text())
        self.assertEqual([row['criticism_id'] for row in blank], ['CRIT-001'])
        first = json.loads((self.root / 'planted/first/CRITIC_REPORT_1.json').read_text())
        return first, approve(blank)

    def test_accepted_revision_goes_directly_to_the_second_critic(self):
        first, approvals = self.planted_with_approval()
        summary = self.chain('planted', good_reply(), first_critic_report=first, approvals=approvals)
        [row] = summary['runs']
        self.assertEqual((summary['status'], row['revision'], row['second_critic']),
                         ('completed', 'revised', 'completed'))
        self.assertEqual(row['followup'], {'all_answered_findings_resolved': True,
                                           'new_problem_flagged_by_second_critic': False,
                                           'scope_and_evidence_preserved': True})
        out = Path(row['out_dir'])
        for name in ('CRITIC_REPORT_2_MODEL.json', 'FOLLOWUP_MODEL.json'):
            self.assertTrue((out / 'model-second' / name).exists(), name)
        self.assertEqual(summary['prompt_version'], RV.REMEDIATION_PROMPT_VERSION)
        self.assertEqual(len(self.sent), 1)  # one Revision call, no retry
        self.assertEqual(self.sent[0][0]['content'], RV.prompt_text(RV.REMEDIATION_PROMPT_VERSION))
        result = json.loads((out / 'REVISION_RESULT.json').read_text())
        self.assertEqual(result['trace']['prompt_version'], RV.REMEDIATION_PROMPT_VERSION)
        self.assertEqual(result['trace']['configuration']['seed'], 42)
        self.assertEqual(summary['prompt_sha256'], sha(PROMPTS / 'revision_r1v3_v2.md'))
        self.assertEqual(RUN.verify(out), [])
        self.assertTrue((self.root / 'planted/CHAIN_SUMMARY_qwen-v2.json').exists())

    def test_abstention_does_not_reach_the_second_critic(self):
        first, approvals = self.planted_with_approval()
        summary = self.chain('planted', DECLINE, first_critic_report=first, approvals=approvals)
        [row] = summary['runs']
        self.assertEqual((row['revision'], row['second_critic']), ('abstained', 'not_applicable'))
        self.assertFalse((Path(row['out_dir']) / 'model-second').exists())

    def test_genuine_case_skips_revision(self):
        summary = self.chain('genuine', good_reply())
        [row] = summary['runs']
        self.assertEqual((summary['status'], row['revision'], row['second_critic']),
                         ('completed', 'skipped_no_actionable_findings', 'not_applicable'))
        self.assertEqual(self.sent, [])  # no Revision call without an actionable finding

    def test_guards(self):
        first, approvals = self.planted_with_approval()
        with self.assertRaises(RUN.RunError):  # request must equal the expected saved request
            self.chain('planted', good_reply(), first_critic_report=first, approvals=approvals,
                       expected_revision_request_sha256='0' * 64)
        self.assertEqual(self.sent, [])  # refused before any model call
        self.chain('planted', good_reply(), first_critic_report=first, approvals=approvals)
        with self.assertRaises(RUN.RunError):  # no silent reuse of an output directory
            self.chain('planted', good_reply(), first_critic_report=first, approvals=approvals)
        with self.assertRaises(RUN.RunError):
            RUN.run_chain('planted', RUN.ROOT / 'inside-repo', prompt='remediation-v2', seeds=[42])
        with self.assertRaises(RUN.RunError):
            RUN.run_chain('planted', self.root / 'x', prompt='remediation-v2', seeds=[42], authorized=False)
        with self.assertRaises(RUN.RunError):  # never write into the original run's folders
            RUN.run_chain('planted', self.root / 'orig' / 'new', prompt='remediation-v2', seeds=[42], authorized=True,
                          protected_paths=RUN._input_run_roots(self.root / 'orig' / 'planted' / 'first' / 'A.json'))


if __name__ == '__main__':
    unittest.main()

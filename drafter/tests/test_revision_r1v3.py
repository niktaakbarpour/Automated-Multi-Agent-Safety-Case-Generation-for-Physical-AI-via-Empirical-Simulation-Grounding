"""R1 v3 Revision Agent: CPU only, no model. Scripted replies are test inputs, never model results.

    python3 -m unittest drafter.tests.test_revision_r1v3 -v

Uses the genuine accepted Task 8A argument (no actionable finding) and the labelled planted-defect fixture
(an absolute safety claim in milk_1:G1), both from evaluation/m4_20261127/integration/.
"""
from copy import deepcopy
import json
import unittest

from critic import llm as L
from critic.r1v3 import review
from drafter import r1v3_profile as P
from drafter.revision import r1v3 as RV
from drafter.validation import ContractError
from evaluation.r1_v4.provenance import digest
from integration import revision_r1v3 as RUN


# A constructed approval for tests only; the real planted-run approval is recorded by a person.
TEST_APPROVAL = {'criticism_id': 'CRIT-001', 'decision': 'approved', 'approver': 'unit-test (not a human decision)',
                 'approved_on': '2026-11-28', 'attestation': RV.APPROVAL_ATTESTATION,
                 'critic_report_sha256': '78c1d377729f68cdf389b86d1d1d3a63619dea6cc7bfadc486c8608205ef8145'}


class Refuses:
    """A method that must not be called."""
    name, version, kind = 'must-not-run', '0', 'scripted'

    def propose(self, info):
        raise AssertionError('revision method called without an actionable finding')


def good_reply(statement='Whether milk_1 met R1 during saved frames 10 to 257 is not established by the reviewed '
                         'evidence.'):
    return {'edits': [{'criticism_id': 'CRIT-001', 'node_id': 'milk_1:G1', 'statement': statement,
                       'justification': 'Removes the unsupported claim and states the unresolved outcome.'}],
            'declined': []}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.request, cls.report, cls.argument = RUN.load_inputs()
        cls.objects = cls.request['requirement_configuration']['protected_objects']
        cls.genuine = RUN.first_critic_request('genuine', cls.request, cls.report, cls.argument)
        cls.planted = RUN.first_critic_request('planted', cls.request, cls.report, cls.argument)
        cls.genuine_report = review(cls.genuine, L.NullLLM())
        cls.planted_report = review(cls.planted, L.NullLLM())

    def revision_request(self, critic_request=None, report=None, approvals=None):
        if approvals is None:
            approvals = [TEST_APPROVAL] if critic_request in (None, self.planted) else []
        return RV.build_request(critic_request or self.planted, report or self.planted_report,
                                revision_id='test-revision-1', approvals=approvals)

    def revise(self, reply):
        return RV.revise(self.revision_request(), RV.ScriptedMethod(reply))


class Classification(Base):
    def test_genuine_argument_has_no_actionable_finding_and_revision_is_skipped(self):
        self.assertEqual(self.genuine_report['criticisms'], [])
        result = RV.revise(self.revision_request(self.genuine, self.genuine_report), Refuses())
        self.assertEqual((result['status'], result['reply_status'], result['derivation']),
                         ('skipped_no_actionable_findings', 'not_called', None))

    def test_planted_defect_is_one_labelled_rule_finding(self):
        self.assertTrue(self.planted_report['test_fixture'])
        self.assertTrue(self.planted_report['provenance']['planted_defect_fixture'])
        [finding] = self.planted_report['criticisms']
        self.assertEqual((finding['check_id'], finding['object_id'], finding['node_id'], finding['blocking']),
                         ('CLAIM-ABSOLUTE-SAFETY', 'milk_1', 'milk_1:G1', True))
        self.assertTrue(finding['human_review_required'])
        self.assertEqual([s for _, s in RV.classify(self.revision_request(approvals=[]))], [RV.NEEDS_DECISION])
        self.assertEqual([s for _, s in RV.classify(self.revision_request())], [RV.ACTIONABLE])
        result = RV.revise(self.revision_request(approvals=[]), Refuses())
        self.assertEqual(result['status'], 'skipped_no_actionable_findings')

    def with_extra(self, **change):
        report = deepcopy(self.planted_report)
        extra = {**deepcopy(report['criticisms'][0]), 'criticism_id': 'CRIT-002', 'check_id': 'LLM-FINDING',
                 'finding_source': 'model', 'object_id': 'butter_1', 'node_id': 'butter_1:S1', **change}
        report['criticisms'].append(extra)
        return report

    def test_object_level_and_out_of_scope_findings_are_not_actionable(self):
        for change, expected in (({'node_id': None}, RV.NO_NODE),
                                 ({'evidence_ids': ['ev:not-in-this-request']}, RV.UNKNOWN_EVIDENCE),
                                 ({'node_id': 'butter_1:X9'}, RV.TARGET_MISSING)):
            report = self.with_extra(**change)
            request = RV.build_request(self.planted, report, revision_id='t', approvals=[
                {**TEST_APPROVAL, 'critic_report_sha256': digest(report)}])
            self.assertEqual([s for _, s in RV.classify(request)], [RV.ACTIONABLE, expected], change)

    def test_model_findings_need_a_recorded_approval(self):
        node = next(n for g in self.argument['argument_bundle']['graphs'] if g['object_id'] == 'butter_1'
                    for n in g['graph']['nodes'] if n['id'] == 'butter_1:S1')
        candidate = {'category': 'C13', 'object_id': 'butter_1', 'node_id': node['id'],
                     'claim_quote': node['statement'], 'explanation': 'The assumption needs justification.',
                     'evidence_ids': [], 'suggested_action': 'Keep the reasoning conditional on reviewed evidence.'}
        report = review(self.planted, L.ScriptedLLM(json.dumps({'findings': [candidate]})))

        def statuses(approvals):
            request = RV.build_request(self.planted, report, revision_id='t', approvals=approvals)
            return [s for _, s in RV.classify(request)]
        self.assertEqual(statuses([]), [RV.NEEDS_DECISION, RV.NEEDS_DECISION])
        rule = {**TEST_APPROVAL, 'critic_report_sha256': digest(report)}
        row = {**rule, 'criticism_id': 'CRIT-002'}
        self.assertEqual(statuses([rule, row]), [RV.ACTIONABLE, RV.ACTIONABLE])
        self.assertEqual(statuses([rule, {**row, 'decision': 'declined'}]),
                         [RV.ACTIONABLE, RV.DECLINED_BY_HUMAN])
        with self.assertRaises(ContractError):
            statuses([{**row, 'attestation': 'ok'}])
        with self.assertRaisesRegex(ContractError, 'approval_report_digest_mismatch'):
            statuses([{**row, 'critic_report_sha256': '0' * 64}])
        with self.assertRaisesRegex(ContractError, 'approval_report_digest_mismatch'):
            statuses([TEST_APPROVAL])
        tampered = deepcopy(report)
        tampered['criticisms'][1]['evidence_ids'] = ['ev:invented']
        with self.assertRaisesRegex(ContractError, 'model_findings_differ_from_recheck'):
            RV.build_request(self.planted, tampered, revision_id='t',
                             approvals=[{**row, 'critic_report_sha256': digest(tampered)}])

    def test_tampered_or_unbound_reports_are_refused(self):
        report = deepcopy(self.planted_report)
        report['criticisms'] = []
        with self.assertRaises(ContractError) as caught:
            self.revision_request(report=report)
        self.assertIn('report_rule_findings_differ_from_recheck', str(caught.exception))
        with self.assertRaises(ContractError) as caught:
            RV.build_request(self.genuine, self.planted_report, revision_id='t')
        self.assertIn('critic_report_request_id_mismatch', str(caught.exception))

    def test_both_methods_get_the_same_information_without_labels(self):
        info = RV.permitted_information(self.revision_request())
        self.assertEqual(P.reference_label_issues(info), [])
        text = json.dumps(info)
        for word in ('template', 'planted', 'fixture', 'scripted', 'deterministic'):
            self.assertNotIn(word, text)
        self.assertEqual([f['target_node']['id'] for f in info['findings']], ['milk_1:G1'])
        self.assertEqual(info['findings'][0]['host_object_outcome'], P.INSUFFICIENT)


class Revision(Base):
    def test_template_revision_is_valid_and_changes_only_the_target_statement(self):
        result = RV.revise(self.revision_request(), RV.TemplateMethod())
        self.assertEqual(result['status'], 'revised', result)
        revised = RV.apply_derivation(self.argument, result['derivation'], self.request)
        P.validate_argument(revised, self.request)
        changes = RV.argument_changes(self.argument, revised)
        self.assertEqual(changes, [('milk_1', 'milk_1:G1', 'provenance'), ('milk_1', 'milk_1:G1', 'statement')])
        self.assertFalse(result['outcomes_changed'])
        self.assertEqual(set(revised['argument_bundle']['execution_conclusion']['object_outcomes'].values()),
                         {P.INSUFFICIENT})
        self.assertTrue(result['derivation']['planted_defect_fixture'])
        self.assertEqual([e['kind'] for e in result['derivation']['edits']], ['planted_defect', 'revision'])

    def test_scripted_reply_is_applied(self):
        result = self.revise(good_reply())
        self.assertEqual(result['status'], 'revised')
        self.assertEqual(result['edits'][0]['after'], good_reply()['edits'][0]['statement'])

    def test_unsupported_new_text_is_refused_and_the_original_kept(self):
        cases = {
            'statement_contains_assurance_wording': 'milk_1 is not proven to be safe in saved frames 10 to 257.',
            'statement_asserts_definite_outcome_while_unresolved': 'milk_1 stayed on the table in saved frames 10 to 257.',
            'statement_unchanged': RUN.PLANTED['after'],
            'unusable_prose': 'aaaa aaaa aaaa',
        }
        for reason, statement in cases.items():
            result = self.revise(good_reply(statement))
            self.assertTrue(result['status'].startswith('invalid'), (reason, result['status']))
            self.assertIsNone(result['derivation'], reason)
            self.assertIn(reason, json.dumps(result['refused']) + result['status'], reason)

    def test_no_violation_wording_cannot_turn_unresolved_into_definite(self):
        result = self.revise(good_reply('No violation was observed for milk_1 in saved frames 10 to 257.'))
        self.assertEqual(result['status'], 'invalid_edit_refused')
        self.assertIn('statement_asserts_definite_outcome_while_unresolved', result['refused'][0]['reasons'])

    def test_bad_replies(self):
        self.assertEqual(self.revise('not json')['status'], 'invalid_unparseable')
        wrong_node = good_reply()
        wrong_node['edits'][0]['node_id'] = 'milk_1:S1'
        self.assertEqual(self.revise(wrong_node)['status'], 'invalid_malformed')
        twice = good_reply()
        twice['declined'] = [{'criticism_id': 'CRIT-001', 'reason': 'no_justified_edit', 'note': 'Also declined here.'}]
        self.assertEqual(self.revise(twice)['status'], 'invalid_findings_not_answered_once')
        self.assertEqual(self.revise({'edits': [], 'declined': []})['status'], 'invalid_findings_not_answered_once')
        missing = RV.ReplayMethod('m', '1', None)
        self.assertEqual(RV.revise(self.revision_request(), missing)['status'], 'missing')

    def test_decline_is_an_abstention(self):
        result = self.revise({'edits': [], 'declined': [{'criticism_id': 'CRIT-001', 'reason': 'insufficient_evidence',
                                                         'note': 'Needs admitted evidence to say more.'}]})
        self.assertEqual((result['status'], result['derivation']), ('abstained', None))


class Derivation(Base):
    def setUp(self):
        self.ledger = RUN.planted_derivation(self.argument)

    def refused(self, change, expected):
        ledger = deepcopy(self.ledger)
        change(ledger)
        with self.assertRaises(ContractError) as caught:
            RV.apply_derivation(self.argument, ledger, self.request)
        self.assertIn(expected, str(caught.exception))

    def test_ledger_rules(self):
        self.refused(lambda d: d.update(base_argument_sha256='0' * 64), 'derivation_base_argument_mismatch')
        self.refused(lambda d: d['edits'][0].update(before='Another text here.'), 'derivation_before_text_mismatch')
        self.refused(lambda d: d.update(planted_defect_fixture=False), 'planted_edit_without_fixture_flag')
        self.refused(lambda d: d['edits'][0].update(node_id='milk_1:X9'), 'derivation_target_missing')
        self.refused(lambda d: d['edits'][0].update(kind='revision', criticism_ids=['CRIT-001']),
                     'statement_contains_assurance_wording')
        self.refused(lambda d: d.update(extra=1), 'derivation_fields')

    def test_the_critic_refuses_a_bad_derivation(self):
        ledger = deepcopy(self.ledger)
        ledger['base_argument_sha256'] = '0' * 64
        report = review(RV.derived_critic_request(self.genuine, ledger), L.NullLLM())
        self.assertFalse(report['input_valid'])
        self.assertIn('derivation_base_argument_mismatch', report['unresolved_concerns'])

    def test_committed_fixture_matches_its_builder(self):
        self.assertEqual(RUN.fixture_text(self.argument), (RUN.ROOT / RUN.FIXTURE).read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()

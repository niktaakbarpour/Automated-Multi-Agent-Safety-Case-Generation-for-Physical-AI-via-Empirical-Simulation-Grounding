"""R1 v3 Revision Agent: Critic findings in, a validated derived argument out. CPU logic; one optional model call.

A versioned path next to the R1 v2 engine (engine.py), which it does not change. The input is an unchanged R1 v3
Critic request (critic-request/r1v3/0.1.0) and the unchanged Critic report for it. The output is a revision result
whose edits form a derivation: a ledger of node-statement replacements on the accepted Drafter argument. The Critic
reviews a derived argument through the same request contract (its optional `derivation` field), which is how the
second Critic sees the revision.

What a revision may change, and nothing else:
- the statement of the node a finding names (object_id and node_id), for a reasoning node (never a Solution);
- one edit per node, and each actionable finding answered once (an edit or a reasoned decline).
It never changes node types, IDs, edges, evidence, scope, outcomes, outcome backing, the requirement, the object
roster or the execution. Object outcomes stay host-decided, so an insufficient_information conclusion cannot become
a definite one through revision. New text is screened for assurance wording, absolute safety claims and, where the
host outcome is unresolved, unqualified definite-outcome claims. Any refused edit or failed validator keeps the
original argument (status invalid). Findings without a node target (outcome, admission or conflict findings) are
not actionable here: they need admitted evidence or a person, not new wording.

A blocking rule finding (finding_source deterministic) that names a reasoning node is actionable. If it is marked
human_review_required, or if it is any other finding (for example a model finding), it is actionable only with a
recorded human approval in the request (agreed Critic-to-Revision contract). A finding whose evidence IDs are not
records of this request or admitted assessments of this report is not actionable.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

from evaluation.r1_v4.provenance import canonical, digest, strict_loads
from critic.claims import absolute_safety_phrase
from drafter import r1v3_profile as P
from drafter.argument_checks import prose_issues
from drafter.validation import ContractError

DERIVATION_VERSION = 'argument-derivation/r1v3/0.1.0'
REQUEST_VERSION = 'drafter-revision-request/r1v3/0.1.0'
RESULT_VERSION = 'drafter-revision-result/r1v3/0.1.0'
FOLLOWUP_VERSION = 'revision-followup/r1v3/0.1.0'
PROMPT_VERSION = 'revision-r1v3-prompt/0.1.0'
PROMPT_PATH = Path(__file__).resolve().parent / 'prompts' / 'revision_r1v3_v1.md'
# Separately versioned prompts. 0.1.0 is the frozen prompt of the original Task 8B run and stays the default, so
# earlier runs and their saved requests are unchanged. 0.2.0-remediation-dev adds one paragraph on claim direction
# (prompt_remediation_v1/PROMPT_DIFF.patch); it is selected explicitly and recorded in every trace.
REMEDIATION_PROMPT_VERSION = 'revision-r1v3-prompt/0.2.0-remediation-dev'
PROMPT_FILES = {PROMPT_VERSION: 'revision_r1v3_v1.md', REMEDIATION_PROMPT_VERSION: 'revision_r1v3_v2.md'}
CRITIC_REQUEST_VERSION = 'critic-request/r1v3/0.1.0'
CRITIC_REPORT_VERSION = 'critic-report/r1v3/0.1.0'
EDIT_KINDS = ('planted_defect', 'revision')
DECLINE_REASONS = ('no_justified_edit', 'insufficient_evidence')
APPROVAL_ATTESTATION = 'I read this finding and its target node myself and made this decision.'
EDIT_ROLE_NOTE = 'statement replaced by a recorded derivation edit; not verified physical evidence'

# Finding classifications.
ACTIONABLE = 'actionable'
NEEDS_DECISION = 'needs_human_decision'
DECLINED_BY_HUMAN = 'declined_by_human'
NO_NODE = 'not_actionable_object_level'
TARGET_MISSING = 'not_actionable_target_missing'
UNKNOWN_EVIDENCE = 'not_actionable_evidence_out_of_scope'
EVIDENCE_NODE = 'not_actionable_evidence_node'
NOT_BLOCKING = 'not_actionable_not_blocking'

# Lexical screens, not semantic checks. Assurance wording is refused even when negated (as in the R1 v2 engine).
ASSURANCE = re.compile(r'\b(?:guarantee\w*|certif\w*|proves?|proved|proven|proof|safe|safely)\b', re.I)
DEFINITE = re.compile(r'\b(?:no\s+violation|violation\s+(?:was\s+|is\s+)?(?:observed|occurred|recorded|found)|'
                      r'did\s+not\s+fall|never\s+fell|not\s+applicable|'
                      r'(?:remained|remains|stayed|stays)\s+(?:on|supported|upright)|'
                      r'(?:was|were|is)\s+(?:still\s+)?on\s+the\s+table)\b', re.I)
UNCERTAIN = re.compile(r"\b(?:not|no|never|cannot|whether|unresolved|unknown|insufficient|unestablished|unclear|"
                       r"unverified|unsupported|undetermined)\b|n't\b", re.I)
CLAUSE = re.compile(r'[.;:!?\n]|\b(?:but|however|although|though|whereas|yet)\b', re.I)


def _error(issues):
    return ContractError(sorted(set(issues)))


def sha256_text(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


# ------------------------------------------------------------------ derivation

def _node(argument, object_id, node_id):
    for item in argument['argument_bundle']['graphs']:
        if item['object_id'] == object_id:
            for node in item['graph']['nodes']:
                if node['id'] == node_id:
                    return node
    return None


def unqualified_definite_claim(text):
    """The first clause asserting a definite R1 outcome without an uncertainty marker before it, or None."""
    for clause in CLAUSE.split(text or ''):
        match = DEFINITE.search(clause)
        if match and not UNCERTAIN.search(clause[:match.start()]):
            return ' '.join(clause.split())
    return None


def statement_issues(text, before, object_outcome):
    """Why replacement text may not enter an argument through revision. Empty list: allowed."""
    issues = [i.split(':')[0] for i in prose_issues(text, 'statement')]
    if text == before:
        issues.append('statement_unchanged')
    if isinstance(text, str):
        if ASSURANCE.search(text):
            issues.append('statement_contains_assurance_wording')
        if absolute_safety_phrase(text):
            issues.append('statement_contains_absolute_safety_claim')
        if object_outcome == P.INSUFFICIENT and unqualified_definite_claim(text):
            issues.append('statement_asserts_definite_outcome_while_unresolved')
    return issues


def derivation_issues(derivation):
    """Shape of a derivation ledger (no argument needed)."""
    issues = []
    if not isinstance(derivation, dict):
        return ['derivation_not_object']
    expected = {'schema_version', 'derivation_id', 'base_argument_sha256', 'planted_defect_fixture', 'edits'}
    if set(derivation) != expected:
        issues.append('derivation_fields')
        return issues
    if derivation['schema_version'] != DERIVATION_VERSION:
        issues.append('derivation_version')
    if not isinstance(derivation['derivation_id'], str) or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,120}',
                                                                              derivation['derivation_id']):
        issues.append('derivation_id')
    if type(derivation['planted_defect_fixture']) is not bool:
        issues.append('derivation_planted_flag')
    edits = derivation['edits']
    if not isinstance(edits, list) or not edits:
        return issues + ['derivation_edits_empty']
    fields = {'kind', 'source_id', 'criticism_ids', 'object_id', 'node_id', 'before', 'after', 'method'}
    for index, edit in enumerate(edits):
        if not isinstance(edit, dict) or set(edit) != fields:
            issues.append(f'derivation_edit_fields:{index}')
            continue
        if edit['kind'] not in EDIT_KINDS:
            issues.append(f'derivation_edit_kind:{index}')
        if edit['kind'] == 'planted_defect' and derivation['planted_defect_fixture'] is not True:
            issues.append(f'planted_edit_without_fixture_flag:{index}')
        if edit['kind'] == 'revision' and not edit['criticism_ids']:
            issues.append(f'revision_edit_without_finding:{index}')
        if not all(isinstance(edit[k], str) and edit[k] for k in ('source_id', 'object_id', 'node_id', 'before',
                                                                   'after')):
            issues.append(f'derivation_edit_text:{index}')
        if not isinstance(edit['criticism_ids'], list) or not all(isinstance(c, str) for c in edit['criticism_ids']):
            issues.append(f'derivation_edit_criticism_ids:{index}')
        method = edit['method']
        if not isinstance(method, dict) or set(method) != {'name', 'version', 'kind'}:
            issues.append(f'derivation_edit_method:{index}')
    kinds = [e.get('kind') for e in edits if isinstance(e, dict)]
    if 'planted_defect' in kinds and 'revision' in kinds:
        last_planted = max(i for i, k in enumerate(kinds) if k == 'planted_defect')
        if kinds.index('revision') < last_planted:
            issues.append('planted_edits_must_precede_revisions')
    return issues


def apply_derivation(argument, derivation, request):
    """The accepted argument with the ledger's statements applied, validated under R1 v3. Raises ContractError.

    `argument` is the host-validated accepted argument (never already derived); every edit must find exactly the
    text it records as `before`, so a ledger cannot be replayed onto another argument."""
    issues = derivation_issues(derivation)
    if issues:
        raise _error(issues)
    if derivation['base_argument_sha256'] != digest(argument):
        raise _error(['derivation_base_argument_mismatch'])
    derived = deepcopy(argument)
    outcomes = derived['argument_bundle']['execution_conclusion']['object_outcomes']
    edited = {kind: set() for kind in EDIT_KINDS}
    for index, edit in enumerate(derivation['edits']):
        node = _node(derived, edit['object_id'], edit['node_id'])
        if node is None:
            issues.append(f'derivation_target_missing:{index}')
            continue
        if node['type'] == 'solution':
            issues.append(f'derivation_targets_evidence_node:{index}')
            continue
        key = (edit['object_id'], edit['node_id'])
        if key in edited[edit['kind']]:
            issues.append(f'derivation_node_edited_twice_in_ledger:{index}')
        edited[edit['kind']].add(key)
        if node['statement'] != edit['before']:
            issues.append(f'derivation_before_text_mismatch:{index}')
            continue
        if edit['kind'] == 'revision':
            issues += [f'{i}:{index}' for i in statement_issues(edit['after'], edit['before'],
                                                                  outcomes.get(edit['object_id']))]
        else:
            issues += [f'{i}:{index}' for i in prose_issues(edit['after'], 'after') if i]
        node['statement'] = edit['after']
        node['provenance'] = {**node['provenance'], 'derivation': {
            'derivation_id': derivation['derivation_id'], 'edit_index': index, 'kind': edit['kind'],
            'source_id': edit['source_id'], 'note': EDIT_ROLE_NOTE}}
    if issues:
        raise _error(issues)
    P.validate_argument(derived, request)
    return derived


def argument_changes(before, after):
    """Paths at which two arguments differ, as (object_id, node_id, field) for node fields, else a JSON path."""
    changes = []

    def walk(a, b, path):
        if isinstance(a, dict) and isinstance(b, dict) and set(a) == set(b):
            for key in a:
                walk(a[key], b[key], path + (key,))
        elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
            for index, (x, y) in enumerate(zip(a, b)):
                walk(x, y, path + (index,))
        elif a != b:
            changes.append(path)
    walk(before, after, ())
    out = []
    for path in changes:
        if (len(path) >= 7 and path[:2] == ('argument_bundle', 'graphs') and path[3:5] == ('graph', 'nodes')):
            item = before['argument_bundle']['graphs'][path[2]]
            node = item['graph']['nodes'][path[5]]
            out.append((item['object_id'], node['id'], path[6]))
        else:
            out.append('/'.join(map(str, path)))
    return sorted(set(out), key=str)


# ------------------------------------------------------------------ revision request

def critic_bindings(critic_request, critic_report):
    """Issues binding an R1 v3 Critic report to its request (no re-review)."""
    issues = []
    if not isinstance(critic_request, dict) or critic_request.get('schema_version') != CRITIC_REQUEST_VERSION:
        return ['critic_request_version']
    if not isinstance(critic_report, dict) or critic_report.get('schema_version') != CRITIC_REPORT_VERSION:
        return ['critic_report_version']
    if critic_report.get('request_id') != critic_request.get('request_id'):
        issues.append('critic_report_request_id_mismatch')
    if critic_report.get('input_valid') is not True or critic_report.get('review_status') not in (
            'completed', 'completed_llm_failed'):
        issues.append('critic_report_not_usable')
    provenance = critic_report.get('provenance')
    if not isinstance(provenance, dict) or provenance.get('critic_request_sha256') != digest(critic_request):
        issues.append('critic_report_not_bound_to_request')
    if critic_report.get('safety_claim_verified') is not False:
        issues.append('critic_report_verifies_safety')
    findings = critic_report.get('criticisms')
    if not isinstance(findings, list) or any(
        not isinstance(row, dict) or not isinstance(row.get('criticism_id'), str) or not row['criticism_id']
        for row in findings
    ):
        issues.append('critic_findings_malformed_or_duplicate')
    elif len({row['criticism_id'] for row in findings}) != len(findings):
        issues.append('critic_findings_malformed_or_duplicate')
    return issues


def rule_findings_issues(critic_request, critic_report):
    """The report's rule findings must be exactly what the deterministic R1 v3 Critic finds for this request now.

    Only checked when the request supplies no Checker assessments (their replay needs the verifier context)."""
    from critic import llm as L
    from critic.r1v3 import review
    fresh = review(deepcopy(critic_request), L.NullLLM())
    if not fresh['input_valid']:
        return ['critic_request_invalid_on_recheck']
    if any(fresh[key] != critic_report.get(key) for key in ('execution_id', 'test_fixture', 'provenance',
                                                           'checker_admission')):
        return ['critic_report_context_differs_from_recheck']

    def rules(report):
        return sorted(digest({key: value for key, value in finding.items() if key != 'critic_version'})
                      for finding in report['criticisms'] if finding.get('finding_source') == 'deterministic')
    return [] if rules(fresh) == rules(critic_report) else ['report_rule_findings_differ_from_recheck']


def model_findings_issues(critic_request, critic_report):
    """Re-screen a saved model reply on CPU before its findings can authorize an edit."""
    from critic.llm import ScriptedLLM
    from critic.r1v3 import review

    trace = critic_report.get('llm')
    if not isinstance(trace, dict) or trace.get('called') is not True or trace.get('ok') is not True:
        return ['model_finding_requires_completed_trace']
    reply = trace.get('raw_response')
    if (not isinstance(reply, str) or trace.get('raw_response_truncated') is not False
            or trace.get('response_sha256') != sha256_text(reply)
            or trace.get('request_sha256') != digest(critic_request)):
        return ['model_finding_trace_not_bound']
    replay = review(critic_request, ScriptedLLM(reply))
    if (not replay['llm']['ok'] or replay['llm']['prompt_sha256'] != trace.get('prompt_sha256')
            or {k: v for k, v in replay.items() if k != 'llm'}
            != {k: v for k, v in critic_report.items() if k != 'llm'}):
        return ['model_findings_differ_from_recheck']
    return []


_ARGUMENTS = {}


def base_critic_argument(critic_request):
    """The argument the Critic reviewed: the accepted argument, derived if the request carries a derivation.

    Validated once per distinct request (keyed by its SHA-256); callers get a copy."""
    from drafter.r1v3_generation import validate_accepted_run
    key = digest(critic_request)
    if key not in _ARGUMENTS:
        argument = validate_accepted_run(critic_request['drafter_request'], critic_request['generation_report'])
        if critic_request.get('derivation') is not None:
            argument = apply_derivation(argument, critic_request['derivation'], critic_request['drafter_request'])
        if len(_ARGUMENTS) > 16:
            _ARGUMENTS.clear()
        _ARGUMENTS[key] = argument
    return deepcopy(_ARGUMENTS[key])


def build_request(critic_request, critic_report, *, revision_id, approvals=()):
    """A drafter-revision-request/r1v3/0.1.0 around an unchanged Critic request and report."""
    request = {'schema_version': REQUEST_VERSION, 'revision_id': revision_id,
               'critic_request': critic_request, 'critic_request_sha256': digest(critic_request),
               'critic_report': critic_report, 'critic_report_sha256': digest(critic_report),
               'approvals': list(approvals)}
    issues = request_issues(request)
    if issues:
        raise _error(issues)
    return request


def request_issues(request):
    if not isinstance(request, dict) or set(request) != {'schema_version', 'revision_id', 'critic_request',
                                                         'critic_request_sha256', 'critic_report',
                                                         'critic_report_sha256', 'approvals'}:
        return ['revision_request_fields']
    issues = []
    if request['schema_version'] != REQUEST_VERSION:
        issues.append('revision_request_version')
    if not isinstance(request['revision_id'], str) or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,80}',
                                                                        request['revision_id']):
        issues.append('revision_id')
    if digest(request['critic_request']) != request['critic_request_sha256']:
        issues.append('critic_request_digest_mismatch')
    if digest(request['critic_report']) != request['critic_report_sha256']:
        issues.append('critic_report_digest_mismatch')
    binding = critic_bindings(request['critic_request'], request['critic_report'])
    issues += binding
    if binding:
        return issues
    if request['critic_request'].get('checker_assessments'):
        return issues + ['revision_checker_admission_reverification_unavailable']
    issues += rule_findings_issues(request['critic_request'], request['critic_report'])
    findings = {row['criticism_id']: row for row in request['critic_report']['criticisms']}
    seen = set()
    recheck_model = False
    fields = {'criticism_id', 'decision', 'approver', 'approved_on', 'attestation', 'critic_report_sha256'}
    for index, row in enumerate(request['approvals'] if isinstance(request['approvals'], list) else [None]):
        if not isinstance(row, dict) or set(row) != fields:
            issues.append(f'approval_fields:{index}')
            continue
        finding_id = row['criticism_id']
        if not isinstance(finding_id, str) or finding_id not in findings or finding_id in seen:
            issues.append(f'approval_unknown_or_repeated_finding:{index}')
            continue
        seen.add(finding_id)
        model_finding = findings[finding_id].get('finding_source') != 'deterministic'
        if row['critic_report_sha256'] != request['critic_report_sha256']:
            issues.append(f'approval_report_digest_mismatch:{index}')
        if model_finding and row['decision'] == 'approved':
            recheck_model = True
        if row['decision'] not in ('approved', 'declined') or not isinstance(row['approver'], str) \
                or not row['approver'].strip() \
                or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(row['approved_on'])) \
                or row['attestation'] != APPROVAL_ATTESTATION:
            issues.append(f'approval_incomplete:{index}')
    if not issues and recheck_model:
        issues += model_findings_issues(request['critic_request'], request['critic_report'])
    return issues


def classify(request):
    """[(criticism, status)] for every finding in the report, in report order."""
    report = request['critic_report']
    argument = base_critic_argument(request['critic_request'])
    approvals = {row['criticism_id']: row['decision'] for row in request['approvals']}
    draft = request['critic_request']['drafter_request']
    known = {r['id'] for r in draft['source_package']['rag_source']['records']}
    known |= {a.get('assessment_hash') for a in report.get('checker_admission', []) if isinstance(a, dict)}
    out = []
    for finding in report['criticisms']:
        if finding.get('node_id') is None or finding.get('object_id') is None:
            status = NO_NODE
        else:
            node = _node(argument, finding['object_id'], finding['node_id'])
            rule = finding.get('finding_source') == 'deterministic'
            if node is None:
                status = TARGET_MISSING
            elif node['type'] == 'solution':
                status = EVIDENCE_NODE
            elif not set(finding.get('evidence_ids') or []) <= known:
                status = UNKNOWN_EVIDENCE
            elif rule and finding.get('blocking') is not True:
                status = NOT_BLOCKING
            elif rule and finding.get('human_review_required') is not True:
                status = ACTIONABLE
            else:
                decision = approvals.get(finding['criticism_id'])
                status = (ACTIONABLE if decision == 'approved' else
                          DECLINED_BY_HUMAN if decision == 'declined' else NEEDS_DECISION)
        out.append((finding, status))
    return out


def actionable_findings(request):
    return [f for f, status in classify(request) if status == ACTIONABLE]


# ------------------------------------------------------------------ permitted information

def permitted_information(request):
    """Exactly what both methods (model and template) receive. No human reference label, no method identity."""
    critic_request = request['critic_request']
    draft = critic_request['drafter_request']
    argument = base_critic_argument(critic_request)
    conclusion = argument['argument_bundle']['execution_conclusion']
    config, scope = draft['requirement_configuration'], draft['monitoring_scope']
    graphs = {i['object_id']: i['graph'] for i in argument['argument_bundle']['graphs']}
    findings = []
    for f in actionable_findings(request):
        obj = f['object_id']
        node = _node(argument, obj, f['node_id'])
        backing = conclusion['outcome_backing'][obj]
        findings.append({
            'criticism_id': f['criticism_id'], 'check_id': f['check_id'], 'category': f['category'],
            'category_name': f['category_name'], 'explanation': f['explanation'],
            'suggested_action': f['suggested_action'], 'object_id': obj,
            'evidence_ids': list(f.get('evidence_ids') or []),
            'quoted_text': node['statement'],
            'target_node': {k: node[k] for k in ('id', 'type', 'statement', 'physical_claim')},
            'object_graph': {'nodes': [{k: n[k] for k in ('id', 'type', 'statement', 'physical_claim', 'evidence_id')}
                                       for n in graphs[obj]['nodes']],
                             'edges': deepcopy(graphs[obj]['edges'])},
            'host_object_outcome': conclusion['object_outcomes'][obj],
            'outcome_backing': {'outcome': backing['outcome'], 'citations': list(backing['citations']),
                                'admitted_checker_assessment': backing['checker_assessment'] is not None},
            'evidence_gaps': [g['gap'] for g in draft['evidence_gaps'] if g['object_id'] == obj],
        })
    return {
        'requirement': {'id': config['requirement_id'], 'version': config['requirement_version'],
                        'statement': config['requirement_statement']},
        'execution_id': draft['target_execution']['execution_id'],
        'monitoring_scope': {k: deepcopy(scope[k]) for k in ('domain', 'clock', 'interval')},
        'findings': findings,
        'limitations': list(draft['limitations']),
        'rules': ['Replace only the statement of each finding\'s target node, or decline with a reason.',
                  'Do not change outcomes, evidence, node types, IDs, edges or scope.',
                  'Do not claim safety, a guarantee, or a definite outcome the host has not recorded.'],
    }


def reply_schema(info):
    """JSON schema for the model reply. Decoder-friendly: no counted bounds (see r1v3_generation.decoder_schema)."""
    ids = [f['criticism_id'] for f in info['findings']] or ['none']
    nodes = [f['target_node']['id'] for f in info['findings']] or ['none']
    text = {'type': 'string', 'minLength': 8}
    return {'type': 'object', 'additionalProperties': False, 'required': ['edits', 'declined'], 'properties': {
        'edits': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False,
                                             'required': ['criticism_id', 'node_id', 'statement', 'justification'],
                                             'properties': {'criticism_id': {'enum': ids}, 'node_id': {'enum': nodes},
                                                            'statement': text, 'justification': text}}},
        'declined': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False,
                                                'required': ['criticism_id', 'reason', 'note'],
                                                'properties': {'criticism_id': {'enum': ids},
                                                               'reason': {'enum': list(DECLINE_REASONS)},
                                                               'note': text}}}}}


def prompt_text(prompt_version=None):
    """The system prompt for a registered version; None keeps the module default (PROMPT_PATH)."""
    if prompt_version is None:
        return PROMPT_PATH.read_text(encoding='utf-8')
    if prompt_version not in PROMPT_FILES:
        raise ContractError(['unknown_revision_prompt_version:' + str(prompt_version)])
    return (Path(__file__).resolve().parent / 'prompts' / PROMPT_FILES[prompt_version]).read_text(encoding='utf-8')


def messages(info, prompt_version=None):
    return [{'role': 'system', 'content': prompt_text(prompt_version)},
            {'role': 'user', 'content': canonical(info).decode('utf-8')}]


# ------------------------------------------------------------------ methods

class TemplateMethod:
    """Fixed wording per node type. Uses only the permitted information."""
    name, version, kind = 'r1v3-statement-templates', '0.1.0', 'deterministic'

    def propose(self, info):
        start, end = info['monitoring_scope']['interval']
        edits, declined, first = [], [], {}
        for f in info['findings']:
            obj, node, outcome = f['object_id'], f['target_node'], f['host_object_outcome']
            if (obj, node['id']) in first:
                declined.append({'criticism_id': f['criticism_id'], 'reason': 'no_justified_edit',
                                 'note': 'Answered by the edit for ' + first[(obj, node['id'])] + ' on the same node.'})
                continue
            first[(obj, node['id'])] = f['criticism_id']
            state = 'remains unresolved' if outcome == P.INSUFFICIENT else f'is recorded by the host as {outcome}'
            if node['physical_claim']:
                text = (f'Whether {obj} met R1 during saved frames {start} to {end} is not established by the '
                        f'reviewed evidence; the host outcome {state}.')
            else:
                text = (f'This {node["type"]} does not by itself establish R1 for {obj}; for saved frames {start} '
                        f'to {end} the outcome {state}.')
            edits.append({'criticism_id': f['criticism_id'], 'node_id': node['id'], 'statement': text,
                          'justification': 'Fixed template: replaces the flagged wording with the host outcome.'})
        reply = {'edits': edits, 'declined': declined}
        return {'status': 'ok', 'reply': reply, 'text': json.dumps(reply, sort_keys=True), 'trace': None}


class ModelMethod:
    """One call to the configured OpenAI-compatible endpoint (drafter.llm), constrained by reply_schema."""
    kind = 'model'

    def __init__(self, config, prompt_version=None):
        if prompt_version is not None and prompt_version not in PROMPT_FILES:
            raise ContractError(['unknown_revision_prompt_version:' + str(prompt_version)])
        self.config, self.prompt_version = config, prompt_version
        self.name, self.version = config.model_id, config.model_revision or 'unpinned'

    def propose(self, info):
        from dataclasses import asdict
        from drafter.llm import LocalModelClient
        client = LocalModelClient(self.config)
        sent, schema = messages(info, self.prompt_version), reply_schema(info)
        trace = {'prompt_version': self.prompt_version or PROMPT_VERSION, 'messages': sent, 'prompt_sha256': digest(sent),
                 'json_schema': schema, 'configuration': self.config.public_settings(), 'discovery': None,
                 'completion': None}
        discovery = client.discover_models()
        trace['discovery'] = asdict(discovery)
        if discovery.status != 'ok' or not discovery.configured_model_available:
            return {'status': 'missing', 'reply': None, 'trace': trace,
                    'error': discovery.error_code or 'configured_model_unavailable'}
        completion = client.complete(sent, schema, schema_name='revision_r1v3_reply')
        trace['completion'] = asdict(completion)
        if completion.status != 'ok' or completion.response_redacted:
            return {'status': 'missing', 'reply': None, 'trace': trace,
                    'error': completion.error_code or 'completion_failed'}
        return {'status': 'ok', 'reply': completion.parsed_json, 'text': completion.text, 'trace': trace}


class ReplayMethod:
    """Re-reads a saved model reply (for verification). Never contacts a model."""
    kind = 'model'

    def __init__(self, name, version, text, trace=None):
        self.name, self.version, self.text, self.trace = name, version, text, trace

    def propose(self, info):
        if self.trace is not None:  # a saved model trace: mirror ModelMethod exactly
            completion = self.trace.get('completion')
            if completion is None or completion.get('status') != 'ok' or completion.get('response_redacted'):
                return {'status': 'missing', 'reply': None, 'trace': self.trace, 'error': 'no_usable_saved_completion'}
        if self.text is None:
            return {'status': 'missing', 'reply': None, 'trace': self.trace, 'error': 'no_saved_reply'}
        try:
            reply = strict_loads(self.text)
        except ValueError:
            return {'status': 'unparseable', 'reply': None, 'text': self.text, 'trace': self.trace}
        return {'status': 'ok', 'reply': reply, 'text': self.text, 'trace': self.trace}


class ScriptedMethod(ReplayMethod):
    """Test input: a fixed reply passed through the same checks as a model reply."""
    def __init__(self, reply):
        text = reply if isinstance(reply, str) else json.dumps(reply)
        super().__init__('scripted-test-reply', '0', text)
        self.kind = 'scripted'


# ------------------------------------------------------------------ revise

def revise(request, method):
    """One revision round. Returns a drafter-revision-result/r1v3/0.1.0; raises ContractError on bad input."""
    issues = request_issues(request)
    if issues:
        raise _error(issues)
    critic_request = request['critic_request']
    draft = critic_request['drafter_request']
    base_argument = base_critic_argument(critic_request)
    accepted = critic_request['generation_report']['argument']
    classes = classify(request)
    info = permitted_information(request)
    result = {
        'schema_version': RESULT_VERSION, 'revision_id': request['revision_id'],
        'revision_request_sha256': digest(request), 'critic_request_sha256': request['critic_request_sha256'],
        'critic_report_sha256': request['critic_report_sha256'],
        'method': {'name': method.name, 'version': method.version, 'kind': method.kind},
        'permitted_information_sha256': digest(info),
        'findings': [{'criticism_id': f['criticism_id'], 'check_id': f.get('check_id'),
                      'category': f.get('category'), 'object_id': f.get('object_id'),
                      'node_id': f.get('node_id'), 'status': status} for f, status in classes],
        'status': None, 'reply_status': None, 'raw_reply_sha256': None, 'trace': None,
        'edits': [], 'declined': [], 'refused': [], 'validation': None, 'derivation': None,
        'base_argument_sha256': digest(base_argument), 'revised_argument_sha256': None,
        'outcomes_changed': False, 'safety_claim_verified': False,
    }
    if not info['findings']:
        result.update(status='skipped_no_actionable_findings', reply_status='not_called')
        return result
    proposal = method.propose(info)
    result['trace'] = proposal.get('trace')
    result['reply_status'] = proposal['status']
    if proposal.get('text') is not None:
        result['raw_reply_sha256'] = sha256_text(proposal['text'])
    if proposal['status'] != 'ok':
        result['status'] = 'missing' if proposal['status'] == 'missing' else 'invalid_unparseable'
        return result
    reply = proposal['reply']
    from jsonschema import Draft202012Validator
    if not Draft202012Validator(reply_schema(info)).is_valid(reply):
        result['status'] = 'invalid_malformed'
        return result
    by_id = {f['criticism_id']: f for f in info['findings']}
    answered, refused, edits, nodes = [], [], [], set()
    for edit in reply['edits']:
        finding = by_id[edit['criticism_id']]
        reasons = []
        if edit['node_id'] != finding['target_node']['id']:
            reasons.append('edit_not_on_finding_target')
        if (finding['object_id'], edit['node_id']) in nodes:
            reasons.append('node_edited_twice')
        nodes.add((finding['object_id'], edit['node_id']))
        reasons += statement_issues(edit['statement'], finding['target_node']['statement'],
                                    finding['host_object_outcome'])
        answered.append(edit['criticism_id'])
        row = {'criticism_id': edit['criticism_id'], 'object_id': finding['object_id'], 'node_id': edit['node_id'],
               'before': finding['target_node']['statement'], 'after': edit['statement'],
               'justification': edit['justification']}
        (refused if reasons else edits).append({**row, 'reasons': reasons} if reasons else row)
    for decline in reply['declined']:
        answered.append(decline['criticism_id'])
        result['declined'].append(deepcopy(decline))
    if sorted(answered) != sorted(by_id):
        result.update(status='invalid_findings_not_answered_once', edits=edits, refused=refused)
        return result
    result['refused'] = refused
    if refused:
        result.update(status='invalid_edit_refused', edits=edits)
        return result
    if not edits:
        result['status'] = 'abstained'
        return result
    prior = deepcopy(critic_request['derivation']['edits']) if critic_request.get('derivation') else []
    planted = bool(critic_request.get('derivation') and critic_request['derivation']['planted_defect_fixture'])
    derivation = {
        'schema_version': DERIVATION_VERSION, 'derivation_id': request['revision_id'],
        'base_argument_sha256': digest(accepted), 'planted_defect_fixture': planted,
        'edits': prior + [{'kind': 'revision', 'source_id': request['revision_id'],
                           'criticism_ids': [e['criticism_id']], 'object_id': e['object_id'],
                           'node_id': e['node_id'], 'before': e['before'], 'after': e['after'],
                           'method': deepcopy(result['method'])} for e in edits]}
    try:
        revised = apply_derivation(accepted, derivation, draft)
    except ContractError as error:
        result.update(status='invalid_validation_failed', edits=edits, validation={'passed': False,
                                                                                    'issues': error.issues})
        return result
    changes = argument_changes(base_argument, revised)
    allowed = {(e['object_id'], e['node_id'], f) for e in edits for f in ('statement', 'provenance')}
    unexpected = [c for c in changes if c not in allowed]
    before_c = base_argument['argument_bundle']['execution_conclusion']
    after_c = revised['argument_bundle']['execution_conclusion']
    result.update(status='revised' if not unexpected else 'invalid_validation_failed', edits=edits,
                  derivation=derivation, revised_argument_sha256=digest(revised),
                  outcomes_changed=before_c != after_c,
                  validation={'passed': not unexpected and before_c == after_c,
                              'r1v3_argument_validation': 'passed', 'changed_nodes': [list(c[:2]) for c in changes
                                                                                     if isinstance(c, tuple)],
                              'unexpected_changes': [str(c) for c in unexpected]})
    if before_c != after_c:
        result['status'] = 'invalid_validation_failed'
    if result['status'] != 'revised':  # an invalid result never carries a usable derivation
        result.update(derivation=None, revised_argument_sha256=None)
    return result


def derived_critic_request(critic_request, derivation):
    """The Critic request for a derived argument: same Drafter request and generation report, new derivation."""
    base_id = critic_request['generation_report']['run_id'] + ':critic'
    return {'schema_version': CRITIC_REQUEST_VERSION, 'request_id': base_id + ':' + derivation['derivation_id'],
            'drafter_request': critic_request['drafter_request'],
            'generation_report': critic_request['generation_report'], 'derivation': derivation,
            'checker_assessments': deepcopy(critic_request['checker_assessments'])}


# ------------------------------------------------------------------ second Critic

def fingerprint(finding):
    return (finding.get('check_id'), finding.get('category'), finding.get('object_id'), finding.get('node_id'))


def followup(revision_request, result, second_request, second_report):
    """Did the revision fix what it answered, add a problem, keep scope and evidence? Facts, not a correctness label."""
    first_request, first_report = revision_request['critic_request'], revision_request['critic_report']
    issues = critic_bindings(second_request, second_report)
    if second_report.get('review_status') != 'completed':
        issues.append('second_critic_review_incomplete')
    if result['status'] != 'revised':
        issues.append('followup_requires_revised_result')
    if result.get('revision_request_sha256') != digest(revision_request):
        issues.append('revision_result_not_for_this_request')
    if result['status'] == 'revised' and second_request != derived_critic_request(first_request, result['derivation']):
        issues.append('second_critic_request_not_for_this_revision')
    if issues:
        raise _error(issues)
    base = base_critic_argument(first_request)
    revised = base_critic_argument(second_request)
    if (result.get('revised_argument_sha256') != digest(revised)
            or (second_report.get('provenance') or {}).get('critic_argument_bundle_sha256')
            != digest(revised['argument_bundle'])):
        raise _error(['second_critic_argument_digest_mismatch'])
    first = {fingerprint(f)[1:] for f in first_report['criticisms']}
    second = {fingerprint(f)[1:]: f for f in second_report['criticisms']}
    answered = {c for e in result['edits'] for c in [e['criticism_id']]}
    targets = []
    for f in first_report['criticisms']:
        if f['criticism_id'] in answered:
            still = fingerprint(f)[1:] in second
            targets.append({'criticism_id': f['criticism_id'], 'fingerprint': list(fingerprint(f)),
                            'still_flagged': still})
    new = [deepcopy(f) for key, f in second.items() if key not in first]
    changes = argument_changes(base, revised)
    allowed = {(e['object_id'], e['node_id'], k) for e in result['edits'] for k in ('statement', 'provenance')}
    b, r = base['argument_bundle'], revised['argument_bundle']
    scope = {
        'requirement_and_evidence_unchanged': second_request['drafter_request'] == first_request['drafter_request'],
        'generation_report_unchanged': second_request['generation_report'] == first_request['generation_report'],
        'object_roster_and_execution_unchanged': (b['protected_objects'], b['execution_id']) == (
            r['protected_objects'], r['execution_id']),
        'outcomes_and_backing_unchanged': b['execution_conclusion'] == r['execution_conclusion'],
        'graph_structure_unchanged': [[(n['id'], n['type'], n['evidence_id'], n['scope']) for n in i['graph']['nodes']]
                                      + i['graph']['edges'] for i in b['graphs']] == [
            [(n['id'], n['type'], n['evidence_id'], n['scope']) for n in i['graph']['nodes']] + i['graph']['edges']
            for i in r['graphs']],
        'only_answered_statements_changed': all(c in allowed for c in changes),
    }
    return {
        'schema_version': FOLLOWUP_VERSION, 'revision_id': result['revision_id'],
        'second_critic_request_sha256': digest(second_request), 'second_critic_report_sha256': digest(second_report),
        'second_critic_status': second_report['review_status'],
        'answered_findings': targets,
        'all_answered_findings_resolved': bool(targets) and not any(t['still_flagged'] for t in targets),
        'new_findings': [{'criticism_id': f['criticism_id'], 'fingerprint': list(fingerprint(f)),
                          'explanation': f.get('explanation')} for f in new],
        'new_problem_flagged_by_second_critic': bool(new),
        'scope_checks': scope, 'scope_and_evidence_preserved': all(scope.values()),
        'note': ('Second-Critic results are signals, not correctness labels. A finding no longer raised does not '
                 'show the revised text is correct; human review decides that.'),
        'safety_claim_verified': False,
    }

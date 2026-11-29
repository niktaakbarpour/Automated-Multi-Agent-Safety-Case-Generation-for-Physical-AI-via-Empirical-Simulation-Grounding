"""Semantic review of validated R1 v3 graphs with scoped, checked citations."""

from pathlib import Path
import re

from evaluation.r1_v4.evidence_registry_gsn.models import VALIDATION
from evaluation.r1_v4.provenance import strict_loads

from . import contract as K, llm as L, schema
from .checks import finding

PROMPT_VERSION = 'critic-r1v3-prompt/0.1.0'
PROMPT_PATH = Path(__file__).with_name('prompts') / 'critic_r1v3_v1.md'
CITABLE_RECORD_STATUSES = VALIDATION - K.UNUSABLE_RECORD_STATUSES
FINDING_SCHEMA = {
    **L.FINDING_SCHEMA,
    'required': [
        'category', 'object_id', 'node_id', 'claim_quote', 'explanation', 'evidence_ids', 'suggested_action',
    ],
    'properties': {
        **L.FINDING_SCHEMA['properties'],
        'category': {'enum': sorted(set(K.CATEGORIES) - {'C01', 'C11'})},
        'claim_quote': {'type': 'string', 'minLength': 1},
    },
}


def _prompt_view(draft, bundle, object_reviews, assessments, deterministic):
    config = draft['requirement_configuration']
    monitoring = draft['monitoring_scope']
    eligible_ids = set(draft['evidence']['graph_eligible_evidence_ids'])
    evidence = {
        row['id']: {
            key: row.get(key) for key in
            ('object_id', 'kind', 'measurement_type', 'interval', 'validation_status')
        }
        for row in draft['source_package']['rag_source']['records']
        if (row['id'] in eligible_ids and row.get('clock') == monitoring['clock']
            and row.get('domain') == monitoring['domain']
            and isinstance(row.get('validation_status'), str)
            and row['validation_status'] in CITABLE_RECORD_STATUSES
            and all(type(frame) is int for frame in row['interval'])
            and row['id'] == K.record_content_id(row)
            and row.get('kind') in ('raw_measurement', 'derived_measurement'))
    }
    admitted = {
        row['assessment_hash']: {
            'object_id': row['scope']['object_id'],
            'frame_interval': row['scope']['frame_interval'],
            'coverage': row['coverage'],
            **row['conclusion'],
        }
        for row in assessments if row['admission_status'] == 'admitted'
    }
    return {
        'requirement': {key: config[key] for key in ('requirement_id', 'requirement_version', 'requirement_statement')},
        'execution_id': bundle['execution_id'],
        'monitoring_scope': monitoring,
        'graphs': [{
            'object_id': item['object_id'],
            'nodes': [{**{key: node.get(key) for key in L.NODE_FIELDS},
                       'interval': node['scope']['interval']} for node in item['graph']['nodes']],
            'edges': item['graph']['edges'],
        } for item in bundle['graphs']],
        'execution_conclusion': {key: bundle['execution_conclusion'][key]
                                 for key in ('statement', 'claimed_outcome', 'object_outcomes')},
        'object_reviews': object_reviews,
        'evidence_records': evidence,
        'admitted_checker_assessments': admitted,
        'evidence_gaps': [{'object_id': gap['object_id'], 'gap': gap['gap']} for gap in draft['evidence_gaps']],
        'already_found': [{key: row[key] for key in ('category', 'object_id', 'node_id', 'explanation')}
                          for row in deterministic],
    }


def _parse_reply(text):
    reply = text.strip()
    thought = L._THINK.match(reply)
    if thought:
        reply = reply[thought.end():].strip()
    fenced = re.fullmatch(r'```(?:json)?\s*\n(.*?)\n```', reply, re.S)
    result = strict_loads(fenced[1] if fenced else reply)
    if not isinstance(result, dict) or set(result) != {'findings'}:
        raise ValueError('Expected a JSON object with only a findings list.')
    return result


def _rejection_reason(row, view, nodes, objects):
    problems = schema.errors(row, FINDING_SCHEMA, limit=3)
    if problems:
        return 'Invalid finding format: ' + '; '.join(problems)
    object_id, node_id, quote = row['object_id'], row['node_id'], row['claim_quote']
    if not all(row[key].strip() for key in ('claim_quote', 'explanation', 'suggested_action')):
        return 'The quoted statement, explanation and suggested action must be nonempty.'
    if object_id is None and node_id is None:
        statement = view['execution_conclusion']['statement']
        interval = view['monitoring_scope']['interval']
    else:
        node = nodes.get((object_id, node_id))
        if node is None:
            return 'The named node does not exist in the named object graph.'
        statement, interval = node['statement'], node['interval']
    if quote != statement:
        return 'The quotation does not match the exact statement of the named target.'

    records, admitted = view['evidence_records'], view['admitted_checker_assessments']
    for ref in row['evidence_ids']:
        binding = records.get(ref) or admitted.get(ref)
        if binding is None:
            return 'The evidence ID is not a citable record or independently admitted assessment.'
        if object_id is not None and binding['object_id'] != object_id:
            return 'The evidence is bound to a different object.'
        start, end = binding['interval'] if ref in records else binding['frame_interval']
        if end < interval[0] or start > interval[1]:
            return 'The evidence is outside the named target’s saved-frame interval.'
        if row['category'] == 'C07' and ref in admitted and binding['outcome'] == 'violation':
            witness = binding['witness_event']
            if (witness is None or interval[0] > max(start, witness['interval'][0])
                    or witness['interval'][1] > interval[1]):
                return 'The admitted fall witness is outside the named target’s saved-frame interval.'
    if row['category'] == 'C07':
        review = objects.get(object_id)
        if (review is None or review['assessment_conflict'] or not review['verified_checker_outcome']
                or not any(ref in admitted for ref in row['evidence_ids'])):
            return 'A contradiction requires an independently admitted Checker outcome for the same object.'
    return None


def _screen(rows, view, deterministic):
    nodes = {(graph['object_id'], node['id']): node for graph in view['graphs'] for node in graph['nodes']}
    objects = {row['object_id']: row for row in view['object_reviews']}
    seen = {(row['object_id'], row['node_id'], row['category']) for row in deterministic}
    accepted, rejected = [], []
    for row in rows:
        reason = _rejection_reason(row, view, nodes, objects)
        if reason is None:
            key = (row['object_id'], row['node_id'], row['category'])
            if key in seen:
                reason = 'A finding already covers this category and target.'
        if reason is not None:
            rejected.append({'reason': reason, 'finding': row})
            continue
        seen.add(key)
        accepted.append(finding(
            'LLM', row['category'], f"Quoted statement: {row['claim_quote']}\n{row['explanation'].strip()}",
            row['suggested_action'].strip(), severity=row.get('severity', 'medium'), blocking=False,
            object_id=row['object_id'], node_id=row['node_id'], evidence_ids=row['evidence_ids'],
            requirement_refs=[view['requirement']['requirement_version']], source='llm_proposed',
            human_review_required=True,
        ))
    return accepted, rejected


def run(backend, request, bundle, object_reviews, assessments, deterministic):
    """Send a compact view of the validated argument and screen the model's proposals."""
    def prepare():
        nonlocal view
        view = _prompt_view(request['drafter_request'], bundle, object_reviews, assessments, deterministic)
        return PROMPT_PATH.read_text(encoding='utf-8'), 'Review this argument. Input JSON:\n' + K.canonical(view).decode()

    view = None
    return L.run_once(
        backend, request, prompt_version=PROMPT_VERSION, prepare=prepare, parse_reply=_parse_reply,
        screen_findings=lambda rows: _screen(rows, view, deterministic),
    )

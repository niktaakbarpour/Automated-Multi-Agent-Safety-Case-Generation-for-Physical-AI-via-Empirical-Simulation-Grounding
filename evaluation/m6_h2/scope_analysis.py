"""Post-hoc RQ3 scope analysis. Run from the repository root with python -m."""
import csv
import hashlib
import json
from pathlib import Path

from evaluation.m6_h2.scope_review import review

SOURCE = Path(__file__).resolve().parents[1] / 'm4_20261127/rq3/mutations'


def audit_prompts(labels):
    """Link model inputs to saved responses and the original PR34 scoring rows."""
    experiment = SOURCE.parent / 'experiment'
    run = experiment / 'real_run_20261122T142300Z'
    targets = {r['case_id']: r['expected_location'] for r in labels
               if r['mutation_operator'] == 'M3'}
    with (run / 'scored_pr34_20261123/RQ3_PER_CASE_RESULTS.csv').open(encoding='utf-8') as f:
        scores = {r['run_id']: r for r in csv.DictReader(f) if r['case_id'] in targets}
    with (run / 'RQ3_RESPONSES.jsonl').open(encoding='utf-8') as f:
        hashes = {r['run_id']: r['user_sha256'] for r in map(json.loads, f)}
    expected = {f'{case}:{condition}:r{repeat}' for case in targets
                for condition in 'TRC' for repeat in range(1, 4)}
    seen = set()
    with (experiment / 'batch/requests.jsonl').open(encoding='utf-8') as f:
        for row in map(json.loads, f):
            case = row['case_id']
            if case not in targets:
                continue
            key = row['run_id']
            user = row['user']
            if key != f"{case}:{row['condition']}:r{row['repeat']}" or scores[key]['status'] != 'valid':
                raise ValueError('Incorrect run binding or invalid response: ' + key)
            if key in seen or hashlib.sha256(user.encode()).hexdigest() != hashes[key]:
                raise ValueError('Duplicate or unbound request: ' + key)
            seen.add(key)
            view = json.loads(user.split('\n', 1)[1])
            original = json.loads((SOURCE / 'cases' / (case + '.critic_request.json')).read_text(
                encoding='utf-8'))
            for field in ('protected_objects', 'monitored_interval'):
                if view['evaluation_context'][field] != original['evaluation_context'][field]:
                    raise ValueError('Scope missing or changed: ' + key)

            def target_text(graphs):
                return [n['statement'] for g in graphs if g['object_id'] == targets[case]['object_id']
                        for n in g.get('graph', g)['nodes'] if n['id'] == targets[case]['node_id']]

            text = target_text(view['graphs'])
            if len(text) != 1 or text != target_text(original['argument_bundle']['graphs']):
                raise ValueError('Target statement missing or changed: ' + key)
    if seen != set(scores) or seen != expected or len(targets) != 3:
        raise ValueError('Incomplete historical comparison')
    return {
        'scope_and_target_visible': len(seen),
        'no_raw_findings': sum(int(r['n_raw_findings']) == 0 for r in scores.values()),
        'accepted_target_categories': [r['target_categories'] for r in scores.values()
                                       if r['target_hit'] == '1'],
        'model_detections': sum(int(r['detected']) for r in scores.values()),
    }


def main():
    labels = json.loads((SOURCE / 'gold_labels.json').read_text(encoding='utf-8'))
    results = []
    for label in labels:
        if label['stratum'] != 'semantic':
            continue
        case_id = label['case_id']
        path = SOURCE / 'cases' / (case_id + '.critic_request.json')
        findings = review(json.loads(path.read_text(encoding='utf-8')))
        target = label['expected_location']
        hits = [f for f in findings if target and
                f['object_id'] == target['object_id'] and f['node_id'] == target['node_id']
                and f['category'] in label['acceptable_model_categories']]
        results.append(dict(case=case_id, operator=label['mutation_operator'],
                            clean=label['case_type'] == 'clean_control',
                            detected=bool(hits), extra=len(findings) - len(hits),
                            findings=findings))

    scope = [r for r in results if r['operator'] == 'M3']
    controls = [r for r in results if r['clean']]
    print(json.dumps({
        'analysis': 'retrospective M6 scope rule only, one observation per argument',
        'historical_model_audit': audit_prompts(labels),
        'scope_cases': len(scope), 'scope_detected': sum(r['detected'] for r in scope),
        'controls': len(controls),
        'flagged_controls': sum(bool(r['findings']) for r in controls),
        'off_target_findings': sum(r['extra'] for r in results),
        'cases': results,
    }, indent=2))


if __name__ == '__main__':
    main()

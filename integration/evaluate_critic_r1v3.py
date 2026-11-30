"""Prepare and summarize human evaluation of the saved Task 8B Critic outputs."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

from critic.llm import OpenAICompatibleLLM
from drafter.llm import FrozenLocalModelConfig
from drafter.revision import r1v3 as revision
from evaluation.r1_v4.provenance import digest, strict_loads
from integration import revision_r1v3 as runner
from integration.orchestrator import OrchestrationError, _atomic_new_or_identical


PACKET_VERSION = 'task8b-critic-evaluation-packet/0.1.0'
REVIEW_VERSION = 'task8b-critic-human-review/0.1.0'
DIMENSIONS = ('finding_valid', 'evidence_correct', 'target_correct', 'scope_correct',
              'unsupported_objection', 'actionable')
ANSWERS = {'yes', 'no', 'uncertain', 'not_applicable'}
EXPECTED = {'genuine': (42,), 'planted': (42, 43, 44)}
REVISION_CONFIG = runner.FIXTURE.with_name('QWEN3_32B_REVISION_MODEL_CONFIG.json')


def read(path):
    return strict_loads(path.read_text(encoding='utf-8'))


def file_digest(path):
    return sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_source(root, execution_commit):
    require(re.fullmatch(r'[0-9a-f]{40}', execution_commit), 'Supply the full Hestia execution commit.')
    recorded = (root / 'SOURCE_COMMIT_AND_TREE.txt').read_text(encoding='utf-8').split()
    tree = subprocess.check_output(['git', 'rev-parse', f'{execution_commit}^{{tree}}'],
                                   cwd=runner.ROOT, text=True, stderr=subprocess.PIPE).strip()
    require(recorded == [execution_commit, tree], 'The recorded source commit or tree differs from the expected run.')
    return tree


def execution_file(commit, path):
    text = subprocess.check_output(['git', 'show', f'{commit}:{path.as_posix()}'],
                                  cwd=runner.ROOT, text=True, stderr=subprocess.PIPE)
    return strict_loads(text)


def critic_settings(report, pinned):
    settings = runner._completed_model_settings(report)
    # The runbook permits an alternate local endpoint port within the same run.
    endpoint = FrozenLocalModelConfig.from_mapping({
        **pinned, 'base_url': settings['base_url'],
    }).base_url
    expected = OpenAICompatibleLLM(
        base_url=endpoint, model=pinned['model_id'], temperature=0.6, max_tokens=8192,
        extra_body={'response_format': {'type': 'json_object'},
                    'chat_template_kwargs': {'enable_thinking': False}},
    ).settings()
    require(settings == expected, 'Completed first Critic settings differ from the Hestia runbook.')
    return settings


def observe_report(request, path):
    if not path.is_file():
        return None, {'status': 'missing'}
    require(request is not None, f'Report has no matching request: {path.name}')
    report = read(path)
    require(isinstance(report, dict) and report.get('review_status') in (
        'completed', 'completed_llm_failed', 'rejected_invalid_input',
    ), f'Unrecognized Critic report status: {path.name}')
    receipt = {'status': report['review_status'], 'file_sha256': file_digest(path)}
    if report['review_status'] != 'completed':
        if report['review_status'] == 'completed_llm_failed':
            issues = revision.critic_bindings(request, report)
            require(not issues, f'Failed report has an invalid request binding: {issues}')
        receipt['status_detail'] = report.get('status_detail')
        return None, receipt
    return report, receipt


def review_item(case, stage, item_id, report_path, root, request, report):
    draft = request['drafter_request']
    argument = revision.base_critic_argument(request)
    bundle = argument['argument_bundle']
    targets = {(g['object_id'], n['id']): n['statement'] for g in bundle['graphs'] for n in g['graph']['nodes']}
    findings = []
    for finding in report['criticisms']:
        key = finding['object_id'], finding['node_id']
        text = bundle['execution_conclusion']['statement'] if key == (None, None) else targets.get(key)
        findings.append({**finding, 'target_statement': text})
    return {
        'item_id': item_id, 'case': case, 'stage': stage,
        'report_path': report_path.relative_to(root).as_posix(), 'report_sha256': digest(report),
        'argument_sha256': digest(argument),
        'requirement': {key: draft['requirement_configuration'][key] for key in (
            'requirement_id', 'requirement_version', 'requirement_statement',
        )},
        'execution_id': bundle['execution_id'], 'monitoring_scope': draft['monitoring_scope'],
        'graphs': bundle['graphs'],
        'execution_statement': bundle['execution_conclusion']['statement'],
        'object_outcomes': bundle['execution_conclusion']['object_outcomes'],
        'graph_eligible_evidence_ids': draft['evidence']['graph_eligible_evidence_ids'],
        'checker_admission': report['checker_admission'], 'evidence_gaps': report['drafter_evidence_gaps'],
        'critic_object_reviews': report['object_reviews'],
        'critic_outcomes': report['summary'],
        'unresolved_concerns': report['unresolved_concerns'],
        'critic_model_settings': report['llm']['settings'],
        'criticisms': findings, 'rejected_proposal_count': len(report['rejected_llm_findings']),
    }


def start_case(root, case, request, report, argument, pinned):
    folder = root / case / 'first'
    expected = runner.first_critic_request(case, request, report, argument)
    request_path = folder / 'CRITIC_REQUEST_1.json'
    received = read(request_path) if request_path.is_file() else None
    require(received is None or received == expected, f'{case}: first request differs from the bound Task 8A input.')
    report_path = folder / 'CRITIC_REPORT_1.json'
    first_report, status = observe_report(received, report_path)
    item = None
    if first_report is not None:
        objects = request['requirement_configuration']['protected_objects']
        runner.validate_saved_critic_report(received, first_report, objects)
        critic_settings(first_report, pinned)
        item = review_item(case, 'first', f'{case}/first', report_path, root, received, first_report)
    path = folder / 'APPROVALS.json'
    approvals = None
    if path.is_file():
        require(first_report is not None, f'{case}: decisions supplied without a completed first-Critic report.')
        approvals = read(path)
        require(isinstance(approvals, list), f'{case}: expected a list of decisions.')
        revision.build_request(received, first_report, revision_id=case + '-revision-1', approvals=approvals)
        status['approvals_sha256'] = digest(approvals)
    status['approval_file_present'] = approvals is not None
    return first_report, approvals, status, item


def read_run(folder, case, execution_commit, kind):
    manifest = read(folder / 'RUN_MANIFEST.json')
    source = manifest['source_snapshot']
    require(source['commit'] == execution_commit and source['working_tree_dirty'] is False
            and type(source['changed_file_count']) is int and source['changed_file_count'] == 0
            and source['working_tree_changes_sha256'] == digest({}),
            f'{folder.name}: run must come from the clean, recorded execution checkout.')
    require(manifest['case'] == case and manifest['method']['kind'] == kind,
            f'{folder.name}: unexpected case or Revision method.')
    issues = runner.verify(folder, allow_other_source=True)
    require(not issues, f'{folder.name}: Revision run failed replay: {issues}')
    return manifest


def describe_run(folder, root, manifest):
    return {'run_path': folder.relative_to(root).as_posix(), 'case': manifest['case'],
            'seed': (manifest['model_configuration'] or {}).get('seed'),
            'revision_method': manifest['method'], 'revision_inference': manifest['model_inference'],
            'stages': manifest['stages'], 'manifest_file_sha256': file_digest(folder / 'RUN_MANIFEST.json')}


def collect_run(root, folder, case, execution_commit, first_report, approvals, pinned):
    if not (folder / 'RUN_MANIFEST.json').is_file():
        return {'run_path': folder.relative_to(root).as_posix(), 'case': case, 'status': 'manifest_missing'}, None
    require(first_report is not None and approvals is not None,
            f'{folder.name}: preserve the completed first report and its decisions with the run.')
    manifest = read_run(folder, case, execution_commit, 'model')
    result = describe_run(folder, root, manifest)
    require(type(result['seed']) is int and result['seed'] in EXPECTED[case],
            f'{folder.name}: unexpected Revision seed.')
    expected_config = {**pinned, 'seed': result['seed'], 'base_url': first_report['llm']['settings']['base_url']}
    require(digest(manifest['model_configuration']) == digest(expected_config),
            f'{folder.name}: Revision configuration differs from the pinned settings or first Critic endpoint.')
    bound = read(folder / 'REVISION_REQUEST.json')
    require(bound['critic_report'] == first_report and bound['approvals'] == approvals,
            f'{folder.name}: first report or approval decisions differ from the saved first pass.')

    second_dir = folder / 'model-second'
    report_path = second_dir / 'CRITIC_REPORT_2_MODEL.json'
    followup_path = second_dir / 'FOLLOWUP_MODEL.json'
    revision_result = read(folder / 'REVISION_RESULT.json')
    result['revision_findings'] = revision_result['findings']
    if manifest['stages']['revision'] != 'revised':
        require(not report_path.exists() and not followup_path.exists(), f'{folder.name}: unexpected second pass.')
        result['model_second'] = {'status': 'not_applicable'}
        return result, None

    request = read(folder / 'CRITIC_REQUEST_2.json')
    report, status = observe_report(request, report_path)
    result['model_second'] = status
    if report is None:
        require(not followup_path.exists(), f'{folder.name}: follow-up has no completed second report.')
        return result, None
    computed = runner.confirmed_second_critic_followup(folder, report, require_model_review=True)
    if followup_path.is_file():
        require(read(followup_path) == computed, f'{folder.name}: the saved model follow-up differs from replay.')
    result['model_followup_saved'] = followup_path.is_file()
    result['model_followup'] = {
        key: computed[key] for key in ('scope_and_evidence_preserved', 'answered_findings', 'new_findings')
    }
    item = review_item(case, 'second', result['run_path'], report_path, root, request, report)
    return result, item


def collect(run_root, execution_commit):
    tree = verify_source(run_root, execution_commit)
    pinned = FrozenLocalModelConfig.from_mapping(execution_file(execution_commit, REVISION_CONFIG)).public_settings()
    request, report, argument = runner.load_inputs()
    packet = {
        'schema_version': PACKET_VERSION, 'execution_commit': execution_commit, 'execution_tree': tree,
        'expected_revision_seeds': EXPECTED, 'first_passes': {}, 'revision_runs': [], 'reports': [],
        'planted_defect': {key: runner.PLANTED[key] for key in ('object_id', 'node_id', 'after')},
        'scope': 'Task 8B integration. Genuine and planted cases are separate. The RQ4 experiment is separate.',
    }
    for case, seeds in EXPECTED.items():
        first, approvals, first_status, item = start_case(run_root, case, request, report, argument, pinned)
        packet['first_passes'][case] = first_status
        if item is not None:
            packet['reports'].append(item)
        observed = set()
        case_dir = run_root / case
        for folder in sorted(case_dir.iterdir()) if case_dir.is_dir() else ():
            if not folder.is_dir() or folder.name == 'first':
                continue
            run, item = collect_run(run_root, folder, case, execution_commit, first, approvals, pinned)
            packet['revision_runs'].append(run)
            if 'seed' in run:
                observed.add(run['seed'])
            if item is not None:
                packet['reports'].append(item)
        first_status['missing_planned_revision_seeds'] = sorted(set(seeds) - observed)

    baseline = run_root / 'planted-template'
    if (baseline / 'RUN_MANIFEST.json').is_file():
        manifest = read_run(baseline, 'planted', execution_commit, 'deterministic')
        approved = execution_file(execution_commit, runner.FIXTURE.with_name('PLANTED_FINDING_APPROVAL.json'))
        require(read(baseline / 'REVISION_REQUEST.json')['approvals'] == approved,
                'The deterministic baseline must use the checked-in planted approval.')
        packet['template_baseline'] = describe_run(baseline, run_root, manifest)
    else:
        packet['template_baseline'] = {'status': 'missing'}
    return packet


def blank_review(packet):
    reports = []
    for report in packet['reports']:
        findings = [{'criticism_id': finding['criticism_id'], **dict.fromkeys(DIMENSIONS), 'notes': ''}
                    for finding in report['criticisms']]
        reports.append({'item_id': report['item_id'], 'report_sha256': report['report_sha256'],
                        'findings': findings, 'missed_defects': None, 'appropriate_abstention': None, 'notes': ''})
    return {'schema_version': REVIEW_VERSION, 'packet_sha256': digest(packet), 'reviewer': '', 'reports': reports}


def summarize(packet, review):
    template = blank_review(packet)
    require(isinstance(review, dict) and set(review) == set(template) and
            all(review[key] == template[key] for key in ('schema_version', 'packet_sha256')),
            'Review version or source packet digest differs.')
    require(isinstance(review['reviewer'], str) and review['reviewer'].strip(), 'Enter a reviewer name or ID.')
    require(isinstance(review['reports'], list) and len(review['reports']) == len(template['reports']),
            'Keep exactly the report rows from the blank form.')
    summary = []
    for report, expected, source in zip(review['reports'], template['reports'], packet['reports']):
        item_id = expected['item_id']
        require(isinstance(report, dict) and set(report) == set(expected) and
                all(report[key] == expected[key] for key in ('item_id', 'report_sha256')),
                f'{item_id}: report identity or fields differ.')
        require(isinstance(report['findings'], list) and len(report['findings']) == len(expected['findings']),
                f'{item_id}: preserve the original finding rows.')
        counts = {key: Counter() for key in DIMENSIONS}
        judgments = []
        for row, blank, finding in zip(report['findings'], expected['findings'], source['criticisms']):
            require(isinstance(row, dict) and set(row) == set(blank) and row['criticism_id'] == blank['criticism_id'],
                    f'{item_id}: finding ID or fields differ.')
            for key in DIMENSIONS:
                answer = row[key]
                require(answer is None or isinstance(answer, str) and answer in ANSWERS,
                        f'{item_id}/{row["criticism_id"]}: invalid answer for {key}.')
                counts[key][answer or 'pending'] += 1
            require(isinstance(row['notes'], str), f'{item_id}: finding notes must be text.')
            if any(row[k] in {'no', 'uncertain'} for k in DIMENSIONS if k != 'unsupported_objection'
                   ) or row['unsupported_objection'] in {'yes', 'uncertain'}:
                require(row['notes'].strip(), f'{item_id}/{row["criticism_id"]}: explain the finding judgment.')
            judgments.append({**row, **{key: finding[key] for key in ('object_id', 'node_id', 'category')}})
        missed = report['missed_defects']
        require(missed is None or type(missed) is int and missed >= 0 or missed == 'uncertain',
                f'{item_id}: missed_defects must be a count, uncertain, or null.')
        abstention = report['appropriate_abstention']
        require(abstention is None or isinstance(abstention, str) and abstention in ANSWERS,
                f'{item_id}: invalid abstention judgment.')
        require(isinstance(report['notes'], str), f'{item_id}: report notes must be text.')
        if missed == 'uncertain' or type(missed) is int and missed > 0 or abstention in {'no', 'uncertain'}:
            require(report['notes'].strip(), f'{item_id}: explain the missed defects or abstention judgment.')
        pending = sum(c['pending'] for c in counts.values()) + (missed is None) + (abstention is None)
        summary.append({'item_id': item_id, 'case': source['case'], 'stage': source['stage'],
                        'report_sha256': source['report_sha256'], 'findings': judgments,
                        'finding_counts': {k: dict(v) for k, v in counts.items()},
                        'missed_defects': missed, 'appropriate_abstention': abstention,
                        'notes': report['notes'], 'pending_answers': pending})
    return {'schema_version': 'task8b-critic-evaluation-summary/0.1.0', 'packet_sha256': digest(packet),
            'review_sha256': digest(review), 'reviewer': review['reviewer'],
            'completed_critic_reports': len(summary),
            'pending_human_answers': sum(row['pending_answers'] for row in summary),
            'first_passes': packet['first_passes'], 'revision_runs': packet['revision_runs'],
            'template_baseline': packet['template_baseline'], 'reports': summary}


def write(path, value, run_root):
    require(not path.resolve().is_relative_to(run_root.resolve()), 'Write evaluation files outside the GPU run root.')
    _atomic_new_or_identical(path, (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    prepare = commands.add_parser('prepare', help='verify saved runs and prepare a human review packet')
    prepare.add_argument('--out-dir', type=Path, required=True)
    score = commands.add_parser('summarize', help='verify the runs again and summarize recorded human judgments')
    score.add_argument('--review', type=Path, required=True)
    score.add_argument('--out', type=Path, required=True)
    for command in (prepare, score):
        command.add_argument('--run-root', type=Path, required=True)
        command.add_argument('--execution-commit', required=True)
    args = parser.parse_args(argv)
    try:
        packet = collect(args.run_root, args.execution_commit)
        if args.command == 'prepare':
            write(args.out_dir / 'REVIEW_PACKET.json', packet, args.run_root)
            write(args.out_dir / 'REVIEW_FORM.blank.json', blank_review(packet), args.run_root)
            print(f'Prepared {len(packet["reports"])} completed Critic reports for human review in {args.out_dir}')
        else:
            write(args.out, summarize(packet, read(args.review)), args.run_root)
            print(f'Wrote the human review summary to {args.out}')
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError,
            runner.RunError, OrchestrationError) as error:
        print(f'Task 9 evaluation failed: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

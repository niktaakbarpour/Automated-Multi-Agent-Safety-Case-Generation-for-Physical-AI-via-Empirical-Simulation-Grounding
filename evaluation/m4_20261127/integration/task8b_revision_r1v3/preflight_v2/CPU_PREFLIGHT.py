#!/usr/bin/env python3
"""Versioned CPU-only Condition B preflight with raw-file and canonical request checks.

The original v1 package and its checksum manifests are preserved unchanged. This preflight runs the integrated
production binding function on a clean full-history checkout and reads the external original Task 8B artifacts.
It never writes files or calls a model.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from jsonschema import Draft202012Validator


def verify_saved_request_files(planned_request, registry, runs_root):
    """Independently verify each frozen Condition A request's raw bytes and canonical JSON semantics."""
    from evaluation.r1_v4.provenance import canonical, digest, strict_loads

    expected_rows = registry['condition_a']['saved_responses']
    if [row['seed'] for row in expected_rows] != [42, 43, 44]:
        raise ValueError('condition_a_saved_response_seed_plan_mismatch')
    verified = []
    for row in expected_rows:
        expected_relative = f'external:original-task8b-run/planted/qwen-seed{row["seed"]}/REVISION_REQUEST.json'
        if row.get('request_path') != expected_relative:
            raise ValueError(f'condition_a_request_path_mismatch:seed{row["seed"]}')
        path = Path(runs_root) / 'planted' / f'qwen-seed{row["seed"]}' / 'REVISION_REQUEST.json'
        raw = path.read_bytes()
        raw_sha256 = hashlib.sha256(raw).hexdigest()
        if raw_sha256 != row['request_sha256']:
            raise ValueError(f'condition_a_request_raw_sha256_mismatch:seed{row["seed"]}')
        saved = strict_loads(raw.decode('utf-8'))
        if canonical(saved) != canonical(planned_request):
            raise ValueError(f'condition_a_request_canonical_mismatch:seed{row["seed"]}')
        verified.append({
            'seed': row['seed'],
            'path': str(path.resolve()),
            'raw_file_sha256': raw_sha256,
            'canonical_sha256': digest(saved),
            'raw_file_matches_registry': True,
            'canonical_matches_rebuilt': True,
        })
    return verified


def run_preflight(execution_root, runs_root):
    repo, runs = Path(execution_root).resolve(), Path(runs_root).resolve()
    sys.path.insert(0, str(repo))
    from drafter.llm import load_local_model_config
    from drafter.revision import r1v3 as RV
    from evaluation.r1_v4.provenance import digest
    from integration import revision_r1v3 as RUN

    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip()
    status = subprocess.check_output(['git', 'status', '--porcelain=v1', '--untracked-files=all'],
                                     cwd=repo, text=True)
    if status.strip():
        raise ValueError('integrated_execution_checkout_not_clean')
    base = json.loads((repo / RUN.CONDITION_B_PACKAGE / 'REGISTRY.json').read_text())['execution_commit']
    subprocess.check_call(['git', 'merge-base', '--is-ancestor', base, head], cwd=repo)

    registry_path = repo / RUN.CONDITION_B_PACKAGE / 'REGISTRY.json'
    registry = RUN._load(registry_path)
    request, generation_report, argument = RUN.load_inputs(root=repo)
    report = RUN._load(runs / 'planted/first/CRITIC_REPORT_1.json')
    approvals = RUN._load(runs / 'planted/first/APPROVALS.json')
    first_request = RUN.first_critic_request('planted', request, generation_report, argument, root=repo)
    planned = RV.build_request(first_request, report, revision_id='planted-revision-1', approvals=approvals)
    saved_requests = verify_saved_request_files(planned, registry, runs)
    seed42_request = runs / 'planted/qwen-seed42/REVISION_REQUEST.json'
    package = repo / RUN.CONDITION_B_PACKAGE
    binding = RUN.condition_b_bindings(
        planned, report, approvals,
        prompt_version=RV.REMEDIATION_PROMPT_VERSION,
        model_config=repo / 'evaluation/m4_20261127/integration/task8b_revision_r1v3/'
                         'QWEN3_32B_REVISION_MODEL_CONFIG.json',
        seeds=[42, 43, 44], saved_request_path=seed42_request, root=repo,
    )

    info = RV.permitted_information(planned)
    schema = RV.reply_schema(info)
    Draft202012Validator.check_schema(schema)
    frozen_prompt = (package / 'condition_a_saved_baseline/FROZEN_PROMPT.md').read_text()
    remediation_prompt = (package / 'condition_b_clarified_prompt/REVISION_PROMPT.md').read_text()
    condition_a_messages = RV.messages(info)
    condition_b_messages = RV.messages(info, RV.REMEDIATION_PROMPT_VERSION)
    if condition_a_messages[0]['content'] != frozen_prompt:
        raise ValueError('condition_a_prompt_mismatch')
    if condition_b_messages[0]['content'] != remediation_prompt:
        raise ValueError('condition_b_prompt_mismatch')
    if condition_a_messages[1] != condition_b_messages[1]:
        raise ValueError('prompt_changed_user_message')

    model_config = load_local_model_config(
        repo / 'evaluation/m4_20261127/integration/task8b_revision_r1v3/'
             'QWEN3_32B_REVISION_MODEL_CONFIG.json')
    saved_responses = []
    for row in registry['condition_a']['saved_responses']:
        seed_root = runs / 'planted' / f'qwen-seed{row["seed"]}'
        result_path = seed_root / 'REVISION_RESULT.json'
        if hashlib.sha256(result_path.read_bytes()).hexdigest() != row['result_sha256']:
            raise ValueError(f'condition_a_result_sha256_mismatch:seed{row["seed"]}')
        result = RUN._load(result_path)
        trace = result['trace']
        raw_reply = trace['completion']['raw_response']['choices'][0]['message']['content']
        if hashlib.sha256(raw_reply.encode('utf-8')).hexdigest() != row['raw_reply_sha256']:
            raise ValueError(f'condition_a_reply_sha256_mismatch:seed{row["seed"]}')
        if (digest(RUN._load(seed_root / 'REVISION_REQUEST.json')) != digest(planned)
                or result.get('status') != 'abstained'
                or trace['completion'].get('status') != 'ok'
                or trace.get('messages') != condition_a_messages
                or trace.get('json_schema') != schema
                or not Draft202012Validator(schema).is_valid(json.loads(raw_reply))):
            raise ValueError(f'condition_a_saved_response_mismatch:seed{row["seed"]}')
        if RUN._load(seed_root / 'RUN_MANIFEST.json').get('model_configuration') != \
                replace(model_config, seed=row['seed']).public_settings():
            raise ValueError(f'condition_a_model_configuration_mismatch:seed{row["seed"]}')
        saved_responses.append({'seed': row['seed'], 'status': result['status'],
                                'result_sha256': row['result_sha256'],
                                'raw_reply_sha256': row['raw_reply_sha256']})

    return {
        'schema_version': 'task8b-condition-b-cpu-preflight/2.0.0',
        'status': 'pass',
        'gpu_requests_sent': 0,
        'execution_commit': head,
        'execution_checkout_clean': True,
        'pinned_ancestor': base,
        'request_file_checks': saved_requests,
        'integrated_binding_check': binding,
        'condition_a_saved_responses': saved_responses,
        'prompts_and_user_message': 'pass',
        'response_schema': 'Draft 2020-12 valid',
        'condition_b_prompt_sha256': registry['condition_b']['prompt_sha256'],
        'condition_a_prompt_sha256': registry['condition_a']['prompt_sha256'],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execution-root', type=Path, required=True,
                        help='clean full-history integrated checkout based on the frozen execution commit')
    parser.add_argument('--runs-root', type=Path, required=True,
                        help='read-only original Task 8B run containing first review, approvals and saved seeds')
    args = parser.parse_args(argv)
    print(json.dumps(run_preflight(args.execution_root, args.runs_root), indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

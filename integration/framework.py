"""The whole framework from one entry point: Requirements, Retrieval, Checker, Drafter, Critic, Revision and second
Critic.

    python -m integration.framework run --run-root NEW_DIR --case planted \\
        --critic-base-url http://127.0.0.1:8000/v1 --revision-prompt remediation-v2 --seeds 42 43 44 \\
        --revision-model-config CFG --authorize-model-execution

Each upstream stage either runs or reuses its validated saved output, and the manifest says which:

- Requirements: always runs. Rebuilds the frozen R1 v3 Drafter request from the requirement configuration and the
  original evidence package and checks it byte for byte against the committed request.
- Retrieval (RQ1): `reuse` (default) checks the retrieval record bound into the evidence package. `run` calls the
  planner-v2 retriever on an authorized pinned index and saves the results. Either way the frozen request is not
  changed: retrieved records are not admitted as physical evidence by this runner.
- Checker (RQ2): `reuse` (default) checks the frozen development-only assessment against the committed Checker
  config, predictions and seal. `replay` recomputes the sealed predictions from their derived facts. Either way the
  assessment stays not admitted; the existing independent-review and physical-admission gates are unchanged.
- Drafter: `saved` (default) host-validates the genuine Task 8A run. `generate` makes one new model attempt
  (needs --authorize-model-execution) and `file` reuses an accepted run made by an earlier `generate`.
- Critic, human approval, Revision per seed, second Critic: `integration.revision_r1v3.run_chain`, including its
  mandatory approval gate, its pre-inference binding check and its no-retry, keep-every-failure rules.

Nothing in the repository is written. Every output goes under --run-root, which must be outside the repository.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from evaluation.r1_v4.provenance import canonical, digest, strict_loads
from integration import revision_r1v3 as RUN

ROOT = RUN.ROOT
PACKAGE = Path('evaluation/m4_20261127/integration/ORIGINAL_EXECUTION_EVIDENCE_PACKAGE.json')
CHECKER = Path('evaluation/r1_v3')
SCHEMA_VERSION = 'm4-framework-run/0.1.0'
EXIT = {'completed': 0, 'awaiting_human_decision': 3, 'completed_with_failures': 4, 'drafter_not_accepted': 5}


class FrameworkError(RuntimeError):
    pass


def _sha256(path):
    """Streamed, so a large retrieval index is never read into memory at once."""
    digest_ = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest_.update(block)
    return digest_.hexdigest()


def _load(path):
    return strict_loads(Path(path).read_text(encoding='utf-8'))


def requirements_stage(root):
    """Rebuild the frozen Drafter request from the requirement configuration and evidence package."""
    from drafter.r1v3_profile import validate_request
    from evaluation.m4_20261127.integration.build_r1v3_request import build
    request_path = root / RUN.REQUEST
    text = build()
    if request_path.read_text(encoding='utf-8') != text:
        raise FrameworkError('frozen_drafter_request_differs_from_rebuild')
    request = strict_loads(text)
    validate_request(request)
    package = _load(root / PACKAGE)
    config, execution = request['requirement_configuration'], package['execution']
    expected = (execution['requirement_id'], execution['requirement_version'], execution['protected_objects'])
    if (config['requirement_id'], config['requirement_version'], config['protected_objects']) != expected:
        raise FrameworkError('requirement_configuration_differs_from_evidence_package')
    if request['source_package_sha256'] != digest(package):
        raise FrameworkError('request_not_bound_to_evidence_package')
    return {'status': 'rebuilt_and_matched', 'requirement_id': config['requirement_id'],
            'requirement_version': config['requirement_version'], 'protected_objects': config['protected_objects'],
            'execution_id': request['target_execution']['execution_id'],
            'monitoring_interval_saved_frames': execution['monitoring_interval_saved_frames_inclusive'],
            'drafter_request_sha256': digest(request), 'evidence_package_sha256': digest(package)}


def retrieval_stage(root, mode, run_root, *, index=None, index_sha256=None, requests=None):
    package = _load(root / PACKAGE)
    rag = package['rag_source']
    base = {'mode': mode, 'evidence_package_record_sha256': digest(rag),
            'legitimate_current_v3_citations': rag['citation_status']['legitimate_current_v3_registry_citations'],
            'admitted_to_drafter_request': False,
            'note': 'retrieved records are not physical evidence admission or safety sufficiency'}
    if mode == 'reuse':
        return {**base, 'status': 'reused_validated_saved_record', 'coverage_queries': len(rag['coverage_queries'])}
    if not (index and index_sha256 and requests):
        raise FrameworkError('retrieval_run_needs_index_index_sha256_and_requests')
    if _sha256(index) != index_sha256:
        raise FrameworkError('retrieval_index_sha256_mismatch')
    from integration.orchestrator import run_rq1_v2_retrieval
    execution_id = package['execution']['execution_id']
    rows = []
    for item in _load(requests):
        if item.get('execution_id', execution_id) != execution_id:
            raise FrameworkError('retrieval_request_for_another_execution')
        rows.append({'request': item, 'result': run_rq1_v2_retrieval(
            index_path=index, expected_index_sha256=index_sha256, query=item['query'], execution_id=execution_id,
            task_id=item.get('task_id'), variant_id=item.get('variant_id'), object_id=item.get('object_id'),
            frame_interval=item.get('frame_interval'))})
    path = run_root / 'upstream' / 'RETRIEVAL_RESULTS.json'
    RUN._new_json(path, rows)
    return {**base, 'status': 'ran_planner_v2', 'index_sha256': index_sha256, 'requests': len(rows),
            'complete': sum(1 for row in rows if row['result'].get('completeness_status')
                            == 'COMPLETE WITHIN VERIFIED CONTRACT'), 'results': str(path),
            'results_sha256': _sha256(path)}


def checker_stage(root, mode, run_root, *, execution=None):
    package = _load(root / PACKAGE)
    assessment = package['checker_assessment']
    folder = root / CHECKER
    freeze = _load(folder / 'FREEZE.json')
    changed = [name for name, sha in freeze['implementation_files'].items() if _sha256(folder / name) != sha]
    if changed:
        raise FrameworkError('frozen_checker_implementation_changed:' + ','.join(changed))
    saved = {'config_sha256': folder / 'config.json', 'predictions_sha256': folder / 'execution/predictions.json',
             'seal_sha256': folder / 'execution/PREDICTION_SEAL.json'}
    differs = [key for key, path in saved.items() if _sha256(path) != assessment[key]]
    if differs or assessment['checker_version'] != 'r1-evidence-v3.0.0':
        raise FrameworkError('checker_assessment_differs_from_committed_checker:' + ','.join(differs))
    if assessment['status'] != 'frozen_development_only_not_admitted':
        raise FrameworkError('checker_assessment_status_changed')
    base = {'mode': mode, 'checker_version': assessment['checker_version'], 'admission': 'not_admitted',
            'assessment_status': assessment['status'], 'assessment_sha256': digest(assessment),
            'note': 'admission needs the existing independent-review and physical-admission gates; not inferred here'}
    if mode == 'reuse':
        return {**base, 'status': 'reused_frozen_assessment_bound_to_committed_checker'}
    if not execution:
        raise FrameworkError('checker_replay_needs_the_sealed_execution_folder')
    execution = Path(execution).resolve()
    if _sha256(execution / 'PREDICTION_SEAL.json') != assessment['seal_sha256']:
        raise FrameworkError('checker_execution_is_not_the_sealed_one')
    out = run_root / 'upstream' / 'CHECKER_REPLAY.json'
    if out.exists():
        raise FrameworkError('output_directory_exists:' + str(out))
    out.parent.mkdir(parents=True, exist_ok=True)
    done = subprocess.run([sys.executable, 'replay.py', '--execution', str(execution), '--output', str(out)],
                          cwd=str(folder), capture_output=True, text=True)
    if done.returncode != 0:
        raise FrameworkError('checker_replay_failed: ' + (done.stderr or done.stdout)[-300:])
    replay = _load(out)
    if not (replay.get('all_core_outputs_identical') and replay.get('facts_and_all_artifact_hashes_verified')):
        raise FrameworkError('checker_replay_not_identical')
    return {**base, 'status': 'replayed_identical', 'replayed_units': replay['replayed_units'], 'replay': str(out),
            'replay_sha256': _sha256(out)}


def drafter_stage(root, mode, run_root, *, case, protocol, model_config=None, generation_report=None,
                  authorized=False):
    """Returns (stage record, generation report for the chain or None for the saved Task 8A run)."""
    if mode != 'saved' and (case == 'planted' or protocol == 'condition-b'):
        # The planted defect and Condition B are bound to the saved Task 8A argument.
        raise FrameworkError('planted_case_and_condition_b_use_the_saved_drafter_run')
    if mode == 'saved':
        request, report, argument = RUN.load_inputs(root)
        return ({'mode': mode, 'status': 'accepted_genuine_saved_run', 'run_id': report['run_id'],
                 'generation_report_sha256': digest(report), 'argument_sha256': digest(argument),
                 'model_inference_this_run': False}, None)
    if mode == 'file':
        report = _load(generation_report)
        request, report, argument = RUN.load_inputs(root, report)  # host validation against the frozen request
        return ({'mode': mode, 'status': 'accepted_earlier_framework_run', 'run_id': report['run_id'],
                 'generation_report': str(Path(generation_report).resolve()),
                 'generation_report_sha256': digest(report), 'argument_sha256': digest(argument),
                 'model_inference_this_run': False}, report)
    if mode != 'generate':
        raise FrameworkError('unknown_drafter_mode:' + str(mode))
    if not authorized:
        raise FrameworkError('model_execution_not_authorized: pass --authorize-model-execution')
    if not model_config:
        raise FrameworkError('drafter_model_config_required')
    from integration.orchestrator import run_fresh_generation
    out = run_root / 'drafter'
    if out.exists():
        raise FrameworkError('output_directory_exists:' + str(out))
    report = run_fresh_generation(root, RUN.REQUEST, Path(model_config).resolve(), out, authorized=True)
    record = {'mode': mode, 'status': report.get('status'), 'run_id': report.get('run_id'),
              'generation_report': str(out / 'DRAFTER_GENERATION_REPORT.json'),
              'generation_report_sha256': digest(report), 'model_inference_this_run': True,
              'diagnostics': report.get('diagnostics')}
    if report.get('status') != 'accepted':
        return record, False
    RUN.load_inputs(root, report)
    record['argument_sha256'] = digest(report['argument'])
    return record, report


def run(run_root, *, case, critic_base_url=None, first_critic_report=None, approvals=None, revision_prompt,
        seeds, revision_model_config, retrieval='reuse', retrieval_index=None, retrieval_index_sha256=None,
        retrieval_requests=None, checker='reuse', checker_execution=None, drafter='saved', drafter_model_config=None,
        drafter_generation_report=None, protocol='development', authorized=False, expected_revision_request_sha256=None,
        original_revision_request=None, root=ROOT, protected_paths=(), critic_llm=None):
    """Every stage in order. critic_llm is a test hook only."""
    from integration.orchestrator import _source_snapshot
    root, run_root = Path(root).resolve(), Path(run_root).resolve()
    if run_root.is_relative_to(root) or root.is_relative_to(run_root):
        raise FrameworkError('output_dir_must_be_outside_the_repository')
    for protected in protected_paths:
        protected = Path(protected).resolve()
        if run_root.is_relative_to(protected) or protected.is_relative_to(run_root):
            raise FrameworkError('output_dir_overlaps_saved_inputs:' + str(protected))
    if protocol == 'condition-b' and original_revision_request is None:
        raise FrameworkError('condition_b_requires_original_saved_revision_request')
    if protocol != 'condition-b' and original_revision_request is not None:
        raise FrameworkError('original_saved_revision_request_only_valid_for_condition_b')
    if original_revision_request is not None:
        protected = Path(original_revision_request).resolve()
        if run_root.is_relative_to(protected) or protected.is_relative_to(run_root):
            raise FrameworkError('run_root_overlaps_original_revision_request:' + str(protected))
    # Everything that can be decided from the arguments is checked here, before any stage and any model call.
    if run_root.exists() and any(run_root.iterdir()):
        raise FrameworkError('run_root_must_be_new_or_empty:' + str(run_root))
    if drafter == 'generate' and (first_critic_report is not None or approvals is not None):
        raise FrameworkError('a_saved_first_critic_report_or_approval_cannot_review_a_new_draft')
    if revision_prompt not in RUN.PROMPT_CHOICES:
        raise FrameworkError('unknown_prompt_choice:' + str(revision_prompt))
    if protocol not in ('development', 'condition-b'):
        raise FrameworkError('unknown_protocol:' + str(protocol))
    if protocol == 'condition-b' and (case, revision_prompt, drafter, retrieval, checker,
                                      first_critic_report is None, approvals is None) != (
            'planted', 'remediation-v2', 'saved', 'reuse', 'reuse', False, False):
        raise FrameworkError('condition_b_uses_saved_upstream_outputs_saved_report_and_approvals')
    if not seeds or len(set(seeds)) != len(list(seeds)):
        raise FrameworkError('seeds_must_be_distinct')
    if not authorized:
        raise FrameworkError('model_execution_not_authorized: pass --authorize-model-execution')
    if first_critic_report is None and not critic_base_url and critic_llm is None:
        raise FrameworkError('critic_base_url_required_to_run_the_first_critic')
    if drafter not in ('saved', 'generate', 'file'):
        raise FrameworkError('unknown_drafter_mode:' + str(drafter))
    if drafter != 'saved' and (case == 'planted' or protocol == 'condition-b'):
        raise FrameworkError('planted_case_and_condition_b_use_the_saved_drafter_run')
    # Model configurations load, and the Critic, Drafter and Revision name the same model, before any call.
    from drafter.llm import load_local_model_config
    try:
        revision_model = load_local_model_config(revision_model_config).model_id
        drafter_model = load_local_model_config(drafter_model_config).model_id if drafter == 'generate' else None
    except Exception as error:
        raise FrameworkError('model_config_invalid: ' + str(error)[:200]) from error
    if drafter == 'generate' and not drafter_model_config:
        raise FrameworkError('drafter_model_config_required')
    critic_model = (RUN._completed_model_settings(first_critic_report)['model'] if first_critic_report is not None
                    else RUN.CRITIC_DEFAULTS['model'] if critic_llm is None else revision_model)
    if len({revision_model, critic_model, drafter_model or revision_model}) != 1:
        raise FrameworkError('critic_drafter_and_revision_model_ids_differ')
    stages = {'requirements': requirements_stage(root)}
    stages['retrieval'] = retrieval_stage(root, retrieval, run_root, index=retrieval_index,
                                          index_sha256=retrieval_index_sha256, requests=retrieval_requests)
    stages['checker'] = checker_stage(root, checker, run_root, execution=checker_execution)
    stages['drafter'], generation_report = drafter_stage(
        root, drafter, run_root, case=case, protocol=protocol, model_config=drafter_model_config,
        generation_report=drafter_generation_report, authorized=authorized)
    manifest = {'schema_version': SCHEMA_VERSION, 'case': case, 'protocol': protocol,
                'source_snapshot': _source_snapshot(root), 'stages': stages, 'chain': None,
                'human_gates': {'finding_approval': 'required before any Revision of a finding that needs a decision',
                                'reasoning_review': 'required', 'physical_evidence_admission': 'not_admitted'},
                'safety_claim_verified': False, 'final_status': None}
    if generation_report is False:
        manifest['final_status'] = 'drafter_not_accepted'
        return _finish(run_root, manifest)
    try:
        chain = RUN.run_chain(case, run_root / 'task8b', prompt=revision_prompt, seeds=seeds,
                              model_config=revision_model_config, authorized=authorized, base_url=critic_base_url,
                              first_critic_report=first_critic_report, approvals=approvals,
                              expected_revision_request_sha256=expected_revision_request_sha256, root=root,
                              require_model_review=True, critic_llm=critic_llm, protected_paths=protected_paths,
                              protocol=protocol, generation_report=generation_report,
                              saved_request_path=original_revision_request)
    except Exception as error:  # record the upstream stages (and any Drafter call) before stopping
        manifest['final_status'] = 'stopped'
        manifest['stop_reason'] = type(error).__name__ + ': ' + str(error)[:300]
        RUN._new_json(run_root / 'FRAMEWORK_MANIFEST.stopped.json', manifest)
        raise
    manifest['chain'] = chain
    manifest['final_status'] = chain['status']
    return _finish(run_root, manifest)


def _finish(run_root, manifest):
    name = 'FRAMEWORK_MANIFEST.json' if manifest['final_status'] != 'awaiting_human_decision' else \
        'FRAMEWORK_MANIFEST.awaiting_decision.json'
    RUN._new_json(run_root / name, manifest)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(prog='python -m integration.framework', description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='command', required=True)
    r = sub.add_parser('run', help='every stage, from Requirements to the second Critic')
    r.add_argument('--run-root', required=True, help='new folder outside the repository')
    r.add_argument('--case', choices=('genuine', 'planted'), required=True)
    r.add_argument('--retrieval', choices=('reuse', 'run'), default='reuse')
    r.add_argument('--retrieval-index')
    r.add_argument('--retrieval-index-sha256')
    r.add_argument('--retrieval-requests', help='JSON list of retrieval requests (query, object_id, frame_interval)')
    r.add_argument('--checker', choices=('reuse', 'replay'), default='reuse')
    r.add_argument('--checker-execution', help='sealed Checker execution folder with its derived facts')
    r.add_argument('--drafter', choices=('saved', 'generate', 'file'), default='saved')
    r.add_argument('--drafter-model-config')
    r.add_argument('--drafter-generation-report', help='accepted report from an earlier --drafter generate')
    r.add_argument('--critic-base-url', help='Critic endpoint, to run the first Critic now')
    r.add_argument('--first-critic-report', help='reuse this saved first Critic report')
    r.add_argument('--approvals', help='recorded human decisions bound to the first Critic report')
    r.add_argument('--original-revision-request',
                   help='original saved seed-42 Revision request; required for --protocol condition-b')
    r.add_argument('--revision-prompt', choices=sorted(RUN.PROMPT_CHOICES), required=True)
    r.add_argument('--seeds', type=int, nargs='+', required=True)
    r.add_argument('--revision-model-config', required=True)
    r.add_argument('--expected-revision-request-sha256')
    r.add_argument('--protocol', choices=('development', 'condition-b'), default='development')
    r.add_argument('--authorize-model-execution', action='store_true')
    args = parser.parse_args(argv)
    manifest = run(args.run_root, case=args.case, critic_base_url=args.critic_base_url,
                   first_critic_report=_load(args.first_critic_report) if args.first_critic_report else None,
                   approvals=_load(args.approvals) if args.approvals else None,
                   revision_prompt=args.revision_prompt, seeds=args.seeds,
                   revision_model_config=args.revision_model_config, retrieval=args.retrieval,
                   retrieval_index=args.retrieval_index, retrieval_index_sha256=args.retrieval_index_sha256,
                   retrieval_requests=args.retrieval_requests, checker=args.checker,
                   checker_execution=args.checker_execution, drafter=args.drafter,
                   drafter_model_config=args.drafter_model_config,
                   drafter_generation_report=args.drafter_generation_report, protocol=args.protocol,
                   authorized=args.authorize_model_execution,
                   expected_revision_request_sha256=args.expected_revision_request_sha256,
                   original_revision_request=args.original_revision_request,
                   protected_paths=[*RUN._input_run_roots(args.first_critic_report, args.approvals,
                                                          args.drafter_generation_report),
                                    *RUN._input_run_roots(args.original_revision_request),
                                    *[Path(p) for p in (args.checker_execution, args.retrieval_index,
                                                        args.retrieval_requests) if p]])
    print(json.dumps({'final_status': manifest['final_status'], 'run_root': str(Path(args.run_root).resolve()),
                      'stages': {k: v.get('status') for k, v in manifest['stages'].items()},
                      'chain': manifest['chain'] and {k: manifest['chain'].get(k) for k in
                                                      ('status', 'failed_seeds', 'approval_form', 'binding_check')}},
                     indent=2))
    return EXIT.get(manifest['final_status'], 1)


if __name__ == '__main__':
    sys.exit(main())

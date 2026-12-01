"""R1 v3 Critic -> Revision -> second Critic on the saved genuine Task 8A argument, or on a labelled planted defect.

    python -m integration.revision_r1v3 check-fixture
    python -m integration.revision_r1v3 prepare --case genuine --out-dir DIR
    python -m integration.revision_r1v3 prepare-approvals --case genuine --first-critic-report FILE --out FILE
    python -m integration.revision_r1v3 run --case genuine --method template --out-dir DIR
    python -m integration.revision_r1v3 run --case planted --method template --out-dir DIR
    python -m integration.revision_r1v3 run --case planted --method model --model-config CFG \\
        --out-dir DIR --authorize-model-execution
    python -m integration.revision_r1v3 verify --out-dir DIR

Findings that need a person (model findings, or rule findings marked human_review_required) are revised only with
a recorded decision passed as --approvals (a JSON list; see APPROVAL_TEMPLATE in the task8b folder). Without one
they are listed under stages.awaiting_human_decision and left unrevised. Bind decisions to the saved Critic
report's canonical digest. Pass that report with --first-critic-report to reuse it.

`genuine` reviews the accepted Task 8A argument unchanged. `planted` first applies the one planted defect in
evaluation/m4_20261127/integration/task8b_revision_r1v3/PLANTED_DEFECT_DERIVATION.json (a test fixture, labelled as
such in every request and report). The Critic is the existing R1 v3 Critic (critic.r1v3.review). Revision runs only
for actionable findings; otherwise it is recorded as skipped and no second Critic runs. `verify` recomputes every
deterministic step from the saved files and replays a saved model reply; it never calls a model.
Outputs go only to a new directory (or one holding identical bytes). Nothing in the repository is rewritten.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
import sys
import time

from evaluation.r1_v4.provenance import canonical, digest

ROOT = Path(__file__).resolve().parents[1]
REQUEST = Path('evaluation/m4_20261127/integration/DRAFTER_R1V3_REQUEST.json')
RUN = Path('evaluation/m4_20261127/integration/task8a_r1v3/DRAFTER_GENERATION_REPORT.json')
FIXTURE = Path('evaluation/m4_20261127/integration/task8b_revision_r1v3/PLANTED_DEFECT_DERIVATION.json')
RUNNER_VERSION = 'm4-revision-r1v3-runner/0.1.0'
PLANTED = {'derivation_id': 'planted-milk1-g1-absolute-safety', 'object_id': 'milk_1', 'node_id': 'milk_1:G1',
           'after': 'milk_1 is guaranteed to remain safe on the table throughout the declared monitoring window.',
           'source_id': 'planted-defect-fixture-1'}
REQUIRED_FILES = ('CRITIC_REQUEST_1.json', 'CRITIC_REPORT_1.json', 'REVISION_REQUEST.json', 'REVISION_RESULT.json')
FILES = REQUIRED_FILES + ('CRITIC_REQUEST_2.json', 'CRITIC_REPORT_2.json', 'REVISED_ARGUMENT.json', 'FOLLOWUP.json')


INTERPRETATION = {
    'genuine': 'Shows whether Revision is correctly skipped when the Critic has no actionable finding.',
    'planted': ('Demonstrates the integrated Critic -> Revision -> second Critic pathway on one planted defect; '
                'not a measure of general revision effectiveness.'),
}


class RunError(RuntimeError):
    pass


def _load(path):
    from evaluation.r1_v4.provenance import strict_loads
    return strict_loads(Path(path).read_text(encoding='utf-8'))


def load_inputs(root=ROOT, generation_report=None):
    """The frozen Drafter request and an accepted generation report: the saved Task 8A run by default, or a fresh
    accepted run from the framework's Drafter stage. Either way it is host-validated against the frozen request."""
    from drafter.r1v3_generation import validate_accepted_run
    request = _load(root / REQUEST)
    report = _load(root / RUN) if generation_report is None else generation_report
    argument = validate_accepted_run(request, report)
    return request, report, argument


def planted_derivation(argument):
    """The one planted defect: an unsupported absolute safety claim in milk_1's top goal. A test fixture."""
    node = next(n for i in argument['argument_bundle']['graphs'] if i['object_id'] == PLANTED['object_id']
                for n in i['graph']['nodes'] if n['id'] == PLANTED['node_id'])
    from drafter.revision import r1v3 as RV
    return {'schema_version': RV.DERIVATION_VERSION, 'derivation_id': PLANTED['derivation_id'],
            'base_argument_sha256': digest(argument), 'planted_defect_fixture': True,
            'edits': [{'kind': 'planted_defect', 'source_id': PLANTED['source_id'], 'criticism_ids': [],
                       'object_id': PLANTED['object_id'], 'node_id': PLANTED['node_id'], 'before': node['statement'],
                       'after': PLANTED['after'],
                       'method': {'name': 'planted-defect-fixture', 'version': '1', 'kind': 'test_fixture'}}]}


def fixture_text(argument):
    return json.dumps(planted_derivation(argument), indent=2, ensure_ascii=False) + '\n'


def first_critic_request(case, request, report, argument, root=ROOT):
    from integration.handoff import build_critic_request
    from drafter.revision import r1v3 as RV
    critic_request, _ = build_critic_request(request, report)
    if case == 'genuine':
        return critic_request
    path = root / FIXTURE
    if not path.exists() or path.read_text(encoding='utf-8') != fixture_text(argument):
        raise RunError('planted_fixture_missing_or_changed')
    return RV.derived_critic_request(critic_request, _load(path))


def critic(critic_request, objects, llm=None):
    from critic.r1v3 import review
    from critic import llm as L
    from integration.orchestrator import _validate_critic_report
    report = review(critic_request, llm or L.NullLLM())
    _validate_critic_report(report, critic_request['request_id'], objects)
    return report


def validate_saved_critic_report(critic_request, report, objects):
    """Check a saved report and re-screen any model reply without calling the endpoint."""
    from drafter.revision import r1v3 as RV
    from integration.orchestrator import _validate_critic_report

    _validate_critic_report(report, critic_request['request_id'], objects)
    issues = RV.critic_bindings(critic_request, report)
    if critic_request.get('checker_assessments'):
        issues.append('revision_checker_admission_reverification_unavailable')
    if issues:
        raise RunError(', '.join(issues))
    trace = report['llm']
    if not isinstance(trace, dict) or type(trace.get('called')) is not bool:
        raise RunError('critic_trace_malformed')
    if trace['called'] or any(row.get('finding_source') != 'deterministic' for row in report['criticisms']):
        issues = RV.model_findings_issues(critic_request, report)
    else:
        issues = [] if critic(critic_request, objects) == report else ['saved_rule_report_differs_from_recheck']
    if issues:
        raise RunError(', '.join(issues))


def _completed_model_settings(report):
    """Require a completed chat-completions review for the Hestia path."""
    trace = report.get('llm') or {}
    settings = trace.get('settings') if isinstance(trace, dict) else None
    response = trace.get('response') if isinstance(trace, dict) else None
    if (report.get('review_status') != 'completed' or not isinstance(settings, dict)
            or not isinstance(response, dict) or trace.get('backend') != 'openai_compatible'
            or trace.get('called') is not True or trace.get('ok') is not True
            or not isinstance(settings.get('model'), str) or not settings['model']
            or response.get('model') != settings['model'] or response.get('finish_reason') != 'stop'):
        raise RunError('completed_model_critic_review_required')
    return settings


def prepare_approvals(case, first_report, *, root=ROOT, require_model_review=False, generation_report=None):
    """Build blank review rows for eligible findings in the exact first report."""
    from drafter.revision import r1v3 as RV

    request, report, argument = load_inputs(root, generation_report)
    first_request = first_critic_request(case, request, report, argument, root)
    objects = request['requirement_configuration']['protected_objects']
    validate_saved_critic_report(first_request, first_report, objects)
    if require_model_review:
        _completed_model_settings(first_report)
    revision = RV.build_request(first_request, first_report, revision_id=case + '-revision-1')
    return [
        {'criticism_id': finding['criticism_id'], 'decision': '', 'approver': '', 'approved_on': '',
         'attestation': '', 'critic_report_sha256': revision['critic_report_sha256']}
        for finding, status in RV.classify(revision) if status == RV.NEEDS_DECISION
    ]


def make_method(name, model_config=None, authorized=False, seed=None, prompt_version=None):
    """Apply the optional predefined repetition seed and record it in the run."""
    from drafter.revision import r1v3 as RV
    if name == 'template':
        if seed is not None:
            raise RunError('seed_applies_only_to_the_model_method')
        return RV.TemplateMethod()
    if name == 'model':
        if not authorized:
            raise RunError('model_execution_not_authorized: pass --authorize-model-execution')
        if not model_config:
            raise RunError('model_config_required')
        from dataclasses import replace
        from drafter.llm import load_local_model_config
        config = load_local_model_config(model_config)
        if seed is not None:
            config = replace(config, seed=seed)
        return RV.ModelMethod(config, prompt_version=prompt_version)
    raise RunError('unknown_method:' + str(name))


def inference_status(result):
    """What actually happened at the model, read from the saved result and trace (never from the chosen method).

    not_applicable_no_model_method: the method has no model (template, scripted).
    skipped_no_actionable_findings: a model method, but nothing was actionable, so no request was made.
    failed_before_request: the endpoint or the configured model was unavailable; no completion request was sent.
    attempted_failed: a completion request was sent, but no usable completion came back.
    completed: a completion request was sent and an accepted completion came back.
    """
    if result['method']['kind'] != 'model':
        return {'status': 'not_applicable_no_model_method', 'request_sent': False, 'completion_ok': False}
    if result['reply_status'] == 'not_called':
        return {'status': 'skipped_no_actionable_findings', 'request_sent': False, 'completion_ok': False}
    completion = (result.get('trace') or {}).get('completion')
    if completion is None:
        return {'status': 'failed_before_request', 'request_sent': False, 'completion_ok': False}
    ok = completion.get('status') == 'ok' and not completion.get('response_redacted')
    return {'status': 'completed' if ok else 'attempted_failed', 'request_sent': True, 'completion_ok': ok}


def pipeline(case, method, *, root=ROOT, approvals=(), critic_llm=None, first_critic_report=None,
             generation_report=None):
    """All stages in memory. Returns {file name: value} plus a stage summary."""
    from drafter.revision import r1v3 as RV
    request, report, argument = load_inputs(root, generation_report)
    objects = request['requirement_configuration']['protected_objects']
    out = {}
    critic_request_1 = first_critic_request(case, request, report, argument, root)
    if first_critic_report is None:
        report_1 = critic(critic_request_1, objects, critic_llm)
    else:
        report_1 = first_critic_report
        validate_saved_critic_report(critic_request_1, report_1, objects)
    out.update({'CRITIC_REQUEST_1.json': critic_request_1, 'CRITIC_REPORT_1.json': report_1})
    revision_request = RV.build_request(critic_request_1, report_1, revision_id=case + '-revision-1',
                                        approvals=approvals)
    result = RV.revise(revision_request, method)
    out.update({'REVISION_REQUEST.json': revision_request, 'REVISION_RESULT.json': result})
    stages = {'critic_1': report_1['review_status'],
              'actionable_findings': sum(1 for f in result['findings'] if f['status'] == RV.ACTIONABLE),
              'awaiting_human_decision': [f['criticism_id'] for f in result['findings']
                                          if f['status'] == RV.NEEDS_DECISION],
              'revision': result['status'], 'second_critic': 'not_applicable', 'followup': 'not_applicable'}
    if result['status'] == 'revised':
        critic_request_2 = RV.derived_critic_request(critic_request_1, result['derivation'])
        report_2 = critic(critic_request_2, objects, critic_llm)
        out.update({'CRITIC_REQUEST_2.json': critic_request_2, 'CRITIC_REPORT_2.json': report_2,
                    'REVISED_ARGUMENT.json': RV.base_critic_argument(critic_request_2),
                    'FOLLOWUP.json': RV.followup(revision_request, result, critic_request_2, report_2)})
        stages.update(second_critic=report_2['review_status'], followup='computed')
    return out, stages


def _write(out_dir, files):
    from integration.orchestrator import _atomic_new_or_identical
    out_dir.mkdir(parents=True, exist_ok=True)
    return {name: _atomic_new_or_identical(out_dir / name, canonical(value) + b'\n') for name, value in files.items()}


MANIFEST_VERSION = 'm4-revision-r1v3-run/0.2.0'
APPROVAL_NOTE = 'recorded by the author of the planted defect; not an independent human approval'
SECOND_CRITIC_ROLE = 'deterministic follow-up signals; not correctness labels or physical safety verification'
RQ4_RELATION = 'separate integration demonstration; RQ4 results are not rerun, changed or pooled'
MANIFEST_KEYS = ('schema_version', 'runner_version', 'case', 'planted_defect_fixture', 'method', 'model_configuration',
                 'source_snapshot', 'stages', 'artifacts', 'approvals_sha256', 'model_inference', 'wall_seconds',
                 'interpretation', 'planted_finding_approval', 'second_critic_role', 'relation_to_rq4',
                 'safety_claim_verified')
SNAPSHOT_KEYS = ('commit', 'branch', 'working_tree_dirty', 'changed_file_count', 'working_tree_changes_sha256')


def expected_artifacts(result):
    """The exact files a run writes: stage 2 files only when a revision was accepted."""
    return set(FILES) if result['status'] == 'revised' else set(REQUIRED_FILES)


def _file_sha256(value):
    return hashlib.sha256(canonical(value) + b'\n').hexdigest()


def run(case, method_name, out_dir, *, root=ROOT, model_config=None, authorized=False, approvals_path=None,
        approvals=None, seed=None, method=None, first_critic_report=None, require_model_review=False,
        prompt_version=None, generation_report=None):
    """Run every stage and write a new (or byte-identical) output directory. `method` is for tests only."""
    from integration.orchestrator import _source_snapshot
    started = time.monotonic()
    if Path(out_dir).resolve().is_relative_to(Path(root).resolve()):
        # Outputs inside the checkout would change the recorded working-tree state of later runs and of verify.
        raise RunError('output_dir_must_be_outside_the_repository')
    if approvals is None:
        approvals = _load(approvals_path) if approvals_path else []
    method = method or make_method(method_name, model_config, authorized, seed, prompt_version)
    if require_model_review:
        if not isinstance(first_critic_report, dict):
            raise RunError('completed_model_critic_review_required')
        model = _completed_model_settings(first_critic_report)['model']
        if method_name == 'model' and model != method.config.model_id:
            raise RunError('critic_and_revision_model_ids_differ')
    files, stages = pipeline(case, method, root=Path(root), approvals=approvals,
                             first_critic_report=first_critic_report, generation_report=generation_report)
    hashes = _write(Path(out_dir), files)
    result = files['REVISION_RESULT.json']
    config = getattr(method, 'config', None)
    manifest = {
        'schema_version': MANIFEST_VERSION, 'runner_version': RUNNER_VERSION, 'case': case,
        'planted_defect_fixture': case == 'planted', 'method': result['method'],
        'model_configuration': config.public_settings() if config is not None else None,
        'source_snapshot': _source_snapshot(Path(root)), 'stages': stages, 'artifacts': hashes,
        'approvals_sha256': digest(approvals), 'model_inference': inference_status(result),
        'wall_seconds': round(time.monotonic() - started, 3),
        'interpretation': INTERPRETATION[case],
        'planted_finding_approval': APPROVAL_NOTE if case == 'planted' else None,
        'second_critic_role': SECOND_CRITIC_ROLE, 'relation_to_rq4': RQ4_RELATION,
        'safety_claim_verified': False}
    path = Path(out_dir) / 'RUN_MANIFEST.json'
    if path.exists():  # a repeat into the same directory: everything but the timing must be identical
        previous = _load(path)
        if {k: v for k, v in previous.items() if k != 'wall_seconds'} != {
                k: v for k, v in manifest.items() if k != 'wall_seconds'}:
            from integration.orchestrator import OrchestrationError
            raise OrchestrationError('output_collision_existing_manifest_differs:' + str(path))
        return previous
    _write(Path(out_dir), {'RUN_MANIFEST.json': manifest})
    return manifest


def manifest_issues(manifest, saved, recomputed_stages, current_snapshot, *, allow_other_source=False):
    """Every way the manifest disagrees with the saved outputs, the recomputation or the source checkout."""
    issues = []
    if not isinstance(manifest, dict) or set(manifest) != set(MANIFEST_KEYS):
        return ['manifest_fields']
    result = saved.get('REVISION_RESULT.json')
    if result is None:
        return ['missing_artifact:REVISION_RESULT.json']
    if (manifest['schema_version'], manifest['runner_version']) != (MANIFEST_VERSION, RUNNER_VERSION):
        issues.append('manifest_version')
    case = manifest['case']
    if case not in INTERPRETATION:
        return issues + ['manifest_case']
    expected_text = {'planted_defect_fixture': case == 'planted', 'interpretation': INTERPRETATION[case],
                     'planted_finding_approval': APPROVAL_NOTE if case == 'planted' else None,
                     'second_critic_role': SECOND_CRITIC_ROLE, 'relation_to_rq4': RQ4_RELATION,
                     'safety_claim_verified': False}
    issues += ['manifest_' + key for key, value in expected_text.items() if manifest[key] != value]
    # exact artifact set and hashes
    expected = expected_artifacts(result)
    if set(manifest['artifacts']) != expected:
        issues.append('manifest_artifact_set')
    if set(saved) != expected:
        issues.append('saved_artifact_set')
    issues += [f'artifact_hash:{name}' for name, sha in manifest['artifacts'].items()
               if name not in saved or _file_sha256(saved[name]) != sha]
    # recomputed stage summary, approvals, inference status
    if manifest['stages'] != recomputed_stages:
        issues.append('manifest_stages_differ_from_recomputation')
    if manifest['approvals_sha256'] != digest(saved['REVISION_REQUEST.json']['approvals']):
        issues.append('manifest_approvals_digest')
    if manifest['model_inference'] != inference_status(result):
        issues.append('manifest_model_inference_status')
    # method and model configuration binding
    method, config = manifest['method'], manifest['model_configuration']
    if method != result['method']:
        issues.append('manifest_method')
    if method.get('kind') == 'model':
        if not isinstance(config, dict) or config.get('model_id') != method.get('name') or (
                config.get('model_revision') or 'unpinned') != method.get('version'):
            issues.append('manifest_model_configuration_binding')
        traced = (result.get('trace') or {}).get('configuration')
        if traced is not None and traced != config:
            issues.append('manifest_model_configuration_differs_from_trace')
        if result['reply_status'] != 'not_called' and traced is None:
            issues.append('model_trace_missing_configuration')
    elif config is not None:
        issues.append('manifest_model_configuration_without_model')
    # source commit and provenance
    snapshot = manifest['source_snapshot']
    if not isinstance(snapshot, dict) or set(snapshot) != set(SNAPSHOT_KEYS) or not re.fullmatch(
            r'[0-9a-f]{40}', str(snapshot.get('commit'))):
        issues.append('manifest_source_snapshot')
    elif not allow_other_source and (snapshot['commit'], snapshot['working_tree_changes_sha256']) != (
            current_snapshot['commit'], current_snapshot['working_tree_changes_sha256']):
        issues.append('verified_on_different_source_than_run')
    if not isinstance(manifest['wall_seconds'], (int, float)) or manifest['wall_seconds'] < 0:
        issues.append('manifest_wall_seconds')
    # no artifact may claim verified safety
    for name in ('REVISION_RESULT.json', 'CRITIC_REPORT_1.json', 'CRITIC_REPORT_2.json', 'FOLLOWUP.json'):
        if name in saved and saved[name].get('safety_claim_verified') is not False:
            issues.append('safety_claim_verified:' + name)
    return issues


def verify(out_dir, *, root=ROOT, allow_other_source=False, generation_report=None):
    """Recompute every deterministic step from saved outputs, replay a saved model reply, and check the manifest
    against all of it. Returns a list of issues (empty: verified)."""
    from drafter.revision import r1v3 as RV
    from integration.orchestrator import _source_snapshot
    out_dir = Path(out_dir)
    try:
        manifest = _load(out_dir / 'RUN_MANIFEST.json')
    except (OSError, ValueError):
        return ['manifest_unreadable']
    try:
        paths = [path for path in sorted(out_dir.glob('*.json')) if path.name != 'RUN_MANIFEST.json']
        saved = {path.name: _load(path) for path in paths}
        if not set(REQUIRED_FILES) <= set(saved) or not isinstance(manifest, dict):
            return ['missing_core_artifacts']
        result = saved['REVISION_RESULT.json']
        method = result['method']
        if method['kind'] == 'deterministic':
            replay = RV.TemplateMethod()
        else:
            completion = ((result.get('trace') or {}).get('completion') or {})
            replay = RV.ReplayMethod(method['name'], method['version'], completion.get('text'), result.get('trace'))
            replay.kind = method['kind']
        approvals = saved['REVISION_REQUEST.json']['approvals']
        files, stages = pipeline(manifest.get('case'), replay, root=Path(root), approvals=approvals,
                                 first_critic_report=saved['CRITIC_REPORT_1.json'],
                                 generation_report=generation_report)
        issues = manifest_issues(manifest, saved, stages, _source_snapshot(Path(root)),
                                 allow_other_source=allow_other_source)
        if isinstance(manifest.get('artifacts'), dict):
            issues += [f'artifact_hash:{path.name}' for path in paths if path.name in manifest['artifacts']
                       and hashlib.sha256(path.read_bytes()).hexdigest() != manifest['artifacts'][path.name]]
    except Exception as error:  # any failure to recompute is a verification failure, reported, not raised
        return ['recomputation_failed:' + type(error).__name__ + ':' + str(error)[:200]]
    for name in FILES:
        if (name in files) != (name in saved):
            issues.append('stage_presence:' + name)
        elif name in files and digest(files[name]) != digest(saved[name]):
            issues.append('recomputed_differs:' + name)
    return sorted(set(issues))


def attach_second_critic_report(run_dir, second_report, out_path, *, root=ROOT, require_model_review=False,
                                generation_report=None):
    """Build a follow-up from a verified revision and its separately run second Critic."""
    from integration.orchestrator import _atomic_new_or_identical

    run_dir = Path(run_dir)
    out_path = Path(out_path)
    if out_path.resolve().parent == run_dir.resolve():
        raise RunError('separate_followup_requires_a_subdirectory_or_external_path')
    issues = verify(run_dir, root=root, generation_report=generation_report)
    if issues:
        raise RunError('revision_run_verification_failed: ' + ', '.join(issues))
    followup = confirmed_second_critic_followup(run_dir, second_report, require_model_review=require_model_review)
    _atomic_new_or_identical(out_path, canonical(followup) + b'\n')
    return followup


def confirmed_second_critic_followup(run_dir, second_report, *, require_model_review=False):
    """Recompute a second-Critic follow-up for an already verified Revision run."""
    from drafter.revision import r1v3 as RV

    run_dir = Path(run_dir)
    revision_request = _load(run_dir / 'REVISION_REQUEST.json')
    result = _load(run_dir / 'REVISION_RESULT.json')
    if result['status'] != 'revised':
        raise RunError('second_critic_requires_accepted_revision')
    second_request = _load(run_dir / 'CRITIC_REQUEST_2.json')
    objects = second_request['drafter_request']['requirement_configuration']['protected_objects']
    validate_saved_critic_report(second_request, second_report, objects)
    if require_model_review:
        first_settings = _completed_model_settings(revision_request['critic_report'])
        if _completed_model_settings(second_report) != first_settings:
            raise RunError('second_critic_model_settings_differ')
    return RV.followup(revision_request, result, second_request, second_report)



PROMPT_CHOICES = {'frozen-v1': 'revision-r1v3-prompt/0.1.0', 'remediation-v2': 'revision-r1v3-prompt/0.2.0-remediation-dev'}
CRITIC_DEFAULTS = {'model': 'Qwen/Qwen3-32B', 'temperature': 0.6, 'max_tokens': 8192}


def new_critic_llm(base_url, model=CRITIC_DEFAULTS['model'], temperature=CRITIC_DEFAULTS['temperature'],
                   max_tokens=CRITIC_DEFAULTS['max_tokens']):
    """The R1 v3 Critic client with the Task 8B settings (the same as `python -m critic ... --backend openai
    --temperature 0.6 --max-tokens 8192 --json-mode --disable-thinking`)."""
    from critic import llm as L
    return L.OpenAICompatibleLLM(base_url=base_url, model=model, temperature=temperature, max_tokens=max_tokens,
                                 extra_body={'response_format': {'type': 'json_object'},
                                             'chat_template_kwargs': {'enable_thinking': False}})


def critic_llm_from_settings(settings):
    """A Critic client that reproduces a saved report's recorded settings exactly, so the second Critic runs with the
    same configuration as the first. Raises if the reconstruction differs."""
    from critic import llm as L
    extra = {k: v for k, v in (settings.get('extra_body') or {}).items()}
    aliases = [m for m in settings.get('accepted_models') or [] if m != settings.get('model')]
    llm = L.OpenAICompatibleLLM(base_url=settings['base_url'], model=settings['model'],
                                temperature=settings['temperature'], max_tokens=settings['max_tokens'],
                                timeout=settings.get('timeout_s', 600), extra_body=extra, accepted_models=aliases)
    if llm.settings() != settings:
        raise RunError('second_critic_settings_cannot_reproduce_first_report')
    return llm


def _new_json(path, value):
    from integration.orchestrator import _atomic_new_or_identical
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return _atomic_new_or_identical(path, canonical(value) + b'\n')


CONDITION_B_PACKAGE = Path('evaluation/m4_20261127/integration/task8b_revision_r1v3/prompt_remediation_v1')
CONDITION_B_UNCHANGED_SOURCES = ('critic/llm.py', 'critic/r1v3.py', 'drafter/llm.py')
CONDITION_B_CHANGED_SOURCES = {
    'drafter/revision/r1v3.py': 'adds the versioned prompt selection; the frozen prompt stays the default',
    'integration/revision_r1v3.py': ('adds run-chain and framework hooks; checks saved request raw bytes against '
                                    'the frozen registry hash separately from rebuilt/saved canonical equality')}
# Approved git blobs for the two replaced files, kept outside them (a file cannot hold its own hash). Any edit to
# either file needs a reviewed update of this record, or Condition B refuses to run.
CONDITION_B_SOURCE_APPROVAL = Path('evaluation/m4_20261127/integration/task8b_revision_r1v3/'
                                   'CONDITION_B_SOURCE_APPROVAL.json')


def checkout_status(root=ROOT):
    """(commit, clean) for the execution checkout. Untracked files count as changes; ignored files do not."""
    import subprocess
    try:
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=str(root), text=True,
                                         stderr=subprocess.DEVNULL).strip()
        dirty = subprocess.check_output(['git', 'status', '--porcelain'], cwd=str(root), text=True,
                                        stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        return None, False
    return commit, not dirty.strip()


# Runtime code may differ from the pinned commit only by these approved files. Tests and the separate Task 9
# evaluation script are not executed by the chain or the framework.
CONDITION_B_RUNTIME_PATHS = ('drafter', 'critic', 'integration', 'evaluation/r1_v4', 'schemas')
CONDITION_B_NOT_EXECUTED = ('integration/evaluate_critic_r1v3.py',)


def changed_since(root, commit, paths=CONDITION_B_RUNTIME_PATHS):
    """Files under paths that differ from commit in the working tree, untracked files included. None if the pinned
    commit is not in this clone."""
    import subprocess
    try:
        changed = subprocess.check_output(['git', 'diff', '--name-only', commit, '--', *paths], cwd=str(root),
                                          text=True, stderr=subprocess.DEVNULL).split()
        new = subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard', '--', *paths],
                                      cwd=str(root), text=True, stderr=subprocess.DEVNULL).split()
    except (OSError, subprocess.CalledProcessError):
        return None
    return sorted(set(changed) | set(new))


def _git_blob(path):
    data = Path(path).read_bytes()
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def condition_b_bindings(planned_request, first_report, approvals, *, prompt_version, model_config, seeds,
                         saved_request_path, root=ROOT, package=None):
    """Check, before any model call, every binding the frozen remediation package fixes: package files, prompt,
    request, report and approval, permitted information, response schema, messages, model configuration and the
    Critic and model-client sources. Returns the check record; raises RunError listing every mismatch."""
    from dataclasses import replace
    from jsonschema import Draft202012Validator
    from evaluation.r1_v4.provenance import strict_loads
    from drafter.llm import load_local_model_config
    from drafter.revision import r1v3 as RV
    root = Path(root)
    package = root / (package or CONDITION_B_PACKAGE)
    registry, readiness = _load(package / 'REGISTRY.json'), _load(package / 'CPU_READINESS.json')
    issues = []
    # the package itself is unchanged
    for line in (package / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        if line.strip():
            expected, name = line.split(None, 1)
            target = package / name.strip().lstrip('*')
            if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
                issues.append('package_file_changed:' + name.strip())
    # prompts
    b, a = registry['condition_b'], registry['condition_a']
    prompt = RV.prompt_text(prompt_version)
    if prompt_version != b['prompt_version']:
        issues.append('prompt_version')
    if hashlib.sha256(prompt.encode('utf-8')).hexdigest() != b['prompt_sha256'] or prompt != (
            package / b['prompt_path']).read_text(encoding='utf-8'):
        issues.append('prompt_text')
    frozen = RV.prompt_text(RV.PROMPT_VERSION)
    if hashlib.sha256(frozen.encode('utf-8')).hexdigest() != a['prompt_sha256'] or RV.PROMPT_VERSION != a['prompt_version']:
        issues.append('frozen_prompt_changed')
    # first report, approval and request
    binding = registry['approval_binding']
    if digest(first_report) != binding['report_sha256']:
        issues.append('first_critic_report')
    if digest(approvals) != binding['approval_sha256']:
        issues.append('approvals')
    if [(row.get('criticism_id'), row.get('decision'), row.get('critic_report_sha256')) for row in approvals] != [
            (binding['finding_id'], 'approved', binding['report_sha256'])]:
        issues.append('approval_row')
    # The registry's request_sha256 is a byte hash of the saved artifact. The request writer emits
    # canonical JSON followed by a newline, so this raw hash intentionally differs from digest(obj),
    # which hashes canonical JSON without the newline. Check both representations independently.
    saved_request_bytes = None
    saved_request = None
    try:
        saved_request_bytes = Path(saved_request_path).read_bytes()
        saved_request = strict_loads(saved_request_bytes.decode('utf-8'))
    except (OSError, UnicodeDecodeError, ValueError, TypeError):
        issues.append('revision_request_file_missing_or_invalid')
    registry_request_hashes = {row['request_sha256'] for row in a['saved_responses']}
    if len(registry_request_hashes) != 1:
        issues.append('revision_request_registry_hash_inconsistent')
    request_raw_sha256 = hashlib.sha256(saved_request_bytes).hexdigest() if saved_request_bytes is not None else None
    request_canonical_sha256 = digest(planned_request)
    saved_request_canonical_sha256 = digest(saved_request) if saved_request is not None else None
    request_canonical_matches_saved = (saved_request is not None and
                                       canonical(planned_request) == canonical(saved_request))
    if registry_request_hashes and request_raw_sha256 not in registry_request_hashes:
        issues.append('revision_request_file_sha256')
    if not request_canonical_matches_saved:
        issues.append('revision_request_canonical')
    # permitted information, schema and messages
    info = RV.permitted_information(planned_request)
    schema = RV.reply_schema(info)
    try:
        Draft202012Validator.check_schema(schema)
    except Exception:
        issues.append('response_schema_invalid')
    if digest(info) != readiness['permitted_information_sha256']:
        issues.append('permitted_information')
    if digest(schema) != readiness['response_schema_sha256']:
        issues.append('response_schema')
    sent, frozen_sent = RV.messages(info, prompt_version), RV.messages(info, RV.PROMPT_VERSION)
    if [m['role'] for m in sent] != ['system', 'user'] or sent[0]['content'] != prompt or \
            sent[1]['content'] != canonical(info).decode('utf-8') or sent[1] != frozen_sent[1]:
        issues.append('messages')
    # model configuration and seeds
    config = load_local_model_config(model_config)
    if list(seeds) != list(b['planned_seeds']):
        issues.append('seeds')
    for seed in seeds:
        if replace(config, seed=seed).public_settings() != {**registry['model_configuration'], 'seed': seed}:
            issues.append('model_configuration:seed' + str(seed))
    # the first report's Critic settings are the ones the second Critic will reuse
    try:
        critic_settings = _completed_model_settings(first_report)
        if critic_settings['model'] != config.model_id:
            issues.append('critic_and_revision_model_ids_differ')
    except RunError:
        issues.append('first_critic_report_not_a_completed_model_review')
        critic_settings = None
    # sources: three unchanged from the pinned commit, two replaced by approved versions, in a clean checkout
    blobs = {rel: _git_blob(root / rel) for rel in (*CONDITION_B_UNCHANGED_SOURCES, *CONDITION_B_CHANGED_SOURCES)}
    pinned = registry['source_component_git_blobs']
    issues += ['source_changed:' + rel for rel in CONDITION_B_UNCHANGED_SOURCES if blobs[rel] != pinned[rel]]
    approval = _load(root / CONDITION_B_SOURCE_APPROVAL)
    approved = approval.get('approved_replacement_blobs') or {}
    if set(approved) != set(CONDITION_B_CHANGED_SOURCES) or approval.get('pinned_commit') != registry['execution_commit']:
        issues.append('source_approval_record')
    issues += ['source_not_approved:' + rel for rel in CONDITION_B_CHANGED_SOURCES
               if blobs[rel] != approved.get(rel, {}).get('blob') or pinned[rel] != approved.get(rel, {}).get(
                   'replaces_pinned_blob')]
    added = approval.get('approved_new_sources') or {}
    issues += ['source_not_approved:' + rel for rel, row in added.items() if _git_blob(root / rel) != row.get('blob')]
    changed = changed_since(root, registry['execution_commit'])
    if changed is None:
        issues.append('pinned_commit_unavailable')
    else:
        allowed = {*CONDITION_B_CHANGED_SOURCES, *added, *CONDITION_B_NOT_EXECUTED,
                   'drafter/revision/prompts/' + RV.PROMPT_FILES[prompt_version] if prompt_version in RV.PROMPT_FILES else ''}
        issues += ['unapproved_change_since_pinned_commit:' + rel for rel in changed
                   if rel not in allowed and '/tests/' not in '/' + rel]
    commit, clean = checkout_status(root)
    if not clean:
        issues.append('execution_checkout_not_clean')
    if issues:
        raise RunError('condition_b_binding_mismatch: ' + ', '.join(issues))
    return {'schema_version': 'm4-condition-b-binding-check/0.2.0', 'status': 'pass', 'model_requests_sent': 0,
            'package': str(package), 'registry_sha256': digest(registry),
            'prompt_version': prompt_version, 'prompt_sha256': b['prompt_sha256'],
            'revision_request_sha256': digest(planned_request), 'first_critic_report_sha256': digest(first_report),
            'revision_request_raw_file_sha256': request_raw_sha256,
            'revision_request_registry_raw_file_sha256': next(iter(registry_request_hashes))
            if len(registry_request_hashes) == 1 else None,
            'revision_request_canonical_sha256': request_canonical_sha256,
            'saved_revision_request_canonical_sha256': saved_request_canonical_sha256,
            'revision_request_raw_file_matches_registry': request_raw_sha256 in registry_request_hashes,
            'revision_request_canonical_matches_saved': request_canonical_matches_saved,
            'approvals_sha256': digest(approvals), 'permitted_information_sha256': digest(info),
            'response_schema_sha256': digest(schema), 'messages_sha256': digest(sent),
            'model_configuration': registry['model_configuration'], 'seeds': list(seeds),
            'second_critic_settings': critic_settings, 'execution_commit': commit, 'execution_checkout_clean': clean,
            'source_approval_sha256': digest(approval), 'changed_since_pinned_commit': changed,
            'sources': {rel: {'blob': blobs[rel], 'pinned_blob': pinned[rel],
                              'equal_to_pinned': blobs[rel] == pinned[rel],
                              'approved_replacement': rel in CONDITION_B_CHANGED_SOURCES,
                              'note': CONDITION_B_CHANGED_SOURCES.get(rel)} for rel in blobs}}


# A host-accepted revision, a schema-valid abstention, or no actionable finding. Anything else (missing, unparseable,
# malformed, findings not answered once, refused edit, failed validation) is a failure even if the completion was ok.
VALID_REVISION_OUTCOMES = ('revised', 'abstained', 'skipped_no_actionable_findings')


def _second_critic(out, second_request, llm, require_model_review, root, generation_report):
    """One second-Critic call for an accepted revision. A failed, incomplete or rejected review is saved and reported,
    never retried, and does not stop the remaining seeds."""
    record = {'status': None, 'review_status': None, 'detail': None, 'report': None, 'followup': None}
    second = None
    try:
        from critic.critic import review  # the same entry point as `python -m critic`
        second = review(second_request, llm)
    except Exception as error:  # the call itself raised: nothing to save but the error
        record.update(status='failed', detail=type(error).__name__ + ': ' + str(error)[:300])
    if second is not None:
        _new_json(out / 'model-second' / 'CRITIC_REPORT_2_MODEL.json', second)
        record.update(report=str(out / 'model-second' / 'CRITIC_REPORT_2_MODEL.json'),
                      review_status=second.get('review_status'), detail=second.get('status_detail'))
        try:
            followup = attach_second_critic_report(out, second, out / 'model-second' / 'FOLLOWUP_MODEL.json',
                                                   root=root, require_model_review=require_model_review,
                                                   generation_report=generation_report)
        except Exception as error:
            finish = ((second.get('llm') or {}).get('response') or {}).get('finish_reason')
            status = ('rejected' if second.get('review_status') == 'completed'
                      else 'incomplete' if finish not in (None, 'stop') else 'failed')
            record.update(status=status, detail=(record['detail'] + '; ' if record['detail'] else '') + str(error)[:300])
        else:
            record.update(status='completed', followup={
                'all_answered_findings_resolved': followup['all_answered_findings_resolved'],
                'new_problem_flagged_by_second_critic': followup['new_problem_flagged_by_second_critic'],
                'scope_and_evidence_preserved': followup['scope_and_evidence_preserved']})
    if record['status'] != 'completed':
        _new_json(out / 'model-second' / 'SECOND_CRITIC_FAILURE.json',
                  {'status': record['status'], 'review_status': record['review_status'], 'detail': record['detail'],
                   'retried': False, 'safety_claim_verified': False})
    return record


def run_chain(case, run_root, *, prompt, seeds, model_config=None, authorized=False, base_url=None,
              first_critic_report=None, approvals=None, expected_revision_request_sha256=None, root=ROOT,
              require_model_review=True, critic_llm=None, revision_method=None, protected_paths=(),
              protocol='development', generation_report=None, saved_request_path=None):
    """The Task 8B part of the framework from one entry point.

    1. First Critic: reuse a saved report (--first-critic-report) or run the model-backed Critic now and save it with
       a blank approval form. If findings need a human decision and no approvals are given, stop there.
    2. Before any Revision call: rebuild the Revision request and check its bindings (for protocol condition-b,
       against the frozen remediation package).
    3. For each seed: one Revision call with the chosen prompt, then `verify`.
    4. Only for an accepted revision: one model-backed second Critic with the first report's exact settings, then the
       follow-up comparison. A failed second Critic is saved and reported, and the next seed still runs.
    No retries; every output directory must be new. critic_llm and revision_method are test hooks (scripted replies);
    the command line never sets them. generation_report is a fresh accepted Drafter run from the framework; the
    saved Task 8A run is used when it is None.
    """
    from drafter.revision import r1v3 as RV
    root, run_root = Path(root).resolve(), Path(run_root).resolve()
    if run_root.is_relative_to(root) or root.is_relative_to(run_root):
        raise RunError('output_dir_must_be_outside_the_repository')
    for protected in protected_paths:  # saved inputs (e.g. the original run) stay read-only
        protected = Path(protected).resolve()
        if run_root.is_relative_to(protected) or protected.is_relative_to(run_root):
            raise RunError('output_dir_overlaps_saved_inputs:' + str(protected))
    if prompt not in PROMPT_CHOICES:
        raise RunError('unknown_prompt_choice:' + str(prompt))
    if protocol not in ('development', 'condition-b'):
        raise RunError('unknown_protocol:' + str(protocol))
    if protocol == 'condition-b' and saved_request_path is None:
        raise RunError('condition_b_requires_original_saved_revision_request')
    if protocol != 'condition-b' and saved_request_path is not None:
        raise RunError('original_saved_revision_request_only_valid_for_condition_b')
    if protocol == 'condition-b' and (case, prompt, generation_report, first_critic_report is None, approvals is None,
                                      require_model_review) != ('planted', 'remediation-v2', None, False, False, True):
        raise RunError('condition_b_requires_planted_remediation_v2_saved_report_approvals_and_model_review')
    if len(set(seeds)) != len(list(seeds)):
        raise RunError('duplicate_seeds')
    prompt_version = PROMPT_CHOICES[prompt]
    if revision_method is None and not authorized:
        raise RunError('model_execution_not_authorized: pass --authorize-model-execution')
    case_dir, first_dir = run_root / case, run_root / case / 'first'
    tag = {'frozen-v1': 'qwen-v1', 'remediation-v2': 'qwen-v2'}[prompt]
    outs = [case_dir / f'{tag}-seed{seed}' for seed in seeds]
    # Every output this run could write is checked now, before the first model call, so a collision can never
    # surface after a request has been spent.
    planned_outputs = [*outs, case_dir / f'CHAIN_SUMMARY_{tag}.json', case_dir / 'CONDITION_B_BINDING_CHECK.json']
    if first_critic_report is None:
        planned_outputs += [first_dir / name for name in ('CRITIC_REQUEST_1.json', 'CRITIC_REPORT_1.json',
                                                          'APPROVALS.blank.json')]
    existing = [str(path) for path in planned_outputs if path.exists()]
    if existing:
        raise RunError('output_directory_exists:' + ', '.join(existing))
    revision_model = None
    if revision_method is None:  # the Revision configuration must load before any request, Critic included
        if not model_config:
            raise RunError('model_config_required')
        from drafter.llm import load_local_model_config
        try:
            revision_model = load_local_model_config(model_config).model_id
        except Exception as error:
            raise RunError('model_config_invalid: ' + str(error)[:200]) from error
    if first_critic_report is None and critic_llm is None and not base_url:
        raise RunError('base_url_required_to_run_the_first_critic')
    if require_model_review and revision_model is not None:
        critic_model = (_completed_model_settings(first_critic_report)['model'] if first_critic_report is not None
                        else CRITIC_DEFAULTS['model'] if critic_llm is None else revision_model)
        if critic_model != revision_model:
            raise RunError('critic_and_revision_model_ids_differ')
    request, report, argument = load_inputs(root, generation_report)
    objects = request['requirement_configuration']['protected_objects']
    summary = {'schema_version': 'm4-revision-r1v3-chain/0.2.0', 'case': case, 'protocol': protocol,
               'prompt_choice': prompt, 'prompt_version': prompt_version, 'prompt_sha256': hashlib.sha256(
                   RV.prompt_text(prompt_version).encode('utf-8')).hexdigest(),
               'drafter_generation_report_sha256': digest(report), 'seeds': list(seeds), 'first_critic': None,
               'runs': [], 'retries': 0, 'safety_claim_verified': False}
    first_request = first_critic_request(case, request, report, argument, root)
    if first_critic_report is None:
        if critic_llm is None and not base_url:
            raise RunError('base_url_required_to_run_the_first_critic')
        first_critic_report = critic(first_request, objects, critic_llm or new_critic_llm(base_url))
        _new_json(first_dir / 'CRITIC_REQUEST_1.json', first_request)
        _new_json(first_dir / 'CRITIC_REPORT_1.json', first_critic_report)
        summary['first_critic'] = {'source': 'run_now', 'report': str(first_dir / 'CRITIC_REPORT_1.json')}
    else:
        validate_saved_critic_report(first_request, first_critic_report, objects)
        summary['first_critic'] = {'source': 'saved_report'}
    summary['first_critic']['report_sha256'] = digest(first_critic_report)
    summary['first_critic']['review_status'] = first_critic_report.get('review_status')
    if require_model_review:  # the production path: the first review must be a completed model-backed review
        _completed_model_settings(first_critic_report)
    blank = prepare_approvals(case, first_critic_report, root=root, require_model_review=require_model_review,
                              generation_report=generation_report)
    if blank and approvals is None:  # mandatory human approval gate
        _new_json(first_dir / 'APPROVALS.blank.json', blank)
        summary['status'] = 'awaiting_human_decision'
        summary['approval_form'] = str(first_dir / 'APPROVALS.blank.json')
        summary['pending_findings'] = [row['criticism_id'] for row in blank]
        return summary
    approvals = [] if approvals is None else approvals
    # Check the exact Revision request before any model call, so a binding mismatch never spends a request.
    try:
        planned = RV.build_request(first_request, first_critic_report, revision_id=case + '-revision-1',
                                   approvals=approvals)
    except RV.ContractError as error:
        raise RunError('approvals_invalid: ' + ', '.join(getattr(error, 'issues', [str(error)]))) from error
    summary['revision_request_sha256'] = digest(planned)
    # An approval form that is malformed, incomplete or bound to another report is refused; one that leaves a
    # finding undecided keeps the run at the approval gate. Neither can reach Revision or a completed status.
    approval_problems = RV.request_issues(planned)
    if approval_problems:
        raise RunError('approvals_invalid: ' + ', '.join(approval_problems))
    pending = [finding['criticism_id'] for finding, status in RV.classify(planned) if status == RV.NEEDS_DECISION]
    if pending:
        summary['status'] = 'awaiting_human_decision'
        summary['pending_findings'] = pending
        return summary
    if expected_revision_request_sha256 and digest(planned) != expected_revision_request_sha256:
        raise RunError('revision_request_differs_from_the_expected_saved_request')
    if protocol == 'condition-b':
        check = condition_b_bindings(planned, first_critic_report, approvals, prompt_version=prompt_version,
                                     model_config=model_config, seeds=seeds,
                                     saved_request_path=saved_request_path, root=root)
        _new_json(case_dir / 'CONDITION_B_BINDING_CHECK.json', check)
        summary['binding_check'] = str(case_dir / 'CONDITION_B_BINDING_CHECK.json')
    second_llm = critic_llm if critic_llm is not None else critic_llm_from_settings(
        _completed_model_settings(first_critic_report)) if require_model_review else None
    try:
        _run_seeds(case, seeds, outs, summary, root=root, approvals=approvals, prompt_version=prompt_version,
                   model_config=model_config, authorized=authorized, revision_method=revision_method,
                   first_critic_report=first_critic_report, require_model_review=require_model_review,
                   generation_report=generation_report, second_llm=second_llm)
    except Exception as error:  # an integrity stop: record what already ran, then stop
        done = len(summary['runs'])
        summary.update(status='stopped', stop_reason=type(error).__name__ + ': ' + str(error)[:300],
                       stopped_at_seed=seeds[done] if done < len(seeds) else None,
                       stopped_at_out_dir=str(outs[done]) if done < len(seeds) else None,
                       not_run_seeds=list(seeds[done + 1:]), failed_seeds=list(seeds[done:done + 1]))
        _new_json(case_dir / f'CHAIN_SUMMARY_{tag}.json', summary)
        raise
    failed = [row['seed'] for row in summary['runs'] if row['second_critic'] in ('failed', 'incomplete', 'rejected')
              or row['revision_outcome'] != 'valid'
              or row['model_inference'].get('status') in ('failed_before_request', 'attempted_failed')]
    summary['status'] = 'completed_with_failures' if failed else 'completed'
    summary['failed_seeds'] = failed
    _new_json(case_dir / f'CHAIN_SUMMARY_{tag}.json', summary)
    return summary


def _run_seeds(case, seeds, outs, summary, *, root, approvals, prompt_version, model_config, authorized,
               revision_method, first_critic_report, require_model_review, generation_report, second_llm):
    """One Revision call per seed, verify, and the second Critic for an accepted revision. Rows go into summary
    as each seed finishes, so a stop still leaves a record of every request already sent."""
    for seed, out in zip(seeds, outs):
        method = revision_method(seed, prompt_version) if revision_method else make_method(
            'model', model_config, authorized, seed, prompt_version)
        manifest = run(case, 'model', out, root=root, approvals=approvals, method=method,
                       first_critic_report=first_critic_report, require_model_review=require_model_review,
                       generation_report=generation_report)
        revision_request = _load(out / 'REVISION_REQUEST.json')
        if digest(revision_request) != summary['revision_request_sha256']:
            raise RunError('revision_request_differs_from_the_planned_request:' + str(out))
        issues = verify(out, root=root, generation_report=generation_report)
        if issues:
            raise RunError('verify_failed:' + str(out) + ': ' + ', '.join(issues))
        row = {'seed': seed, 'out_dir': str(out), 'revision': manifest['stages']['revision'],
               'revision_outcome': ('valid' if manifest['stages']['revision'] in VALID_REVISION_OUTCOMES
                                    else 'invalid_or_missing'),
               'model_inference': manifest['model_inference'], 'revision_request_sha256': digest(revision_request),
               'second_critic': 'not_applicable', 'second_critic_detail': None, 'followup': None}
        if (out / 'CRITIC_REQUEST_2.json').exists():
            llm2 = second_llm if second_llm is not None else critic_llm_from_settings(
                _completed_model_settings(first_critic_report))
            record = _second_critic(out, _load(out / 'CRITIC_REQUEST_2.json'), llm2, require_model_review, root,
                                    generation_report)
            row.update(second_critic=record['status'], second_critic_review_status=record['review_status'],
                       second_critic_detail=record['detail'], followup=record['followup'])
        summary['runs'].append(row)


def _input_run_roots(*files):
    """The run directory each saved input belongs to (<run root>/<case>/first/<file> -> <run root>, and
    <framework run>/task8b/<case>/first/<file> -> <framework run>)."""
    roots = []
    for f in files:
        if f:
            f = Path(f).resolve()
            run_root = f.parents[2] if f.parent.name == 'first' and len(f.parents) > 2 else f.parent
            # a framework run keeps the chain under <run root>/task8b: protect the whole framework run
            run_root = run_root.parent if run_root.name == 'task8b' else run_root
            # any input inside an earlier framework run (e.g. its drafter/ report) protects that whole run
            for folder in (f.parent, *f.parent.parents):
                if any(folder.glob('FRAMEWORK_MANIFEST*.json')):
                    run_root = folder if run_root.is_relative_to(folder) else run_root
                    break
            roots.append(run_root)
    return roots


def main(argv=None):
    parser = argparse.ArgumentParser(prog='python -m integration.revision_r1v3', description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('check-fixture', help='confirm the committed planted-defect fixture matches its builder')
    write = sub.add_parser('write-fixture', help='write the planted-defect fixture (only if absent)')
    write.add_argument('--out', default=str(FIXTURE))
    prepare = sub.add_parser('prepare', help='build the first Critic request from the saved Task 8A inputs')
    prepare.add_argument('--case', choices=('genuine', 'planted'), required=True)
    prepare.add_argument('--out-dir', required=True)
    approvals = sub.add_parser('prepare-approvals', help='generate blank decisions bound to a saved Critic report')
    approvals.add_argument('--case', choices=('genuine', 'planted'), required=True)
    approvals.add_argument('--first-critic-report', required=True)
    approvals.add_argument('--out', required=True)
    r = sub.add_parser('run')
    r.add_argument('--case', choices=('genuine', 'planted'), required=True)
    r.add_argument('--method', choices=('template', 'model'), required=True)
    r.add_argument('--out-dir', required=True)
    r.add_argument('--model-config')
    r.add_argument('--approvals', help='JSON list of recorded human decisions bound to the first Critic report')
    r.add_argument('--first-critic-report', help='reuse the exact Critic report used for the approval decisions')
    r.add_argument('--authorize-model-execution', action='store_true')
    r.add_argument('--seed', type=int, help='override the model configuration seed (recorded in the manifest)')
    r.add_argument('--revision-prompt', choices=sorted(PROMPT_CHOICES), default='frozen-v1',
                   help='Revision prompt version (frozen-v1 reproduces the original run)')
    chain = sub.add_parser('run-chain', help='first Critic, approvals, Revision per seed, second Critic and follow-up')
    chain.add_argument('--case', choices=('genuine', 'planted'), required=True)
    chain.add_argument('--run-root', required=True, help='new or existing folder outside the repository')
    chain.add_argument('--revision-prompt', choices=sorted(PROMPT_CHOICES), required=True)
    chain.add_argument('--seeds', type=int, nargs='+', required=True)
    chain.add_argument('--model-config', required=True, help='Revision model configuration')
    chain.add_argument('--base-url', help='Critic endpoint; needed only to run the first Critic now')
    chain.add_argument('--first-critic-report', help='reuse this saved first Critic report')
    chain.add_argument('--approvals', help='recorded decisions bound to the first Critic report')
    chain.add_argument('--original-revision-request',
                       help='original saved seed-42 Revision request used for Condition B byte-integrity binding')
    chain.add_argument('--expected-revision-request-sha256',
                       help='stop unless each Revision request equals this saved request digest')
    chain.add_argument('--protocol', choices=('development', 'condition-b'), default='development',
                       help='condition-b checks every binding against the frozen remediation package first')
    chain.add_argument('--authorize-model-execution', action='store_true')
    v = sub.add_parser('verify')
    v.add_argument('--out-dir', required=True)
    v.add_argument('--allow-other-source', action='store_true',
                   help='verify on a different commit or working tree than the run (reported, not checked)')
    f = sub.add_parser('followup', help='check and attach a separately executed second Critic report')
    f.add_argument('--run-dir', required=True)
    f.add_argument('--second-critic-report', required=True)
    f.add_argument('--out', required=True)
    for command in (v, f):
        command.add_argument('--drafter-generation-report',
                             help='the accepted Drafter run the chain used, if not the saved Task 8A run')
    for command in (approvals, r, f):
        command.add_argument('--require-model-review', action='store_true',
                             help='require completed model-backed Critic review')
    args = parser.parse_args(argv)
    if args.command in ('check-fixture', 'write-fixture'):
        _, _, argument = load_inputs()
        text = fixture_text(argument)
        path = ROOT / (FIXTURE if args.command == 'check-fixture' else Path(args.out))
        if args.command == 'write-fixture':
            if path.exists():
                print('fixture exists; not overwritten', file=sys.stderr)
                return 1
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
            print('wrote', path.relative_to(ROOT))
            return 0
        ok = path.exists() and path.read_text(encoding='utf-8') == text
        print('PLANTED_DEFECT_DERIVATION.json ' + ('matches its builder' if ok else 'differs from its builder'))
        return 0 if ok else 1
    if args.command == 'prepare':
        request, report, argument = load_inputs()
        first_request = first_critic_request(args.case, request, report, argument)
        _write(Path(args.out_dir), {'CRITIC_REQUEST_1.json': first_request})
        print('First Critic request saved to', Path(args.out_dir) / 'CRITIC_REQUEST_1.json')
        return 0
    if args.command == 'prepare-approvals':
        from integration.orchestrator import _atomic_new_or_identical
        rows = prepare_approvals(args.case, _load(args.first_critic_report),
                                 require_model_review=args.require_model_review)
        payload = json.dumps(rows, indent=2, ensure_ascii=False) + '\n'
        _atomic_new_or_identical(Path(args.out), payload.encode('utf-8'))
        print(f'{len(rows)} findings for human review. Blank decisions saved to {args.out}')
        return 0
    if args.command == 'run':
        manifest = run(args.case, args.method, args.out_dir, model_config=args.model_config,
                       authorized=args.authorize_model_execution, approvals_path=args.approvals, seed=args.seed,
                       first_critic_report=_load(args.first_critic_report) if args.first_critic_report else None,
                       require_model_review=args.require_model_review,
                       prompt_version=PROMPT_CHOICES[args.revision_prompt])
        print(json.dumps({'case': manifest['case'], 'method': manifest['method'], 'stages': manifest['stages'],
                          'model_inference': manifest['model_inference'], 'out_dir': args.out_dir}, indent=2))
        return 0
    if args.command == 'run-chain':
        summary = run_chain(args.case, args.run_root, prompt=args.revision_prompt, seeds=args.seeds,
                            model_config=args.model_config, authorized=args.authorize_model_execution,
                            base_url=args.base_url,
                            first_critic_report=_load(args.first_critic_report) if args.first_critic_report else None,
                            approvals=_load(args.approvals) if args.approvals else None,
                            expected_revision_request_sha256=args.expected_revision_request_sha256,
                            protected_paths=_input_run_roots(args.first_critic_report, args.approvals,
                                                             args.original_revision_request),
                            protocol=args.protocol, saved_request_path=args.original_revision_request)
        print(json.dumps(summary, indent=2))
        return {'awaiting_human_decision': 3, 'completed_with_failures': 4}.get(summary['status'], 0)
    if args.command == 'followup':
        attach_second_critic_report(args.run_dir, _load(args.second_critic_report), args.out,
                                    require_model_review=args.require_model_review,
                                    generation_report=_load(args.drafter_generation_report)
                                    if args.drafter_generation_report else None)
        print('PASS: second Critic follow-up saved to', args.out)
        return 0
    issues = verify(args.out_dir, allow_other_source=args.allow_other_source,
                    generation_report=_load(args.drafter_generation_report) if args.drafter_generation_report else None)
    print('PASS: all saved outputs recomputed' if not issues else 'FAIL:\n- ' + '\n- '.join(issues))
    return 0 if not issues else 1


if __name__ == '__main__':
    sys.exit(main())

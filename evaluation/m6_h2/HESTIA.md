# M6 H2 execution handoff

Status: CPU rehearsal only. Do not schedule GPU time until preflight passes.
Run from the repository root with the project's Python environment. Keep
outputs outside Git in a private directory. Use a new directory per run.

## CPU rehearsal

For a single command that also saves the three condition previews:

    python -m evaluation.m6_h2.run_h2 rehearse --out "$HOME/m6-h2-rehearsal"

The output directory must be new. Use its results subdirectory for scoring.
The equivalent individual steps without the optional preview export follow.


    umask 077
    WORK=$(mktemp -d)
    python -m unittest evaluation.m6_h2.test_run_h2
    python -m evaluation.m6_h2.prepare_requests --output "$WORK/requests"
    python -m evaluation.m6_h2.prepare_pairs --requests "$WORK/requests" --output "$WORK/pairs"
    python -m evaluation.m6_h2.run_h2 offline --requests "$WORK/requests" --pairs "$WORK/pairs" --out "$WORK/demo"
    python -m evaluation.m6_h2.run_h2 score --out "$WORK/demo"

The scripted response is an empty findings list. Never report those counts
as performance. The two practice texts repeat across seven slots.

## Live prerequisites

This runner implements the independent R1 v3 admission route. The four
original Task 7C files in README.md establish the replay index only.
The retrospective replay row alone cannot authorize C. If only that row is
available, stop and agree on a separate retrospective protocol. Do not
promote it to an independent verdict.

Prepare a private H2_CONFIG JSON file. Use absolute paths. The example shows
one parent entry. Supply seven distinct entries. Each path must point to
a clean, accepted, non-fixture R1 v3 Critic request with eligible target
retrieval and one independently admitted assessment matching the Task 7C
witness. Review the entire control for unrelated defects. Copy the root
statement verbatim. Review hashes come from the independent review process.
The database is the approved RegistryV3 SQLite file.

    {
      "task7c": "/private/task7c",
      "source_root": "/private/sources",
      "database": "/private/registry.sqlite",
      "review_hashes": ["<trusted review hash>"],
      "parents": [
        {"path": "/private/parent01.json", "task_id": "<registered task>",
         "digest": "<canonical parent digest>", "reviewed_control": "<exact target goal>"}
      ]
    }

Compute each canonical parent digest with the repository helper:

    python -c 'import sys; from pathlib import Path; from evaluation.m6_h2.prepare_conditions import read,digest; print(digest(read(Path(sys.argv[1]))))' "$PARENT"

Preflight all seven before starting a server. Record the printed batch
digest for comparison with the run. Preserve the reviewed config privately.

    python -m evaluation.m6_h2.run_h2 preflight --config "${H2_CONFIG:?}"

## Hestia server

Follow the existing Task 8B GPU resource checks in
evaluation/m4_20261127/integration/task8b_revision_r1v3/prompt_remediation_v1/RUNBOOK.md.
Confirm two allocated GPUs, vLLM 0.31.0, XGrammar 0.2.7 and the local
Qwen/Qwen3-32B snapshot at revision 9216db5781bf21249d130ec9da846c4624c16137.
Set SERVER_PY, MODEL_SNAPSHOT, CUDA_VISIBLE_DEVICES and RUNS (private log
directory) for the allocation. Save the server log and environment details.
If an approved matching server is already running, skip startup.

    export CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:?}"
    export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
    "${SERVER_PY:?}" -m vllm.entrypoints.cli.main serve "${MODEL_SNAPSHOT:?}" \
      --served-model-name Qwen/Qwen3-32B --host 127.0.0.1 --port 8000 \
      --tensor-parallel-size 2 --dtype bfloat16 --max-model-len 24576 --max-num-seqs 1 \
      --gpu-memory-utilization 0.90 --enforce-eager \
      --default-chat-template-kwargs '{"enable_thinking":false}' \
      --structured-outputs-config '{"backend":"xgrammar"}' 2>&1 | tee "${RUNS:?}/VLLM_SERVER.log"

In a second shell on the same node, set H2_CONFIG, BATCH_DIGEST (the
reviewed preflight output) and H2_OUT (a fresh path). Verify the server
log and checkpoint manually. Model discovery confirms the name only.

    umask 077
    curl -fsS http://127.0.0.1:8000/v1/models
    python -m evaluation.m6_h2.run_h2 run --config "${H2_CONFIG:?}" --batch-digest "${BATCH_DIGEST:?}" --out "${H2_OUT:?}"
    python -m evaluation.m6_h2.run_h2 score --out "$H2_OUT" > "$H2_OUT/score.json"

## Interpretation and failures

Budget: 7 executions x 2 variants x 3 conditions x 3 repetitions = 126
calls. The repeat count and sampling settings follow M4 RQ3. Repeats are
nested within executions. The order is shuffled with seed 6467. Only the
view and v3 system prompt reach the model. T omits retrieved records, R
includes them, C also includes the independently admitted witness.
Object reviews and deterministic findings are withheld throughout.

The proposed target hit is any screened C05, C06, C07 or C12 on the
changed root. C07 hits are also counted separately. Report any control
objection and target control objections separately. Inspect those findings
before interpreting them as false alarms. Counts are per response. The
selected positives cannot measure the impact of incorrect Checker verdicts.

Keep batch.json, models.json, numbered response traces, complete.json and
score.json private. A failed or truncated call stops the run with its trace.
Preserve the directory and investigate before deciding on a new run.
There are no automatic retries. Scoring requires a complete batch and
replays screening. Keep the original preflight digest for independent
comparison with complete.json.

## Preparing parent arguments when source packages are supplied

The four Task 7C files alone cannot create source evidence packages or
independently admitted Checker results. For development-only Task 8C inputs,
stop before inference. Agree on a retrospective protocol with the coordinator
or use independent evidence meeting the existing requirements. Never change
the development flags on a source.

For approved packages, set SOURCES to a private JSON file with task7c and
a sources array of seven objects. Each object needs package (an absolute path
to an R1 v3 source package) and package_digest (its canonical digest).
Use packages with neutral Checker context. Review free text, source paths,
record IDs and coverage for accidental disclosures before generation.
Review the seven requests generated below. No model is called by parents.

    python -m evaluation.m6_h2.parents requests --config "${SOURCES:?}" --out "${REQUESTS:?}"

Only once generation is authorized, use the approved Drafter configuration
and a new reports directory. These seven Drafter calls are additional to
the 126 Critic calls. Reuse existing matching accepted runs when available.

    mkdir -m 700 "${REPORTS:?}" || exit 1
    for request in "$REQUESTS"/draft-*.json; do
      python -m drafter --generate "$request" --model-config "${DRAFTER_CONFIG:?}"         --out "$REPORTS/$(basename "$request")" || exit 1
    done

Add source_root, database and review_hashes to SOURCES. Add report (path to
the accepted run), assessments (path to a JSON array containing one request
and assessment pair), task_id and reviewed_control to each source. Review
the full argument before copying the exact control goal. Assemble checks the
Drafter trace and argument. The separate preflight verifies admission.

    python -m evaluation.m6_h2.parents assemble --config "$SOURCES" --out "${PARENTS:?}"
    export H2_CONFIG="$PARENTS/config.json"
    python -m evaluation.m6_h2.run_h2 preflight --config "$H2_CONFIG"

## Task 7C retrospective comparison

This separate controlled study asks whether showing an archived prediction
changes the Critic's objections. The independent admission experiment above
still requires qualified evidence. Task 7C cannot establish that effect.

Use the private directory containing the four original files as TASK7C_SOURCE.
Run from the project root. Choose fresh private directories for DEMO and LIVE.

    umask 077
    python -m evaluation.m6_h2.run_h2 retrospective offline --source "${TASK7C_SOURCE:?}" --out "${DEMO:?}"
    python -m evaluation.m6_h2.run_h2 retrospective preflight --source "$TASK7C_SOURCE"

Use the printed digest as RETRO_DIGEST. After starting the local server
as described above, run the comparison and independently replay scoring.

    python -m evaluation.m6_h2.run_h2 retrospective run --source "$TASK7C_SOURCE" --out "${LIVE:?}" --batch-digest "${RETRO_DIGEST:?}"
    python -m evaluation.m6_h2.run_h2 retrospective score --source "$TASK7C_SOURCE" --out "$LIVE"

The runner reconstructs all views from sealed files before execution and
scoring. T uses a controlled GSN template. R adds selected fields from
derived frames 10–257 for cream_cheese_1. C adds the archived prediction
and fall intervals. Both additions are non-citable context. The Critic
receives zero admitted assessments. C07 remains unavailable. The fixed
arguments isolate one statement change. They repeat across seven selected
true positives, so the three repetitions per condition are nested trials.
This route uses neither new Drafter generations nor a live retrieval query.
Keep the input directory, batch and response traces private.

### Scoring the retrospective comparison

Automatic mutation hits count screened C05, C06 or C12 findings on the
edited goal. These categories can capture generic unsupported claims, so
report C minus R as the change in target objections. Use R minus T to
describe the effect of adding frame context. Summarize repetitions within
each execution and report the matched differences by execution.

Use the scorer's private review_candidates list and its trace names
to review each target finding. Label it using these criteria.

- **Archived prediction conflict**. The finding identifies the archived
  in-scope fall for the same object and explains why it conflicts with the
  quoted no-fall claim. Check the explanation against the supplied prediction
  and scope. Only C receives this prediction.
- **Frame-based objection**. The finding identifies specific observations
  in the supplied frames and explains the concern. Frame observations alone
  do not establish a verified fall.
- **Missing evidence**. The finding objects that the claim lacks support,
  coverage or verification without identifying a conflict in the supplied context.
- **Other or ambiguous**. Preserve the reason and resolve disagreements
  before drawing conclusions.

Count each label at most once per response. Report how many C responses
explicitly identified the archived prediction conflict alongside the change
in overall target objection rate. Review objections to controls separately
before counting any as false positives. A rejected C07 is a screening
diagnostic and contributes zero to detection counts.

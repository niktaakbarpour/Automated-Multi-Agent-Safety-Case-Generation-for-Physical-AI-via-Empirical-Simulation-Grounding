# R1 v3 GPU handoff for Hestia

Resume the saved Task 8A Drafter argument, run the first Critic with Qwen3-32B,
review any eligible findings, and run Revision and the second Critic when an
edit is accepted. The original Task 8A case and the labelled planted case use
separate directories. This workflow reuses the saved Drafter and evidence
artifacts. It requires no fresh retrieval, Checker run, or Drafter generation.

## Checkout and CPU preflight

Start from the exact execution commit in the description of
[PR #75](https://github.com/niktaakbarpour/Automated-Multi-Agent-Safety-Case-Generation-for-Physical-AI-via-Empirical-Simulation-Grounding/pull/75).
Confirm that its M4 CPU workflow passed. It includes the reconciled
Critic and Revision integration from
[PR #74](https://github.com/niktaakbarpour/Automated-Multi-Agent-Safety-Case-Generation-for-Physical-AI-via-Empirical-Simulation-Grounding/pull/74).

Use a clean checkout and a Python 3.12 client environment. Set `TASK3_COMMIT`
to the full supplied commit SHA, `TASK3_PR` to its PR number, and `RUNS` to a
new absolute directory outside the checkout. Keep the working directory at
the repository root for client commands.
Run the blocks in Bash with `set -euo pipefail` so a failed validation stops the run.

```bash
test -z "$(git status --porcelain)"
git fetch origin "refs/pull/$TASK3_PR/head"
test "$(git rev-parse FETCH_HEAD)" = "$TASK3_COMMIT"
git switch --detach "$TASK3_COMMIT"
test -z "$(git status --porcelain)"

mkdir "$RUNS"
git log -1 --format='%H %T' > "$RUNS/SOURCE_COMMIT_AND_TREE.txt"

python -m pip install -r requirements-m4-cpu.lock -r requirements.txt \
  -r drafter/requirements.txt -r critic/requirements.txt -r evaluation/r1_v4/requirements.txt
python -m pip check
python -m evaluation.m4_20261127.integration.build_r1v3_request --check
python evaluation/m4_20261127/integration/task8a_r1v3/validate_generated_argument.py
sha256sum -c evaluation/m4_20261127/integration/task8a_r1v3/ARTIFACT_SHA256SUMS.txt
python -m integration.revision_r1v3 check-fixture
python -m unittest critic.tests.test_r1v3_model_review \
  drafter.tests.test_revision_r1v3 integration.tests.test_revision_r1v3_pipeline \
  integration.tests.test_r1v3_handoff integration.tests.test_orchestrator \
  2>&1 | tee "$RUNS/CPU_TESTS.log"
```

The CPU tests cover the same request, approval, Revision and second-pass
interfaces with fixed or mocked replies.

Set the paths used by the remaining blocks in the client shell.

```bash
TASK8B=evaluation/m4_20261127/integration/task8b_revision_r1v3
CFG="$TASK8B/QWEN3_32B_REVISION_MODEL_CONFIG.json"
python -m integration.revision_r1v3 run --case planted --method template \
  --approvals "$TASK8B/PLANTED_FINDING_APPROVAL.json" --out-dir "$RUNS/planted-template"
python -m integration.revision_r1v3 verify --out-dir "$RUNS/planted-template"
python -c 'import json, sys; from drafter.revision.r1v3 import permitted_information, reply_schema; print(json.dumps(reply_schema(permitted_information(json.load(sys.stdin)))))' \
  < "$RUNS/planted-template/REVISION_REQUEST.json" > "$RUNS/REVISION_REPLY_SCHEMA.json"
```

The checked-in decision belongs to the deterministic planted test report,
and was made by the author of the fixture. The live first report requires
its own decisions, even if it names the same finding.

## Hestia model and decoding

Use the local **Qwen/Qwen3-32B** snapshot at revision
`9216db5781bf21249d130ec9da846c4624c16137`. Use the existing **vLLM 0.31.0**
server environment and two allocated L40S GPUs. The server settings come from
the prior [Hestia Critic run](../../rq3/experiment/real_run_20261122T142300Z/RUN_NOTES.md).
XGrammar accepted the Critic's JSON-object request there. The preflight below
checks that the installed decoder can build a grammar for the planted
Revision reply schema before serving the model. Inference still needs live
confirmation. [vLLM structured output documentation](https://docs.vllm.ai/en/v0.31.0/features/structured_outputs/)

| Stage | Format | Temperature | Top-p | Top-k | Seed | Output token cap | Timeout |
|---|---|---:|---:|---:|---:|---:|---:|
| First and second Critic | JSON object | 0.6 | 0.95 | 20 | unset | 8192 | 600 s |
| Revision | JSON schema | 0.7 | 0.8 | server default | 42 genuine, 42/43/44 planted | 8192 | 300 s |

Thinking is disabled in both clients. The first and second Critic use identical
settings. Revision uses the [checked-in configuration](QWEN3_32B_REVISION_MODEL_CONFIG.json),
including the 1 MiB response cap. The three planted repetitions use predefined
distinct seeds 42, 43, and 44 with the same inputs, approvals and other
settings. Each run records its effective seed in the manifest.

In a separate Hestia shell, set `SERVER_PY` to the vLLM environment's Python,
`MODEL_SNAPSHOT` to the approved local snapshot directory, `RUNS` to the same
output root, and `CUDA_VISIBLE_DEVICES` to the two allocated GPU IDs. Reuse the
team's server if it already matches these settings.

```bash
"$SERVER_PY" -c 'import vllm; assert vllm.__version__ == "0.31.0"; print(vllm.__version__)'
"$SERVER_PY" -c 'import sys, xgrammar; xgrammar.Grammar.from_json_schema(sys.stdin.read()); print("PASS: XGrammar accepted the planted Revision schema")' \
  < "$RUNS/REVISION_REPLY_SCHEMA.json" | tee "$RUNS/DECODER_PREFLIGHT.log"
export CUDA_VISIBLE_DEVICES HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
"$SERVER_PY" -m vllm.entrypoints.cli.main serve "$MODEL_SNAPSHOT" \
  --served-model-name Qwen/Qwen3-32B --host 127.0.0.1 --port 8000 \
  --tensor-parallel-size 2 --dtype bfloat16 --max-model-len 24576 --max-num-seqs 1 \
  --gpu-memory-utilization 0.90 --enforce-eager \
  --default-chat-template-kwargs '{"enable_thinking":false}' \
  --structured-outputs-config '{"backend":"xgrammar"}' 2>&1 | tee "$RUNS/VLLM_SERVER.log"
```

In the client shell, check model discovery before sending a prompt.

```bash
BASE_URL=http://127.0.0.1:8000/v1
curl --fail --silent --show-error "$BASE_URL/models" > "$RUNS/SERVED_MODELS.json"
python -c 'import json, sys; assert any(m["id"] == "Qwen/Qwen3-32B" for m in json.load(sys.stdin)["data"])' \
  < "$RUNS/SERVED_MODELS.json"
```

If the server reports a decoder or transport error, keep the failed output
and server log. Use a new output directory for any retry. For the listed port,
both clients target the same loopback service. If using another port, point
`BASE_URL` and a separate copy of the Revision JSON configuration at that
same service.

## 1. Execute the genuine first Critic and the labelled fixture

The saved Drafter input is `../DRAFTER_R1V3_REQUEST.json`, bound to
`../ORIGINAL_EXECUTION_EVIDENCE_PACKAGE.json`. The accepted run and GSN are in
`../task8a_r1v3/DRAFTER_GENERATION_REPORT.json` and `DRAFTER_ARGUMENT.json`
in the same Task 8A directory. The planted case changes one claim at
`milk_1:G1` using `PLANTED_DEFECT_DERIVATION.json`. The request and report
identify that case as a test fixture.

```bash
run_critic() {
  local rc=0
  if [[ -e "$2" ]]; then
    printf 'Critic output already exists %s\n' "$2" >&2
    return 2
  fi
  CRITIC_LLM_API_KEY=EMPTY python -m critic --request "$1" --out "$2" --backend openai \
    --base-url "$BASE_URL" --model Qwen/Qwen3-32B \
    --temperature 0.6 --max-tokens 8192 --json-mode --disable-thinking || rc=$?
  if (( rc > 1 )); then
    return "$rc"
  fi
  return 0
}

for case in genuine planted; do
  first="$RUNS/$case/first"
  python -m integration.revision_r1v3 prepare --case "$case" --out-dir "$first"
  run_critic "$first/CRITIC_REQUEST_1.json" "$first/CRITIC_REPORT_1.json"
  python -m integration.revision_r1v3 prepare-approvals --case "$case" --require-model-review \
    --first-critic-report "$first/CRITIC_REPORT_1.json" --out "$first/APPROVALS.blank.json"
done
```

Critic exit 0 means completed without a blocking finding. Exit 1 means
completed with a blocking finding. Exit 4 means the model review failed and
the saved report contains only the completed rule review. Any exit above 1
stops this stage. Keep the saved report if the command produced one.

## 2. Record the decisions and run Revision

Read each first report and the target node before recording a decision. For
the genuine case, open the saved GSN in `DRAFTER_ARGUMENT.json`. For the
planted case, use the same GSN with the one documented change at `milk_1:G1`.
Copy each `APPROVALS.blank.json` to `APPROVALS.json` in the same directory.
The blank form already contains each eligible finding ID and the hash of the
exact report. For each decision fill in `approved` or `declined`, your name,
the date as `YYYY-MM-DD`, and the attestation

> I read this finding and its target node myself and made this decision.

Remove any undecided rows from the copy. Use `[]` if there are no decisions.
Revision only receives actionable findings. If a new first run is needed,
generate a fresh form from its exact report.

## 3. Execute the second Critic on each accepted revision

Use the same client Bash session. If you reconnect after reviewing the
findings, reset `RUNS`, `CFG`, and `BASE_URL` and re-enter only the
`run_critic` function definition from step 1.

```bash
run_revision_and_second_critic() {
  local case="$1" first="$RUNS/$1/first" revision="$RUNS/$1/$2" seed="$3"
  if [[ -e "$revision" ]]; then
    printf 'Revision output directory already exists %s\n' "$revision" >&2
    return 2
  fi
  python -m integration.revision_r1v3 run --case "$case" --method model --require-model-review \
    --model-config "$CFG" --seed "$seed" --authorize-model-execution \
    --first-critic-report "$first/CRITIC_REPORT_1.json" --approvals "$first/APPROVALS.json" \
    --out-dir "$revision" || return
  python -m integration.revision_r1v3 verify --out-dir "$revision" || return
  if [[ -f "$revision/CRITIC_REQUEST_2.json" ]]; then
    mkdir "$revision/model-second" || return
    run_critic "$revision/CRITIC_REQUEST_2.json" "$revision/model-second/CRITIC_REPORT_2_MODEL.json" || return
    python -m integration.revision_r1v3 followup --run-dir "$revision" --require-model-review \
      --second-critic-report "$revision/model-second/CRITIC_REPORT_2_MODEL.json" \
      --out "$revision/model-second/FOLLOWUP_MODEL.json"
  fi
}

run_revision_and_second_critic genuine qwen-r1 42
for seed in 42 43 44; do
  run_revision_and_second_critic planted "qwen-seed$seed" "$seed"
done
```

The genuine case may finish with `skipped_no_actionable_findings`. That
requires no Revision or second Critic call. A run can also show `missing`,
`abstained`, or `invalid_*`. Read `REVISION_RESULT.json` for the recorded
diagnostics. Run the second Critic only when the runner emits
`CRITIC_REQUEST_2.json` from an accepted revision.
To retry Revision, pass a new run name and the original seed to
`run_revision_and_second_critic` and preserve the first report and its decisions. The two Critic reports
must record the same model settings before the second report can be attached.

## Verify and return the outputs

```bash
python -m integration.revision_r1v3 verify --out-dir "$RUNS/planted-template"
for d in "$RUNS"/genuine/qwen-*/ "$RUNS"/planted/qwen-*/; do
  python -m integration.revision_r1v3 verify --out-dir "$d"
  if [[ -f "$d/CRITIC_REQUEST_2.json" ]]; then
    python -m integration.revision_r1v3 followup --run-dir "$d" --require-model-review \
      --second-critic-report "$d/model-second/CRITIC_REPORT_2_MODEL.json" --out "$d/model-second/FOLLOWUP_MODEL.json"
  fi
done
```

Run validation on the same clean checkout used for execution. The CPU replay
checks the exact top-level artifact set and hashes, stage summary, approval
digest, model configuration and seed, trace-derived inference status, source
commit and worktree, and safety flag. The model-backed second report and its
follow-up live in `model-second/` so they can be validated separately.

Check `model_inference.status` in each manifest. It records
`not_applicable_no_model_method` (template),
`skipped_no_actionable_findings` (no actionable findings),
`failed_before_request` (discovery failed),
`attempted_failed` (no usable completion), or `completed`
(a usable completion arrived). A passing replay can preserve a recorded
failure. Check Revision's stage status separately to see whether it accepted an edit.

| JSON artifact | Contents |
|---|---|
| `CRITIC_REQUEST_1.json`, `CRITIC_REQUEST_2.json` | R1 v3 Critic requests. The second carries the accepted edit and the same evidence and scope. |
| `CRITIC_REPORT_1.json`, `CRITIC_REPORT_2_MODEL.json` | Model-backed R1 v3 reports including model settings, request and prompt hashes, findings, rejected suggestions and response metadata. |
| `APPROVALS.json` | Array of recorded decisions with the exact first-report hash. |
| `REVISION_REQUEST.json`, `REVISION_RESULT.json` | Bound request and result with status, edits, refusals, and model trace. |
| `RUN_MANIFEST.json` | Source commit and worktree state, stage statuses and artifact hashes for the Revision run. |
| `REVISED_ARGUMENT.json`, `FOLLOWUP_MODEL.json` | Revised GSN and comparison using the independently run model-backed second Critic. |
| `CRITIC_REPORT_2.json`, `FOLLOWUP.json` | Deterministic second-pass artifacts saved by the Revision runner for CPU replay. |

Return the run directory, including the source commit record, CPU test log,
model discovery, first reports, approval files, Revision artifacts, second
reports and any failed attempts. Share through the team's approved channel for
raw run outputs. Include the server and model snapshot details when reusing a
running server.

The genuine case reviews the preserved Task 8A argument. The three seeded
repetitions exercise Revision on a single labelled planted defect and
characterize variation on that fixture. The completed
[RQ4 effectiveness experiment](../../rq4/finalized_results/) remains a
separate analysis. Keep the results separate. The scope and evidence stay
fixed, and all five physical outcomes remain `insufficient_information`.
The second Critic's findings still need human interpretation.

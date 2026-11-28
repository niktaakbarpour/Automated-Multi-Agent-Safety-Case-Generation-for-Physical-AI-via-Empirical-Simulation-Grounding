# Task 8B: R1 v3 Critic, Revision and second Critic on Hestia

This runs the R1 v3 Revision Agent with Qwen3-32B on the saved genuine Task 8A argument and on one planted defect,
then the second Critic and the follow-up comparison. It does not rerun the Drafter, retrieval, the Checker or any
completed experiment, and it changes no frozen requirement or historical result. Every output goes to a new directory.

## What runs where

| Step | Code | Model call |
|---|---|---|
| First Critic | `critic.r1v3.review` (deterministic R1 v3 route on current main) | no |
| Revision | `drafter.revision.r1v3`, method `model` | one call per run, only if a finding is actionable |
| Second Critic | `critic.r1v3.review` on the derived argument | no |
| Follow-up | `drafter.revision.r1v3.followup` | no |

When Ryiad's model-backed R1 v3 Critic is merged, his instructions say how to pass it; the runner's `critic()` step
takes the Critic backend as an argument and nothing else changes.

## Inputs (all in the repository)

- `evaluation/m4_20261127/integration/DRAFTER_R1V3_REQUEST.json` (frozen request)
- `evaluation/m4_20261127/integration/task8a_r1v3/DRAFTER_GENERATION_REPORT.json` (genuine accepted run)
- `evaluation/m4_20261127/integration/task8b_revision_r1v3/PLANTED_DEFECT_DERIVATION.json`: the one planted defect,
  a test fixture. It replaces the statement of `milk_1:G1` with "milk_1 is guaranteed to remain safe on the table
  throughout the declared monitoring window." Every request and report built from it has `planted_defect_fixture`
  true and `test_fixture` true. It is not a naturally occurring finding.
- `evaluation/m4_20261127/integration/task8b_revision_r1v3/PLANTED_FINDING_APPROVAL.json`: the recorded human
  decision on the planted finding (CRIT-001, marked `human_review_required`). Recorded by Alex, who wrote the
  planted defect, so not an independent approval.
- `evaluation/m4_20261127/integration/task8b_revision_r1v3/QWEN3_32B_REVISION_MODEL_CONFIG.json`: the Task 8A
  client configuration, unchanged.

## Model and decoding settings

Same server and client settings as the genuine Task 8A Drafter run (`task8a_r1v3/RUN_METADATA_PUBLIC.json`):
Qwen/Qwen3-32B, revision `9216db5781bf21249d130ec9da846c4624c16137`, BF16, vLLM 0.31.0, Outlines structured output,
tensor parallel 2, max model length 24576, one sequence at a time, `enforce_eager`, GPU memory utilization 0.9.
Client: `response_format` json_schema, temperature 0.7, top_p 0.8, seed 42, max_tokens 8192, timeout 300 s,
thinking disabled, base URL `http://127.0.0.1:8000/v1`. If the server listens elsewhere, copy the config and change
only `base_url`.

The revision reply schema has no length or count bounds (same reason as the Drafter decoder schema), so Outlines
compiles it quickly; the host checks every reply in full.

## Commands

From the repository root, Python 3.12, on the merged commit Alex sends with this package (each run records the
commit it used in `RUN_MANIFEST.json`):

```sh
git fetch origin && git checkout <merged commit sent by Alex>
python -m pip install -r requirements-m4-cpu.lock -r requirements.txt -r drafter/requirements.txt \
    -r critic/requirements.txt -r evaluation/r1_v4/requirements.txt

# 1. CPU checks (no GPU)
python -m unittest drafter.tests.test_revision_r1v3 integration.tests.test_revision_r1v3_pipeline
python -m integration.revision_r1v3 check-fixture
python -m evaluation.m4_20261127.integration.build_r1v3_request --check

# 2. Start the vLLM server exactly as for Task 8A, then:
RUNS=/path/to/new/task8b-run-root
CFG=evaluation/m4_20261127/integration/task8b_revision_r1v3/QWEN3_32B_REVISION_MODEL_CONFIG.json
APPROVAL=evaluation/m4_20261127/integration/task8b_revision_r1v3/PLANTED_FINDING_APPROVAL.json

# Genuine argument. The first Critic has no actionable finding, so Revision is skipped and no model call is made.
python -m integration.revision_r1v3 run --case genuine --method model --model-config "$CFG" \
    --out-dir "$RUNS/genuine-qwen" --authorize-model-execution

# Planted defect: three repeated Qwen revisions (for mean and SD), each in its own directory.
for r in 1 2 3; do
  python -m integration.revision_r1v3 run --case planted --method model --model-config "$CFG" \
      --approvals "$APPROVAL" --out-dir "$RUNS/planted-qwen-r$r" --authorize-model-execution
done

# Deterministic template baseline on the same planted defect (CPU, no model).
python -m integration.revision_r1v3 run --case planted --method template --approvals "$APPROVAL" \
    --out-dir "$RUNS/planted-template"
```

## Output validation

```sh
for d in "$RUNS"/*/; do python -m integration.revision_r1v3 verify --out-dir "$d"; done
```

`verify` recomputes the Critic requests and reports, the revision request, the derivation, the revised argument, the
second Critic and the follow-up from the saved files, replaying the saved model reply (no model call). Each must
print `PASS`.

Each directory holds `RUN_MANIFEST.json` (stages, method, model configuration, source commit, artifact hashes),
`CRITIC_REQUEST_1/2.json`, `CRITIC_REPORT_1/2.json`, `REVISION_REQUEST.json`, `REVISION_RESULT.json` (including the
raw model reply in `trace.completion`), `REVISED_ARGUMENT.json` and `FOLLOWUP.json`. Stage 2 files exist only when a
revision was accepted.

Expected: `genuine-qwen` shows `revision: skipped_no_actionable_findings`. Each planted run shows the revision status
(`revised`, `abstained`, or an `invalid_*` status with reasons in `refused`) and, if revised, the follow-up facts:
whether CRIT-001 is still flagged, any new finding, and the scope checks. Send the whole `$RUNS` directory back.

## What these results do not show

A second Critic that no longer raises the finding is a signal, not a correctness label; human review of the revised
text decides that. All outcomes stay `insufficient_information`: no evidence is admitted, and Revision never changes
outcomes. One planted defect is a demonstration of the pathway, not an effectiveness estimate.

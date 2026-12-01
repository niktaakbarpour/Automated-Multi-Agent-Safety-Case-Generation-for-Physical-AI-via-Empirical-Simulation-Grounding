# Full framework: single entry point

`python -m integration.framework run` runs the whole framework in one command:

| Stage | Default | Optional | What is checked |
|---|---|---|---|
| Requirements | always runs | | The frozen R1 v3 Drafter request is rebuilt from the requirement configuration and the original evidence package and must match the committed request byte for byte. |
| Retrieval (RQ1) | `--retrieval reuse` | `--retrieval run` with a pinned index | Reuse checks the retrieval record bound into the evidence package. Run calls the planner-v2 retriever and saves the results. Retrieved records are never admitted into the Drafter request by this runner. |
| Checker (RQ2) | `--checker reuse` | `--checker replay` with the sealed execution folder | The frozen Checker implementation, config, predictions and seal must match the assessment. The assessment stays `not_admitted`; the independent-review and physical-admission gates are unchanged. |
| Drafter | `--drafter saved` | `--drafter generate`, `--drafter file` | Saved host-validates the genuine Task 8A run. Generate makes one new model attempt. File reuses an accepted run from an earlier generate. |
| First Critic | run now (`--critic-base-url`) | `--first-critic-report` | Must be a completed model-backed review (production validation, `require_model_review=True`). |
| Human approval | mandatory | | If a finding needs a decision and no `--approvals` are given, the run stops with a blank form (exit 3). A form that leaves a finding undecided (for example `[]`) also stops there (exit 3). A malformed or incomplete row, or one bound to another report, is refused (exit 1). None of these reach Revision. |
| Revision | one call per seed | `--revision-prompt frozen-v1` or `remediation-v2` | The Revision request is rebuilt and checked before any model call. Each seed's run is verified on CPU. Only `revised`, `abstained` and `skipped_no_actionable_findings` are valid outcomes; anything else (missing, unparseable, malformed, refused edit, failed validation) is counted as a failure even when the completion itself succeeded. |
| Second Critic | only for an accepted revision | | Uses the first report's recorded settings. A failed, incomplete or rejected second Critic is saved, reported and not retried, and the next seed still runs. |

Nothing is retried. Every output goes to a new, empty `--run-root` outside the repository, which may not contain the repository or overlap the folders the inputs come from (saved reports and approvals, a Drafter report, the Checker execution folder, the retrieval index and requests). An input taken from an earlier framework run protects that whole earlier run. All of these checks, and the check that no output file already exists, run before the first model call. The final manifest is `FRAMEWORK_MANIFEST.json` (or `FRAMEWORK_MANIFEST.awaiting_decision.json`). It never claims a verified safety case.

Before the first model call of any kind, the runner also loads the Revision (and, for `--drafter generate`, Drafter) model configuration, checks that the Critic, Drafter and Revision use the same model, and builds the second-Critic client from the first report's settings. If a seed hits an integrity failure (its request differs from the planned one, or `verify` fails), the run stops there and still writes `CHAIN_SUMMARY_<tag>.json` with status `stopped`, the seed it stopped at and the seeds not run. A stopped framework run writes `FRAMEWORK_MANIFEST.stopped.json`, which records any Drafter call already made.

Exit codes: `0` completed, `3` waiting for a human decision, `4` completed with failures (listed in `failed_seeds`), `5` the fresh Drafter attempt was not accepted, `1` refused with a `RunError` or `FrameworkError` (nothing after the failed check was sent).

## Prompt versions

| `--revision-prompt` | prompt version | file | status |
|---|---|---|---|
| `frozen-v1` | `revision-r1v3-prompt/0.1.0` | `drafter/revision/prompts/revision_r1v3_v1.md` | frozen; the original Task 8B result (0/3 accepted, all abstained) stays as recorded |
| `remediation-v2` | `revision-r1v3-prompt/0.2.0-remediation-dev` | `drafter/revision/prompts/revision_r1v3_v2.md` | development follow-up, byte-identical to `prompt_remediation_v1/condition_b_clarified_prompt/REVISION_PROMPT.md` |

The remediation run is a separate development follow-up. It is not part of the original Task 8B result or RQ4 and does not replace Condition A. Critic silence after a revision is not evidence of correctness or physical safety.

## Condition B on Hestia

Serve Qwen3-32B exactly as in `prompt_remediation_v1/RUNBOOK.md` (checkpoint revision `9216db5781bf21249d130ec9da846c4624c16137`, vLLM 0.31.0, BF16, TP 2, max model length 24576, XGrammar, thinking disabled) at `http://127.0.0.1:8000/v1`, which is the address recorded in the original first-Critic report and reused by the second Critic. Confirm `/v1/models` before sending anything.

From a clean checkout of this branch, CPU checks first:

```sh
export TASK8B_ORIGINAL_RUN_ROOT=/path/to/original/task8b-run     # read-only
python -m evaluation.m4_20261127.integration.build_r1v3_request --check
python -m integration.revision_r1v3 check-fixture
python evaluation/m4_20261127/integration/task8b_revision_r1v3/prompt_remediation_v1/PACKAGE_PREFLIGHT.py
python evaluation/m4_20261127/integration/task8b_revision_r1v3/preflight_v2/CPU_PREFLIGHT.py \
  --execution-root "$PWD" --runs-root "$TASK8B_ORIGINAL_RUN_ROOT"
```

Then the run:

```sh
export NEW_RUN_ROOT=/path/to/new/condition-b-run                 # must not exist yet, outside the repo
P=evaluation/m4_20261127/integration/task8b_revision_r1v3

CRITIC_LLM_API_KEY=EMPTY python -m integration.framework run \
  --run-root "$NEW_RUN_ROOT" --case planted --protocol condition-b \
  --first-critic-report "$TASK8B_ORIGINAL_RUN_ROOT/planted/first/CRITIC_REPORT_1.json" \
  --approvals "$TASK8B_ORIGINAL_RUN_ROOT/planted/first/APPROVALS.json" \
  --original-revision-request "$TASK8B_ORIGINAL_RUN_ROOT/planted/qwen-seed42/REVISION_REQUEST.json" \
  --revision-prompt remediation-v2 --seeds 42 43 44 \
  --revision-model-config "$P/QWEN3_32B_REVISION_MODEL_CONFIG.json" \
  --authorize-model-execution
```

With `--protocol condition-b`, before any model call the runner checks against the frozen remediation package (`REGISTRY.json`, `CPU_READINESS.json`, `SHA256SUMS.txt`) and writes `task8b/planted/CONDITION_B_BINDING_CHECK.json`:

- package files unchanged;
- prompt version and text (sha256 `b8ac64fe…`), and the frozen v1 prompt unchanged;
- first-Critic report (`23608d23…`), approval (`0f53cf73…`) and the approved finding row;
- the saved request's raw bytes equal the frozen registry hash (`e0016e05…`), and the rebuilt request equals the parsed saved request canonically (`897e174c…`); these are distinct checks over distinct representations;
- permitted information (`1560c3b1…`) and the Draft 2020-12 response schema (`c0f7b7fe…`);
- system and user messages (the user message is identical to the frozen prompt's);
- model configuration for each of seeds 42, 43 and 44, and the seed plan itself;
- the first report is a completed model review with the same model as the Revision configuration;
- `critic/llm.py`, `critic/r1v3.py` and `drafter/llm.py` equal the pinned blobs;
- `drafter/revision/r1v3.py` and `integration/revision_r1v3.py` equal the approved replacement blobs in `CONDITION_B_SOURCE_APPROVAL.json` (any later edit to either file needs a reviewed update of that record);
- `integration/framework.py` equals its approved blob, and no other runtime file under `drafter/`, `critic/`, `integration/`, `evaluation/r1_v4/` or `schemas/` differs from `eaa5611` (tests, the clarified prompt and the separate Task 9 evaluation script excepted). This needs `eaa5611` in the clone, so use a full clone, not `--depth 1`;
- the execution checkout is clean (`git status --porcelain` empty, untracked files included), with its commit recorded.

The original `prompt_remediation_v1/CPU_PREFLIGHT.py` remains frozen and unchanged. The separately versioned
`preflight_v2/CPU_PREFLIGHT.py` adds explicit raw-file SHA-256 checks for all three saved request files and canonical
equivalence checks against the rebuilt request. Run it against the external original-run directory before Condition B.
The integrated binding output records the registry raw-file digest and the rebuilt and saved canonical digests
separately. The v2 preflight has a separate `SHA256SUMS.txt` manifest.

Condition B also forces the saved Drafter run, the planted case and the saved first-Critic report, so the budget is the registry's: 0 first-Critic calls, 3 Revision calls, and 0 to 3 second-Critic calls.

Outputs: `$NEW_RUN_ROOT/task8b/planted/qwen-v2-seed<seed>/` (with `model-second/` for accepted revisions, including `SECOND_CRITIC_FAILURE.json` when the second Critic failed), `$NEW_RUN_ROOT/task8b/planted/CHAIN_SUMMARY_qwen-v2.json` and `$NEW_RUN_ROOT/FRAMEWORK_MANIFEST.json`.

To reproduce a seed independently on CPU afterwards:

```sh
python -m integration.revision_r1v3 verify --out-dir "$NEW_RUN_ROOT/task8b/planted/qwen-v2-seed42"
```

For a run on a fresh Drafter generation, add `--drafter-generation-report <run root>/drafter/DRAFTER_GENERATION_REPORT.json` to `verify` and to `followup`.

If the team prefers the pinned checkout, `prompt_remediation_v1/condition_b/run_condition_b.py` plus the manual second-Critic commands in the package runbook remain valid.

## A fresh full run (development, not Condition B)

```sh
P=evaluation/m4_20261127/integration/task8b_revision_r1v3

CRITIC_LLM_API_KEY=EMPTY python -m integration.framework run \
  --run-root /path/to/new/full-run --case genuine \
  --drafter generate --drafter-model-config "$P/QWEN3_32B_REVISION_MODEL_CONFIG.json" \
  --critic-base-url http://127.0.0.1:8000/v1 \
  --revision-prompt remediation-v2 --seeds 42 \
  --revision-model-config "$P/QWEN3_32B_REVISION_MODEL_CONFIG.json" \
  --authorize-model-execution
```

The Task 8A Drafter run used the same model configuration as `QWEN3_32B_REVISION_MODEL_CONFIG.json`. The planted case is bound to the saved Task 8A argument, so a fresh Drafter run is refused for it.

Add `--retrieval run --retrieval-index <pinned index> --retrieval-index-sha256 <sha> --retrieval-requests <requests.json>` and `--checker replay --checker-execution <sealed execution folder>` only when the experiment owner provides those inputs on Hestia. They are external and not in this checkout.

If the run stops at exit 3, fill in `task8b/<case>/first/APPROVALS.blank.json` and start a new run root with `--first-critic-report <first run>/task8b/<case>/first/CRITIC_REPORT_1.json --approvals <filled form>` (and `--drafter file --drafter-generation-report <first run>/drafter/DRAFTER_GENERATION_REPORT.json` if the first run generated a draft). The runner refuses to write into the run it reads from.

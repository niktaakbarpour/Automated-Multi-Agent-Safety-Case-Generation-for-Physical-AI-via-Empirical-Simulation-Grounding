# Task 8B: single entry point (`run-chain`)

`python -m integration.revision_r1v3 run-chain` runs the whole Task 8B chain in one command:

1. first Critic (or a saved first-Critic report),
2. stop for a human decision if a finding needs one,
3. one Revision call per seed,
4. `verify`,
5. only for an accepted revision, one model-backed second Critic with the first report's exact settings, then the follow-up comparison.

There are no retries. Every output directory must be new and outside the repository.

## Prompt versions

| `--revision-prompt` | prompt version | file | status |
|---|---|---|---|
| `frozen-v1` (default) | `revision-r1v3-prompt/0.1.0` | `drafter/revision/prompts/revision_r1v3_v1.md` | frozen; the original Task 8B result (0/3 accepted, all abstained) stays as recorded |
| `remediation-v2` | `revision-r1v3-prompt/0.2.0-remediation-dev` | `drafter/revision/prompts/revision_r1v3_v2.md` | development follow-up, byte-identical to `prompt_remediation_v1/condition_b_clarified_prompt/REVISION_PROMPT.md` (sha256 `b8ac64fe067666e8c7549b79189e3bb729be315bb169a17c135d97d9906b07ae`) |

The chosen prompt version and its sha256 are written into every Revision trace and into `CHAIN_SUMMARY_<tag>.json`. The remediation run is a separate development follow-up. It is not part of the original Task 8B result or RQ4, and it does not replace Condition A. Critic silence after a revision is not evidence of correctness or physical safety.

## Condition B on Hestia

Serve Qwen3-32B exactly as in `prompt_remediation_v1/RUNBOOK.md` (same checkpoint revision, vLLM 0.31.0, BF16, TP 2, max model length 24576, XGrammar, thinking disabled) and confirm `/v1/models` before sending anything. Then, from a clean checkout of this branch:

```sh
export TASK8B_ORIGINAL_RUN_ROOT=/path/to/original/task8b-run     # read-only
export NEW_RUN_ROOT=/path/to/new/remediation-chain-run           # must not exist yet, outside the repo
P=evaluation/m4_20261127/integration/task8b_revision_r1v3

python -m integration.revision_r1v3 check-fixture

CRITIC_LLM_API_KEY=EMPTY python -m integration.revision_r1v3 run-chain \
  --case planted --run-root "$NEW_RUN_ROOT" \
  --revision-prompt remediation-v2 --seeds 42 43 44 \
  --model-config "$P/QWEN3_32B_REVISION_MODEL_CONFIG.json" \
  --base-url http://127.0.0.1:8000/v1 \
  --first-critic-report "$TASK8B_ORIGINAL_RUN_ROOT/planted/first/CRITIC_REPORT_1.json" \
  --approvals "$TASK8B_ORIGINAL_RUN_ROOT/planted/first/APPROVALS.json" \
  --expected-revision-request-sha256 e0016e05982b7fc4f9f0eb05138c3e381eed15ef8a90e4b6a857249162c9d921 \
  --authorize-model-execution
```

What this does and does not do:

- It reuses the original first-Critic report and approval, so no first-Critic call is made.
- Before any model call it rebuilds the Revision request and refuses to continue if its sha256 is not the saved Condition B request (`e0016e05...`). After each seed it checks the written request again.
- It refuses an output folder inside the repository or overlapping the original run folder, so the saved inputs stay read-only.
- The Revision request embeds the full first-Critic report and the approval, so the request sha check also binds report `23608d23...` and approval `0f53cf73...`.
- The second Critic calls the endpoint recorded in the original first-Critic report, so serve the model at that same address (`http://127.0.0.1:8000/v1` in the package runbook).
- It makes one Revision call per seed (3 calls), and one second-Critic call for each accepted revision only (0 to 3 calls). That is at most 6 completions, the same budget as the package runbook.
- The second Critic uses the first report's recorded model, temperature, max tokens, JSON-object mode and disabled thinking. If those settings cannot be read from the report, the run stops instead of guessing.
- Outputs go to `$NEW_RUN_ROOT/planted/qwen-v2-seed<seed>/` (with `model-second/` for accepted revisions) and `$NEW_RUN_ROOT/planted/CHAIN_SUMMARY_qwen-v2.json`.

### Difference from the package runbook

`prompt_remediation_v1/condition_b/run_condition_b.py` runs from a checkout pinned at `eaa5611`. `run-chain` runs from this branch instead. Between `eaa5611` and this branch the Drafter, Revision, Critic and schema code is unchanged apart from the prompt selection added here (v1 stays the default and is byte-identical). The only other runner change is a refactor of the follow-up step that does not change its output. The system and user messages sent for v2 were checked on CPU to be identical to the ones `run_condition_b.py` builds. If the team wants the pinned checkout anyway, `run_condition_b.py` plus the manual second-Critic commands in the package runbook remain valid.

Do not rerun the command into the same run root, do not change the prompt after seeing outputs, and do not run `frozen-v1` again for Condition A.

## Exit codes

- `0`: completed.
- `3`: a finding needs a human decision. Fill in `first/APPROVALS.blank.json`, then run again with `--first-critic-report <run root>/<case>/first/CRITIC_REPORT_1.json --approvals <filled form>` so the first Critic is not called twice. This only happens when the first Critic is run fresh.
- `1` with a `RunError`: refused (binding mismatch, existing output directory, output inside the repository, or not authorized). The check that failed runs before the step it protects, so nothing after it was sent. A failed model completion is saved as a failed status, not retried.

# Runbook: Task 8B R1 v3 Revision prompt remediation v1

**Development-only and CPU-ready. No GPU inference has been run for this follow-up. Do not execute model calls until the experiment owner separately authorizes execution.**

## Conditions and fixed protocol

- Condition A is the three saved baseline responses in `REGISTRY.json`. It is historical and noncontemporaneous; do not rerun it.
- Condition B plans one Revision request each at seeds 42, 43, and 44. The clarified prompt text/version is the only intended inference change. Do not add first-Critic, retrieval, physical Checker, or Drafter calls.
- Do not retry. Preserve every response and status. Budget: 3 Revision plus 0–3 second-Critic calls, at most 6 completions total.
- Only an accepted Revision receives exactly one genuine second Critic using the original Critic configuration. Critic silence, host validation, and schema validation are not semantic correctness or safety evidence.

## External inputs

This package does not bundle the original Task 8B execution checkout, original run artifacts, approval form, checkpoint, runtime environment, or model weights. Configure paths without editing this package:

```sh
export TASK8B_EXECUTION_ROOT=/path/to/clean/checkout-at-eaa5611e788d059f366db5de3cc62ffdb608b07a
export TASK8B_ORIGINAL_RUN_ROOT=/path/to/original/task8b-run
```

The run directory must contain the original planted first-Critic report, its approved report-bound approval, and saved seed-42 request used to check request reconstruction. Keep those inputs read-only. The checkpoint must already be available locally and match the pinned model revision; the runbook does not download weights.

## CPU preflight

Use Python 3.12 with the pinned execution checkout's installed dependencies:

```sh
python evaluation/m4_20261127/integration/task8b_revision_r1v3/prompt_remediation_v1/CPU_PREFLIGHT.py \
  --execution-root "$TASK8B_EXECUTION_ROOT" \
  --runs-root "$TASK8B_ORIGINAL_RUN_ROOT"
```

Add `--write-report /new/path/report.json` only when a new report is desired; it refuses to overwrite a file. The committed `CPU_READINESS.json` records the prior Hestia CPU-only readiness result. Recheck a clean pinned source tree and every external artifact checksum before execution.

## Planned GPU execution (requires separate authorization)

Use the already-approved local serving setup from the pinned Task 8B runbook; this package does not change model or decoding settings:

- Qwen/Qwen3-32B, checkpoint revision `9216db5781bf21249d130ec9da846c4624c16137`
- vLLM 0.31.0, BF16, tensor parallelism 2, max model length 24576
- XGrammar 0.2.7, thinking disabled
- Revision: temperature 0.7, top-p 0.8, max tokens 8192, JSON Schema response format, one call per seed
- Second Critic only for accepted revisions: temperature 0.6, max tokens 8192, JSON-object mode, thinking disabled

Immediately before serving, recheck the specifically authorized GPUs, conflicting processes, server endpoint, model discovery, disk, and server settings against the pinned runbook. Never interrupt other jobs. Execute each seed once into a fresh, nonexisting output directory outside both the execution checkout and original run directory:

For a new server, first use the pinned Task 8B `GPU_RUN_INSTRUCTIONS.md` resource and decoder preflights, then start the server with the same arguments below. Set `CUDA_VISIBLE_DEVICES` to only the two GPUs authorized for this run, and point `MODEL_SNAPSHOT` at the already-present snapshot for the exact revision. Keep all logs in a fresh output/run directory. Do not download model files or change settings to work around failures.

```sh
export CUDA_VISIBLE_DEVICES=1,2
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
"$SERVER_PY" -m vllm.entrypoints.cli.main serve "$MODEL_SNAPSHOT" \
  --served-model-name Qwen/Qwen3-32B --host 127.0.0.1 --port 8000 \
  --tensor-parallel-size 2 --dtype bfloat16 --max-model-len 24576 --max-num-seqs 1 \
  --gpu-memory-utilization 0.90 --enforce-eager \
  --default-chat-template-kwargs '{"enable_thinking":false}' \
  --structured-outputs-config '{"backend":"xgrammar"}' 2>&1 | tee "$RUNS/VLLM_SERVER.log"
```

Set `SERVER_PY`, `MODEL_SNAPSHOT`, and `RUNS` to caller-configured paths. Before sending requests, verify local `vllm==0.31.0`, XGrammar 0.2.7 schema compilation, `/v1/models` discovery, server logs, owner PID, and GPU allocation. Preserve the resulting configuration and discovery records alongside the new run; this runbook does not assume that a server is already running.

Only after model discovery succeeds, invoke each seed once:

```sh
PACKAGE=evaluation/m4_20261127/integration/task8b_revision_r1v3/prompt_remediation_v1
python "$PACKAGE/condition_b/run_condition_b.py" --seed 42 \
  --execution-root "$TASK8B_EXECUTION_ROOT" --runs-root "$TASK8B_ORIGINAL_RUN_ROOT" \
  --out-dir /path/to/new/remediation-run/seed42 --authorize-model-execution
```

Repeat exactly once for seeds 43 and 44 with distinct new output directories. Then use the pinned CPU verifier for each response. If and only if a revision was accepted and produced `CRITIC_REQUEST_2.json`, run exactly one second Critic using the original Critic settings. For example, with `d` set to that accepted seed's run directory:

```sh
mkdir "$d/model-second"
CRITIC_LLM_API_KEY=EMPTY python -m critic --request "$d/CRITIC_REQUEST_2.json" \
  --out "$d/model-second/CRITIC_REPORT_2_MODEL.json" --backend openai \
  --base-url http://127.0.0.1:8000/v1 --model Qwen/Qwen3-32B \
  --temperature 0.6 --max-tokens 8192 --json-mode --disable-thinking
python -m integration.revision_r1v3 followup --run-dir "$d" --require-model-review \
  --second-critic-report "$d/model-second/CRITIC_REPORT_2_MODEL.json" \
  --out "$d/model-second/FOLLOWUP_MODEL.json"
```

Do not run a second Critic for an unaccepted revision. Do not change the prompt after seeing outputs, substitute a template, or present these results as physical safety verification. The exact prompt change and frozen-protocol bindings are documented in `PROMPT_DIFF.patch` and `REGISTRY.json`.

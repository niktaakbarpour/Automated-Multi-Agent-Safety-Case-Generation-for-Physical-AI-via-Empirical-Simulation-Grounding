# Task 8B R1 v3 Revision prompt remediation v1

This is a separately versioned, development-only handoff for a controlled follow-up to the Task 8B R1 v3 integration. It is CPU-ready; **no Condition B inference has been run, and this PR does not authorize GPU execution**.

## What is being compared

- **Condition A:** the three saved genuine planted-case Revision responses for seeds 42, 43, and 44. All abstained. These are historical, noncontemporaneous responses, preserved as the original experiment's 0/3 result; they are not rerun.
- **Condition B:** three planned Revision requests with the clarified prompt, one per seed (42, 43, 44). All other request content, permitted information, report-bound finding and approval, evidence, requirement, scope, graph, schema, validator, checkpoint, and decoding settings remain fixed. Each accepted revision receives one genuine second Critic; no retries are allowed.

The prompt change clarifies claim direction: adding or strengthening a definite physical-outcome claim requires supporting evidence, while retracting or weakening an unsupported claim can be justified by an unresolved host outcome without new evidence. It does not provide a case-specific replacement, force an edit, or remove the option to abstain.

## Verified diagnostic context

The original model-backed Revision Agent abstained in 3/3 planted attempts. The deterministic template accepted a repair of the same planted C12 defect. Both methods received the same permitted-information object, and a CPU counterfactual edit passed the frozen response schema and host validator. These results show that a hard response-contract or host-validator prohibition did not prevent a wording-only correction. Prompt interpretation is a plausible explanation for the model abstentions; the existing observations do not establish that the prompt caused them.

The template result and counterfactual are diagnostic evidence only. Their replacement text and candidate answer are intentionally not included in this reviewer/integration package. Automated acceptance or a second-Critic report does not establish semantic correctness or physical safety.

## Package contents

- `condition_a_saved_baseline/FROZEN_PROMPT.md`: original frozen system prompt.
- `condition_b_clarified_prompt/REVISION_PROMPT.md`: separately versioned clarified prompt.
- `PROMPT_DIFF.patch`: exact one-paragraph prompt difference.
- `REGISTRY.json`, `EXECUTION_MANIFEST.PLANNED.json`: bindings, conditions, planned request budget, metrics, and initial status.
- `CPU_READINESS.json`: saved CPU-only readiness evidence from the prepared development package.
- `CPU_PREFLIGHT.py`: full source/request/report binding checks; requires external original artifacts.
- `condition_b/run_condition_b.py`: one-seed runner with explicit external paths and an execution authorization flag.
- `RUNBOOK.md`: external inputs, CPU steps, fixed model settings, and conditional second-Critic procedure.
- `SOURCE_PACKAGE_SHA256SUMS.txt`: hashes of files as copied from the Hestia development package before portability edits.
- `SHA256SUMS.txt`: hashes of the portable handoff files in this repository.
- `PACKAGE_PREFLIGHT.py`: local, CPU-only package self-check that needs no Hestia files, model, or inference.

Portability edits affect only filesystem references and safe report-output behavior in the handoff scripts and registry. The original prompt, clarified prompt, scientific request hashes, model configuration, seed plan, and execution commit binding are preserved. The original Hestia package was not edited. `SOURCE_PACKAGE_SHA256SUMS.txt` provides its original provenance; `SHA256SUMS.txt` covers the resulting portable copy.

## CPU-only inspection and checks

From the repository root, use Python 3.12:

```sh
PACKAGE=evaluation/m4_20261127/integration/task8b_revision_r1v3/prompt_remediation_v1
python "$PACKAGE/PACKAGE_PREFLIGHT.py"
python "$PACKAGE/CPU_PREFLIGHT.py" --help
python "$PACKAGE/condition_b/run_condition_b.py" --help
```

The package preflight verifies local checksums, prompt hashes and diff, planned status, zero GPU requests, and the fixed variable/request budget. It does not run inference. The full `CPU_PREFLIGHT.py` additionally verifies reconstruction against the original approved request and pinned source; it needs (1) a separate, clean checkout at commit `eaa5611e788d059f366db5de3cc62ffdb608b07a`, and (2) the original Task 8B run directory. Configure them through `--execution-root` and `--runs-root` or `TASK8B_EXECUTION_ROOT` and `TASK8B_ORIGINAL_RUN_ROOT`. Do not copy approval identities into this handoff. See `RUNBOOK.md` for the exact commands and external data requirements.

The model checkpoint and vLLM/XGrammar environment are also external and are not included. Their exact identities/settings are recorded in `REGISTRY.json` and `RUNBOOK.md`; model weights and runtime caches must not be added to this package.

## Integration responsibilities for Alex and Ryiad

1. Integrate the clarified prompt as a separately versioned Revision configuration; preserve the original frozen implementation and report its 0/3 result unchanged.
2. Verify compatibility with the existing model-backed second Critic, including follow-up validation and bindings.
3. Integrate or verify a single execution entry point for the complete framework.
4. Complete CPU integration tests in the target framework and document any remaining gaps.
5. Provide the final GPU execution commands after review and approval of the integrated package.

This package itself does not launch GPU work or change the scientific protocol. Any execution requires the external original artifacts and model environment described above, fresh resource checks, and separate owner authorization. Keep this development follow-up distinct from the original Task 8B run and historical RQ4 experiment.

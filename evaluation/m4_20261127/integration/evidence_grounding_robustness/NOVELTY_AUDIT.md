# Novelty and existing-test audit

## Scope reviewed

The audit covers merged PR #79 and the current checkout, the genuine Task 8A request, accepted argument, generation report and public run artifacts, Drafter R1 v3 host validators, evidence registry and record contracts, Critic R1 v3 request/report validators, the Drafter-to-Critic handoff, existing unit tests, RQ3 Critic mutations, and RQ4 Revision results/protocol.

## What was already covered

| Existing evidence | Coverage | Classification |
|---|---|---|
| `drafter/tests/test_r1v3_profile.py`, `test_validation_regressions.py`, schema/graph tests and `evaluation/r1_v4/evidence_registry_gsn/tests/` | Isolated request, graph, evidence eligibility, scope, derived-field, evidence-gap, and provenance invariants using unit fixtures | Unit tests; not an integrated experiment |
| `critic/tests/test_r1v3_model_review.py`, `test_m4_claims.py`, and other Critic rule tests | Deterministic absolute-safety phrase rule and Critic request behavior on constructed/scripted inputs | Isolated Critic tests; do not show a full mutation evaluation on the genuine Task 8A argument |
| `evaluation/m4_20261127/rq3/MUTATION_PROTOCOL.md`, `MUTATION_MANIFEST.csv`, `RQ3_PER_CASE_RESULTS.csv` | M1 unsupported guarantees, M2 evidence-link defects, and M3 scope/contract defects presented to the Critic; 8 semantic mutations and 4 controls over two development parent groups | Existing Critic mutation evaluation. Its R1 v2/P1 and synthetic P2 inputs are not the complete genuine Task 8A R1 v3 chain |
| `evaluation/m4_20261127/rq4/RQ4_PROTOCOL.md`, `RQ4_FEASIBILITY.md`, `finalized_results/` | Revision behavior on three unsupported-claim cases, including validator checks before/after revision | Existing Revision experiment; not evidence that all twelve input/provenance families are detected at the integrated entry boundary |
| `integration/tests/test_r1v3_handoff.py`, `integration/tests/test_handoff.py`, Task 8A CPU readiness record | Clean handoff behavior, selected tamper failures, baseline validation and integration contracts | Isolated integration tests and a clean-path readiness check; no frozen, denominator-based multi-family robustness evaluation |
| `evaluation/m4_20261127/integration/END_TO_END_FEASIBILITY_REPORT.md` | Earlier one-pass controlled edit and component feasibility; notes that its fixture lacked the original Drafter request/run envelope | Existing integrated feasibility probe, not the present exact-parent evaluation |

These existing results remain attributed to their original scope. They are not counted in the new experiment's denominators.

## New contribution

The new evaluation freezes 52 controlled mutations across 12 families and six controls against the genuine Task 8A R1 v3 argument and execution. It exercises the exact accepted request/report binding, Drafter request and argument validation, the supported derivation path for statement-only variants, the R1 v3 handoff, and deterministic CPU Critic rules. Ten families are repeated across the five object graphs; two request-level families are evaluated once. Every case shares the same parent execution and repeated statement template, so the 58 cases are not 58 independent samples.

This is new integrated robustness evidence about the existing deterministic safeguards on the exact genuine Task 8A parent. It is not a new Critic model evaluation, a new Revision evaluation, a physical-evidence evaluation, or independent validation of the R1 requirement.

## Frozen parent provenance

The Task 8A artifact manifest verifies all 16 preserved files. The original request, standalone accepted argument, generation report, generated graphs, public run metadata and host-validation report are hashed again in `PROTOCOL.json`. The report's embedded argument equals the standalone argument, its request hash matches the original request, and the original execution/run identities and five-object roster are preserved. No parent file is modified by the runner.

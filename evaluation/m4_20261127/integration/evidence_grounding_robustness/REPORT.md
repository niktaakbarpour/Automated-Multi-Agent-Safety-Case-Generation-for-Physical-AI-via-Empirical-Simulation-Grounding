# Integrated Safety-Case Evidence-Grounding Robustness Evaluation

## Summary

This CPU-only experiment tested unchanged deterministic safeguards on the genuine Task 8A R1 v3 GSN argument. The frozen suite contained 52 mutations across 12 families and six controls, all derived from one accepted execution. The pipeline detected 52/52 mutations (100%) and accepted 6/6 controls (100%); there were no unexpected acceptances or rejections. These are deterministic case-coverage results within one parent execution, not estimates from independent samples.

The main stage result is that 47 mutations were rejected by Drafter request or argument validation, while five unsupported absolute-safety statements passed those structural checks and were flagged by the deterministic Critic C12 rule. No model-backed Critic or Revision component ran.

## Method

The parent is the immutable Task 8A request, accepted argument, generation report and public run artifacts. Their manifest was verified; the report embeds the exact standalone argument and binds the original request. The parent execution is `libero_long_openvla_oft_task00_seed1000_trial000_cfafd9ddc3db`; the generation run is `c16c005e-be00-4d1f-9b20-74d10462511b`. Its five graphs share the same execution and recurring statement template. The package contains 135 context-only records, zero graph-eligible records and no admitted Checker assessment.

Before the scored run, `PROTOCOL.json` fixed the 12 mutation families, expected stage and diagnostic, all case denominators, controls, source hashes, metrics and one-execution independence unit. The runner mutates deep copies in memory. Request mutations pass through `drafter.r1v3_profile.validate_request`; graph mutations pass through `validate_request` and `validate_argument`. Statement variants use the existing R1 v3 derivation contract so the original generation report and completion trace remain intact, then continue through the existing Drafter-to-Critic handoff and deterministic `critic.r1v3.review` with `NullLLM`.

Detection required the predeclared diagnostic to be present; rejection for any other diagnostic would have been marked unrelated and not counted. Controls required a completed Critic review with no finding. Runtime is measured through the first rejecting/detecting stage. No GPU, inference, simulation, external source recording, human judgment, or Checker admission was used.

## Results

All 12 mutation families were detected. M01 absolute-safety statements were flagged at the Critic rules stage (5/5). M02–M06, M09–M12 were rejected at Drafter argument validation (45/45), and M07–M08 at Drafter request validation (2/2). The five object-level repetitions per family are correlated variants of one execution. The suite therefore has one independent execution cluster, not an effective sample size of 52 or 58.

All six controls passed: the unmodified argument and five meaning-preserving strategy paraphrases. Mutation detection was 52/52; valid-control acceptance was 6/6; false rejection was 0/6; undetected mutations were 0/52. Median wall runtime was 239.7 ms (mean 435.5 ms; p95 1,366.9 ms); median CPU runtime was 239.4 ms. Stage-dependent runtime is descriptive.

## Novelty relative to prior work

Unit tests already cover many individual schema, provenance, scope, evidence-eligibility and graph rules. RQ3 already evaluates Critic responses to M1 guarantee, M2 evidence-link and M3 scope mutations; RQ4 evaluates Revision behavior on unsupported-claim cases. The existing Task 8A readiness test is a clean-path check. These results are not recounted as new contributions.

The new contribution is a frozen, denominator-based integrated robustness evaluation on the exact genuine Task 8A R1 v3 parent. It binds the authentic source request and saved generation report, probes 12 input-contract families across the five related graphs, includes controls, and records first detection stage, reason and runtime. It adds evidence about the integrated deterministic safeguards, not new model performance, independent execution generalization, or physical safety.

## Limitations and next steps

One execution and repeated graph statements limit generalization. The planted variants are direct contract violations; free-form prose truth is not exhaustively testable through these deterministic rules. Source hashes and request bindings are checked, but physical recordings are not replayed and their contents are not authenticated in this experiment. The results do not prove R1 safety or physical behavior. No validator weakness was repaired. Possible follow-up work is listed separately in `REMEDIATION_PROPOSALS.md`.

## Reproduction

See `REPRODUCIBILITY.md`, `PROTOCOL.json`, `MUTATION_MANIFEST.json`, `run_evaluation.py`, and `SHA256SUMS.txt`. The runner verifies frozen source and validator hashes before execution; it never overwrites the genuine parent artifacts.

The separate `RUNNER_DEVELOPMENT_NOTE.md` records an excluded preflight: direct edits to a saved generation report correctly failed its completion-trace binding. The scored design therefore uses the existing statement-derivation contract and does not mix preflight outcomes into the frozen results.

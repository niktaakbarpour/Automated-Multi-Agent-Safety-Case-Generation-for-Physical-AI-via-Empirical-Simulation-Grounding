# E4 — RQ2 task/role-transfer failure investigation

**Status:** frozen-artifact diagnostic; not a new checker evaluation. Prepared additively for review with Ryiad's existing ownership. It does not replace `evaluation/m4_20261127/rq2/RYIAD_TASK_ROLE_TRANSFER_HANDOFF.md` or its source files.

## Scope and evidence

This analysis uses the committed generalization predictions, source-eligibility inventory, exclusion ledger, prediction seal, and R1 configuration. It does not access incomplete human-review submissions, reviewer-private folders, adjudication inputs, or labels. It does not alter the checker, requirement, source evidence, or frozen predictions.

Primary artifacts:

- `evaluation/r1_v3_generalization/execution/predictions.json` — 300 frozen checker object rows; SHA-256 `0ef93ece9c3d0cb02a49a450979315a4e3be3d5f127aa48105970321f5b34984`, matching `execution/PREDICTION_SEAL.json`.
- `evaluation/r1_v3_generalization/inventory/inventory.json`, `evaluation/r1_v3_generalization/INPUTS.json`, and `evaluation/m4_20261127/rq2/expanded_evaluation/SOURCE_ELIGIBILITY_INVENTORY.csv` — source identities and eligibility.
- `evaluation/m4_20261127/rq2/expanded_evaluation/EXCLUSIONS.csv` — pre-checker exclusions and recorded gate reasons.
- `evaluation/r1_v3/config.json` and `evaluation/r1_v3_generalization/FREEZE.json` — frozen R1 config/version and checker/config/extractor digests.
- `evaluation/r1_v3_generalization/execution/runtime.json` — records `simulation_stepped: false` and `reference_answers_loaded: false` for the saved checker run.

The applicable requirement is `r1-initial-table-support-v3-20261024`. The configuration names `R1`, checker version `r1-evidence-v3.0.0`, and the frozen checker digest is `d2914d64596f585a60021f426eb761439d604907450ebf318ca48590db0fc94f`.

## Denominators and result

The handoff's `cross_task_same_scene` stratum contains **50 executions**, **50 canonical source groups**, one changed task ID, one scene XML hash, and 250 object rows (five per execution). Of those object rows, **100 apply** and **150 are not applicable**. The checker made **0/100 determinate decisions** on applicable rows and abstained on **100/100 (100%)**. The not-applicable rows are excluded from the 100-row decision-coverage denominator.

The separate cross-scene preflight has **38/38 executions rejected at the mapping gate**. They have no checker outputs and are not part of either the 100 applicable denominator or the 50-execution changed-task same-scene cohort. The recorded reason is: “Frozen mapping does not support recording XML/body/native geometry identity.” This establishes the recorded gate rejection, not which identity component caused each case to fail.

The separate same-task reserved set has 10 executions, 50 object rows, 20 applicable objects, and 20/20 determinate decisions. It is a contrast stratum, not evidence that the changed-task abstentions have one proven cause.

## Failure-stage assessment

### Recorded for the 100 applicable changed-task object rows

- The recorded decision is `insufficient_information` for each row, with `evidence_sufficiency=insufficient` and the same saved abstention reason: “Requested domain contains missing observations or states without invariant table-support evidence. Motion, lift/release and re-placement need separate qualified interpretation; absent fall candidates do not qualify them as negatives.”
- Every row requests an interval beginning at saved frame 10 and ending at its execution's terminal frame. In all 100 rows, the saved `applicable_observation_intervals` stop before the requested terminal frame. This is an observed coverage signature consistent with the abstention reason; it does not isolate whether extraction, event qualification, or another upstream component caused the gap.
- All 100 applicable prediction records label their initial support class `direct_stable_table` and name the table in their embedded support chain. This is the checker’s own output, not independent physical evidence or an independently audited mapping.
- The prediction evidence namespace is recorded as `trajectory.h5:frames/<saved_frame>/simulator`, with initial support references at frames 9, 10, and 11. This is a recorded namespace, not independently verified raw-source access.
- The checker output contains canonical object IDs and R1 support/event summaries. No per-case role-mapping rejection, object-identity rejection, unavailable-channel code, or support-surface mapping rejection is recorded for this same-scene cohort. The inventory marks all 50 executions checker-compatible. Those fields do not amount to an independent identity or geometry audit.
- The source inventory reports producer-manifest/current-byte-size checks; full HDF5 hashes were not independently recomputed. Thus source integrity is not fully independently verified.
- The R1 checker remains blocked for physical-safety admission globally. This is an admission limitation, not a per-case rejection code. Computational checker compatibility and `decision_eligible=true` in the inventory do not imply physical validation.

### Separate mapping-gate exclusions

The 38 cross-scene preflight executions were rejected before checker evaluation for the exact manifest reason above. No prediction, applicability judgment, abstention, or object-level physical event result is available for them. This is a mapping-gate exclusion, not a checker abstention. The manifest does not support assigning the rejection specifically to role binding, object identity, or support-surface mapping beyond its stated XML/body/native-geometry identity limitation.

### Not-applicable rows

The 150 rows in the 50 changed-task executions are recorded as `not_applicable`; they are not failures or negatives and do not enter the applicable decision-coverage denominator.

## Representative frozen checker traces

These are summaries embedded in the frozen prediction records, not reinspection of the raw HDF5 trajectories. Event labels below are checker-recorded interpretations, not independently verified physical ground truth.

1. `libero_long_openvla_oft_task01_seed1000_trial000_cfafd9ddc3db`, `cream_cheese_1`: requested interval `[10,247]`; applicable observation interval `[[10,68]]`; decision `insufficient_information`. Its event trace records `contacted_motion` over `[0,4]` as `observed_motion_not_established_fall`, a support transition over `[68,69]`, lift over `[68,140]`, a post-lift drop over `[140,145]`, and recorded contact at frame 146. The trace itself marks tipping/sliding/rocking versus support-bearing motion unresolved. It does not support reclassifying the abstention as a negative.
2. The same execution, `butter_1`: requested interval `[10,247]`; applicable observation interval `[[10,193]]`; decision `insufficient_information`. The embedded trace records a setup departure `[0,3]`, motion `[4,6]`, and a support transition/lift near frames 193–245. Again, these are checker trace records; they do not establish an independent physical event label.

The underlying `*_facts.json.gz` items are named in the seal but are not present in the checked-out repository. The raw HDF5 trajectories are not available in this local worktree. The prior remote attempt failed at remote-shell parsing; there is no renewed SSH authorization, so no retry was made. Consequently, this analysis does not claim raw-trace validation.

## Counterfactual diagnostic

No counterfactual was run. The 50 same-scene executions already pass the inventory's checker-compatibility and decision-eligibility gates; their saved predictions identify incomplete applicable-observation intervals/evidence sufficiency, not a failed role binding that can safely be replaced. The 38 mapping-rejected executions lack authorized per-case mappings. Inventing a binding, shortening the R1 interval, or treating missing observations as support evidence would change the frozen evidence or requirement and would not be a valid single-factor diagnostic.

## Independence and limitations

The 50 changed-task runs have 50 distinct canonical execution/source-group identifiers, but they all share one task and one scene identity. They therefore do not supply 50 independent task or scene contexts. The 100 object rows are nested within 50 executions and must not be counted as 100 independent executions. Full source HDF5 hashes were not independently recomputed, and the raw source traces were unavailable locally. There are no human labels for the 60-run coverage cohort, and this analysis reports coverage/abstention only—no accuracy, error rate, or physical-safety claim.

The 432-execution historical aggregate remains excluded because no per-execution source manifest is staged. The earlier development references and current three-variant, one-source-group calibration remain separate cohorts, as specified in the existing handoff.

## Reproducible outputs

- `CASE_FAILURE_GATES.csv` — 250 changed-task object rows plus 38 separate mapping-gate exclusion rows. The file keeps the observed stage/code/reason separate from a non-verified causal hypothesis.
- `VERIFICATION_REPORT.md` — hash, join, denominator, independence, and output-row checks.
- `build_transfer_diagnostic.py` — deterministic standard-library rebuild; reads no reviewer or adjudication files.

This additive draft is prepared for Ryiad's review before any integration into his owned handoff or analysis.

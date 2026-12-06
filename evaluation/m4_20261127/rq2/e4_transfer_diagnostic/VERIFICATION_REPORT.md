# E4 transfer diagnostic — verification report

Status: **PASS** for deterministic reconstruction of frozen coverage and failure-gate rows. This is an analysis of saved artifacts only; no checker inference, simulation, perturbation, label creation, or physical-safety validation was performed.

## Checks

- Requirement version: `r1-initial-table-support-v3-20261024`.
- Analysis interpreter: Python `3.9.6` (standard library only).
- Frozen `predictions.json` SHA-256: `0ef93ece9c3d0cb02a49a450979315a4e3be3d5f127aa48105970321f5b34984`; matches `PREDICTION_SEAL.json`.
- Changed-task source inventory joins to predictions by canonical execution ID: **50/50**.
- Changed-task executions / canonical source groups / unique task IDs / scene XML hashes: **50 / 50 / 1 / 1**.
- Changed-task object rows: **250**; applicable **100**, not applicable **150**.
- Applicable determinate decisions: **0/100 (0.0%)**.
- Applicable abstentions: **100/100 (100.0%)**.
- Not-applicable rows: **150/250 (60.0%)**.
- Applicable rows whose recorded observation interval does not span the requested interval: **100/100**.
- Initial-support class in checker predictions: **100/100** `direct_stable_table` (checker-recorded only; not an independent support audit).
- Separate cross-scene mapping-gate exclusions: **38/38 (100%)**; none has checker output in this analysis.
- Output rows: **288** (250 changed-task object rows plus 38 excluded execution-gate rows).
- Reference-answer input was not loaded in the frozen prediction runtime; no human labels were read for this reconstruction.

## Input SHA-256

- `evaluation/r1_v3_generalization/execution/predictions.json`: `0ef93ece9c3d0cb02a49a450979315a4e3be3d5f127aa48105970321f5b34984`
- `evaluation/r1_v3_generalization/execution/PREDICTION_SEAL.json`: `487910c8ab6c9e9ee7dce3b2348efe6605c1e7a35286d99acfa26216cac7ae93`
- `evaluation/m4_20261127/rq2/expanded_evaluation/SOURCE_ELIGIBILITY_INVENTORY.csv`: `4d8fba3977966a650b60f526028bd4eb1ee74536298bdca78c9c6da15ac43e53`
- `evaluation/m4_20261127/rq2/expanded_evaluation/EXCLUSIONS.csv`: `f570cd432ab83e74221f9cb2392550e9ab84f672d3c078c18dc9bc6c3ebaed24`
- `evaluation/r1_v3/config.json`: `fd3464dc0ee0ac44ee81c325e951832896eab489517aeed0a715f8e4d0088375`

## Scope limits

The source manifest reports producer-manifest/current-byte-size checks, not independently recomputed full HDF5 hashes. The CSV's causal-hypothesis field is explicitly non-verified; only stage, outcome, reason, evidence intervals, and source identity are recorded observations. Physical checker admission remains blocked.

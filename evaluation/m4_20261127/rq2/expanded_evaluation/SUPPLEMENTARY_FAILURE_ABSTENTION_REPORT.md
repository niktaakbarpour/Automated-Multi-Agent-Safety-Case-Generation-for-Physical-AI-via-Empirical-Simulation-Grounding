# RQ2 supplementary failure and abstention analysis

## Scope and status

This package adds a decision-path audit of the frozen same-scene cross-task abstentions and a source-bound reconstruction of the three Task 7C Checker/reference disagreements. It does not rerun the Checker, alter predictions or labels, launch inference/simulation, or change historical metrics. Task 7C inputs were read from the authorized local recovery package under `~/Downloads/Task8D_Independent_Evaluation_20261124/`; restricted raw inputs are not copied into this repository. Their checked hashes and the public prediction/seal hashes are recorded in `supplementary_results/PROVENANCE.json` and `MANIFEST.json`.

## Task 1 — detailed root cause of 100 cross-task abstentions

### Decision path

All 100 cross-task/same-scene object rows share the same final branch in the frozen [`r1_checker.py`](../../../r1_v3/r1_checker.py), function `evaluate`:

1. `initial_support` returns `applies` with `direct_stable_table` for all 100 rows. The initial stencil is frames 9, 10, and 11. Each of the three saved observations includes four geometry-qualified table support-contact records (12 records per object unit); the support path and object/table transforms are invariant across this stencil.
2. The frozen predictor records complete measurements for every frame in each requested interval. `complete()` requires valid object data, complete contacts and valid mapping. All 100 `measurement_frame_intervals` equal their full `requested_frame_interval`; therefore the primary cause is not missing saved-frame data, object identity, or mapping rejection.
3. `physical_events` emits a qualified `lift` event in every case. That event requires exclusive robot contact, bilateral gripper contact, object upward motion, and both fingers moving upward together. The row evidence also contains unresolved contact-transition and contacted-motion events. Eighty-seven units have an additional `post_lift_drop`; it is explicitly outside the frozen R1 fall category. No row has an `r1_fall` with `scope=in_scope`.
4. The no-violation certificate is accepted only when `negative` contains every requested frame from the start through the terminal frame. `negative` is built from adjacent pairs that satisfy the frozen invariant static-support path. Manipulation, lift, release, and re-placement interrupt this certificate. It is incomplete for all 100 units, so the final `else` returns `insufficient_information` with the same abstention reason.

The mutually exclusive primary cause is therefore one implementation-level path in **100/100** cases: no in-scope fall was proven, and invariant-support negative evidence did not cover the full requested interval. This is best characterized as the frozen profile's conservative treatment of task-driven manipulation combined with an incomplete static-negative certificate. It is not a missing-source or mapping failure. Contact/geometry measurements are available, but the frozen decision logic does not turn those data into a support-force measurement, continuous inter-sample guarantee, or general-purpose interpretation of manipulation intent.

Secondary event flags overlap and are not added to the primary count: qualified lift 100/100; support/contact transition uncertainty 100/100; contacted motion 100/100; post-lift downward event 87/100; setup departure 50/100; in-scope fall 0/100. The exact per-object decision path, object ID, intervals, support records, mapping status, event flags, and abstention string are in [`CROSS_TASK_ABSTENTIONS.csv`](supplementary_results/CROSS_TASK_ABSTENTIONS.csv). Mutually exclusive and overlapping counts are in [`ROOT_CAUSE_TABLE.csv`](supplementary_results/ROOT_CAUSE_TABLE.csv) and [`SECONDARY_EVENT_COUNTS.csv`](supplementary_results/SECONDARY_EVENT_COUNTS.csv).

The 38 cross-scene executions remain mapping-gate rejections, not part of the 100 and not Checker abstentions. They cannot support claims about cross-scene transfer.

## Task 2 — three Task 7C disagreements

### Source and computation

The local Task 7C package's `ARTIFACT_SHA256SUMS.txt` was checked; all listed files passed. `PREDICTION_EVIDENCE.json.gz`, `COHORT_PREDICTIONS.csv`, `PER_CASE_RESULTS.csv`, and `PREDICTION_SEAL.json` match the expected recorded digests. The approved Task 8D reference matches its 12-file integrity manifest's published digest. The recovery record binds all 20 case IDs and recording hashes between reference and prediction packages. Analysis uses the frozen, derived per-frame evidence; it does not read the original reviewer submissions or modify reference/prediction files.

The reviewed object is `cream_cheese_1` in every disagreement. Every evidence sequence has 258 complete, mapped saved frames (0–257) at 20 Hz. The CSV [`TASK7C_DISAGREEMENT_FRAME_DATA.csv`](supplementary_results/TASK7C_DISAGREEMENT_FRAME_DATA.csv) includes each saved-frame lowest collision-vertex height, displacement from frame 10, contact identities, qualified support-contact count, mapping/completeness flags, gripper contact, and a centered finite-difference vertical velocity. That velocity is a derivative of saved frames, not native substep velocity. The figures show displacement and recorded contact timelines; they do not impute unobserved physics.

| Case | Human reference fields | Frozen Checker evidence and activation | Interpretation |
|---|---|---|---|
| `case_045af32e` (FP) | No violation; initial support Yes; support loss No; unsupported downward motion N/A | Direct table support through frame 24; no contacts during 25–34; object rises to frame 28, then lowest collision vertices move down 20.1 mm from frame 28 to 29 (derived −0.402 m/s); first floor contact at frame 35. No robot contact. `r1_fall`, in scope, bracket 24–25 through 28–29. | A false positive relative to the approved label, but the frozen sampled state supports the Checker event. The reference's “support loss No” and downward-motion N/A conflict with the recorded trajectory. The physical/reference disagreement is unresolved; this is not a confirmed Checker error. |
| `case_0c3b4823` (FP) | No violation; initial support Yes; support loss No; unsupported downward motion N/A | Same event sequence as the first case: table support through frame 24; no contacts 25–34; rise to frame 28; 20.1 mm downward displacement to frame 29 (derived −0.403 m/s); first floor contact at frame 35. No robot contact. `r1_fall`, in scope. | Same reference/state inconsistency. The matching source-group siblings remain table-supported and are classified no violation. This is not evidence to change either original output. |
| `case_bb7f216a` (FN) | Violation; initial support Yes; support loss Yes; unsupported downward motion Yes | Table support and qualified geometric support contacts in all 258 mapped frames; no robot or floor contact. Lowest collision-vertex z spans 0.436064–0.436760 m (0.696 mm range); no frame-28-to-29 descent. Checker establishes complete sampled static-negative coverage and emits no violation. | The approved positive label conflicts with every saved simulator state examined. No event time/citation is recorded in the simplified reference, so the claimed event cannot be localized or reconciled. This is an unresolved reference/state inconsistency, not a confirmed Checker error. |

The two false-positive observations share one Checker mechanism: upward manipulation-like movement is not classified as a robot lift because the target has no recorded robot contact, followed by an in-scope unsupported descent. The prior reference conflict cannot be explained from the simplified component judgments, which provide no event timestamp or evidence citation. In the false negative, exact source identity is bound, but no physical event exists in the saved states; video-to-simulator synchronization and the human observation basis are not sufficient to localize the discrepancy. The original false-positive and false-negative metrics are preserved as disagreements against the approved reference, not silently relabeled as physical truth.

No confirmed Checker error is established by this review. All three are disagreements against the approved reference with a source/state contradiction or an unresolved observation basis. The disagreement labels remain part of the unchanged historical metrics.

See [`TASK7C_DISAGREEMENTS.csv`](supplementary_results/TASK7C_DISAGREEMENTS.csv) for per-case source bindings, human-component judgments, Checker activations, contact-frame summaries, vertical extrema and the frame-28-to-29 derived velocity. The publication figure is [`TASK7C_DISAGREEMENT_TRAJECTORIES.pdf`](supplementary_results/TASK7C_DISAGREEMENT_TRAJECTORIES.pdf), with editable [SVG](supplementary_results/TASK7C_DISAGREEMENT_TRAJECTORIES.svg) and [PNG](supplementary_results/TASK7C_DISAGREEMENT_TRAJECTORIES.png). The root-cause figure is [`TASK_TRANSFER_ROOT_CAUSE.pdf`](supplementary_results/TASK_TRANSFER_ROOT_CAUSE.pdf), with [SVG](supplementary_results/TASK_TRANSFER_ROOT_CAUSE.svg) and [PNG](supplementary_results/TASK_TRANSFER_ROOT_CAUSE.png). The original 300-object coverage comparison is also available at [`figure.svg`](failure_abstention_results/figure.svg).

## Task 3 — missing runner provenance

The two non-executed cases share source execution `libero_long_openvla_oft_task00_freshreset_seed20261124_task8c_v1`, group `group_b5ba320a`, and object `cream_cheese_1`. Their Task 7C recording hashes are `ccae7b39…35c0dd` (`case_d438b297`) and `8c50e258…b46581` (`case_d71df8f3`). The approved reference classifies the first negative and the second positive; neither has a Checker prediction.

The authorized Hestia path search located both case HDF5 recordings, timelines, videos, and duplicate reviewer evidence copies under `/disk/1/data/niktakbr/task8c-controlled-positive-r1-20261124/fresh_seed20261124_cream_cheese_v1/`. It also found an available `run_task8c_fresh_init.py`, but the recorded required capture-runner hash is `eb1f4edb3a63d9cbc7eca716025159e052ca91f8c7951e26ddf843d7896be2c5`; the available candidate was previously verified as `a3aa452f269512b72443c9d494dd1329109dc6ec66b57c2f0f169f2553c1b406` and does not match. The existing recovery audit searched the local archives, Task 8C source/handoff directories, candidate Python/bytecode/diff files, and available repositories; it found no exact match. These cases cannot be admitted to the frozen Task 7C checker cohort from current provenance. The source trajectory and reference materials could support a distinct, separately authorized supplemental evaluation if its protocol and source-runner/measurement binding are approved and documented; that would be a new supplemental result, not recovery of a frozen prediction. No such evaluation was run here.

The final read-only checksum command against Hestia closed its connection before returning; this report therefore treats file existence as recovered but does not claim fresh hashes for those two remote HDF5 files in this run. The exact runner non-match and prior artifact search are established by the local recovery record at `~/private/rq2-task8d-task7c-recovery-2026-11-27.md`, which remains outside this repository.

## Task 4 — GSN human evaluation reconciliation

Merged PR #79's results are now reflected in current repository status documents: five GSN graphs, six questions per graph, 30/30 raw reviewer agreement; all five `insufficient_information` conclusions justified; no unsupported guarantees identified; Cohen's kappa undefined for each question; and both reviewers were project contributors. This is reasoning review only, with no independent physical safety validation. The detailed result files remain at [`gsn_review/results`](../../integration/gsn_review/results/README.md). The older blank `GSN_HUMAN_REVIEW/` packet remains a record of the materials sent out; its readme now points to the separately recorded completed results.

## Task 5 — publication artifacts and change classification

The two Task 7C false-positive cases, false-negative case, 18/20 executed coverage, and `TP=7, FP=2, TN=8, FN=1` metrics were already reported in the restricted local Task 7C error analysis and public M4 summary. This work verifies their saved frame evidence against the package hashes and exports detailed case/frame CSVs and figures; it does not claim the disagreement identities or original score as newly discovered. The 0/100 task-transfer coverage was already reported. Newly added analysis is the row-by-row Checker final-branch trace, complete mapped temporal-coverage check, initial support-contact counts, event-flag frequencies, and linked decision-path explanation for those 100 abstentions. No new Checker or physical-safety performance estimate is introduced.

Publication assets include machine-readable case/root-cause tables, 774 per-frame rows (258 × 3 cases), the trajectory and root-cause figures in PDF/SVG/PNG, manuscript-ready text, and TeX tables in [`supplementary_results`](supplementary_results/). The standalone [`build_supplementary_analysis.py`](build_supplementary_analysis.py) regenerates detailed tables from the committed predictions and optional restricted Task 7C source path. [`render_trajectory_figures.swift`](render_trajectory_figures.swift) renders vector PDF and PNG with macOS CoreGraphics. Run [`seal_supplementary_outputs.py`](seal_supplementary_outputs.py) after rendering to refresh the complete output SHA-256 manifest.

## Limitations and remaining gates

The generalization cohort has no independent human labels, so transfer results are coverage and abstention only. Task 7C is retrospective and its short reference judgments lack event timestamps/evidence citations; source/state contradictions remain unresolved. Saved-frame derivatives do not recover unobserved substeps. Geometric contact is not a force measurement. The two provenance-unverified Task 8C cases remain unexecuted for the frozen comparison. No result establishes physical safety or admits the Checker.

Reproduction commands from the repository root:

```sh
python3 evaluation/m4_20261127/rq2/expanded_evaluation/failure_abstention_analysis.py
python3 evaluation/m4_20261127/rq2/expanded_evaluation/build_supplementary_analysis.py --task7c-source ~/Downloads/Task8D_Independent_Evaluation_20261124/compatibility_study/task7c_checker_evaluation_20261125
swift evaluation/m4_20261127/rq2/expanded_evaluation/render_trajectory_figures.swift \
  evaluation/m4_20261127/rq2/expanded_evaluation/supplementary_results/TASK7C_DISAGREEMENT_FRAME_DATA.csv \
  evaluation/m4_20261127/rq2/expanded_evaluation/supplementary_results/TASK7C_DISAGREEMENT_TRAJECTORIES
python3 evaluation/m4_20261127/rq2/expanded_evaluation/seal_supplementary_outputs.py
python3 evaluation/m4_20261127/rq2/seal_supplementary_package.py
python3 -m unittest evaluation.m4_20261127.rq2.expanded_evaluation.test_failure_abstention -v
python3 integration/verify_saved_results.py
```

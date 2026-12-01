# RQ2 task-transfer failure and abstention analysis

## Result

The frozen R1 v3 same-scene cohort contains 60 executions and 300 object units. The 10 same-task reserved executions produced determinate decisions for all 20 applicable units (20/20; 100% decision coverage, 0% abstention). The 50 cross-task same-scene executions produced no determinate decision for any of their 100 applicable units (0/100; 0% decision coverage, 100% abstention). The other 180 units were classified not applicable and are outside the decision-coverage denominator. Each execution contributes five object units, so object-unit counts must not be read as independent execution counts.

This is the task-transfer failure recorded by the frozen partition `cross_task_same_scene`. It is a failure of decision coverage under changed task identity in the same scene. It does not show that the checker predicted a violation or that a violation occurred. The saved abstention reason is that requested domains include missing observations or states without invariant table-support evidence; motion, lift/release and re-placement need separate qualified interpretation, and absent fall candidates do not qualify those states as negatives.

## Eligibility and cohort boundaries

The 38 cross-scene preflight executions failed the frozen mapping gate. They were not checker-evaluated and are not abstentions. Four earlier development executions, historical aggregate counts, and the three-row adjudicated calibration are separate evidence and are not pooled into these coverage results. No independent human reference labels exist for the 60-execution generalization cohort. Accordingly, this analysis reports coverage and abstention only; it does not estimate accuracy, precision, recall, or violation detection.

## Provenance and reproduction

The analysis script joins the public case rows to frozen prediction rows on execution and object identifiers, checks one-to-one set equality, verifies the prediction SHA-256 against `PREDICTION_SEAL.json`, and recomputes counts by the frozen `partition` field. Its generated `SUMMARY.json`, `TABLE.csv`, and `TABLE.tex` record the input digests. The prediction file hash is `0ef93ece9c3d0cb02a49a450979315a4e3be3d5f127aa48105970321f5b34984`.

From the repository root, run:

```sh
python3 evaluation/m4_20261127/rq2/expanded_evaluation/failure_abstention_analysis.py
python3 -m unittest evaluation.m4_20261127.rq2.expanded_evaluation.test_failure_abstention -v
python3 integration/verify_saved_results.py
```

These CPU checks only inspect committed derived rows and frozen prediction outputs. They do not open private review records, fetch remote artifacts, rerun the Checker, or alter frozen results. Source-level reauthentication of the original trajectories remains unavailable from the public checkout; the prediction seal establishes integrity relative to the committed seal, not independent source authenticity.

## Artifacts

- `failure_abstention_analysis.py`: deterministic row join, integrity checks and summary generation.
- `failure_abstention_results/SUMMARY.json`: machine-readable counts and input provenance.
- `failure_abstention_results/TABLE.csv` and `TABLE.tex`: publication table.
- `failure_abstention_results/figure.svg`: editable vector figure of coverage and abstention by partition.
- `failure_abstention_results/MANIFEST.json`: output and input checksums.

## Supplementary root-cause investigation

This earlier report records the reproduced coverage counts. The subsequent [`SUPPLEMENTARY_FAILURE_ABSTENTION_REPORT.md`](SUPPLEMENTARY_FAILURE_ABSTENTION_REPORT.md) traces all 100 cross-task abstentions through the frozen Checker decision branch, reconstructs the three Task 7C disagreements from checksum-verified saved-frame evidence, and reports the two missing-runner cases. It adds event frequencies, detailed CSVs, frame-level trajectories, LaTeX and a complete supplementary package manifest. The original counts and frozen outputs remain unchanged.

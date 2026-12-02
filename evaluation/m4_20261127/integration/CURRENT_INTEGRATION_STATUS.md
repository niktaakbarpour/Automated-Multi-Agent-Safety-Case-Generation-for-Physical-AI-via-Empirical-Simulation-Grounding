# Current M4 integration status

This status is updated on 2026-12-02. The dated [end-to-end feasibility report](END_TO_END_FEASIBILITY_REPORT.md) and prior result reports remain immutable historical snapshots. For the consolidated scientific interpretation, provenance and source mapping, see the [final scientific audit](../final_publication_20261202/FINAL_SCIENTIFIC_AUDIT.md).

| Stage | Current status | What is verified | Remaining boundary |
|---|---|---|---|
| RQ1 retrieval | Planner-v2 actual replay and source-integrity fault suite complete | 216 query instances: 133 verified complete, 71 correct abstentions, 12 normal-run records unavailable; separate 12/12 fault rejection; zero confirmed false-complete retrievals | Exposed development cohort; fresh replay requires authorized source corpus/database/encoder; no independent holdout |
| RQ2 Checker | Calibration, Task 7C retrospective scoring, coverage and transfer-abstention analysis complete | Task 7C: 18/20 executed, TP=7, FP=2, TN=8, FN=1. Same-scene: 20/120 applicable determinate; cross-task 0/100 decisions | Physical evidence admission remains blocked; cohorts are retrospective and not independent |
| R1 v3 Drafter | Genuine Task 8A request completed and host-validated | One generation; five object graphs; all `insufficient_information`; 135 context-only records, zero graph-eligible/admitted evidence; `safety_claim_verified=false` | Host validation establishes contract conformance, not semantic correctness or physical safety |
| Task 8A reasoning review | Complete for exact Task 8A argument | Two project contributors, raw agreement 30/30 over five graphs and six questions | Not independent review and not physical safety verification; judgments do not bind to supplementary E2 bundles |
| Drafter-to-Critic handoff | Accepted and validated | Frozen R1 v3 handoff and CPU regression tests | Saved handoff is distinct from model-backed inference |
| Deterministic CPU Critic | Validated and reproducible on saved Task 8A argument | Deterministic contract/rule path; all five conclusions remain unresolved | Not model-backed and not evidence admission |
| Model-backed Critic | Genuine execution demonstrated on the separate fresh integrated seed-42 argument; further genuine model Critic calls completed in E1/E2 | Fresh seed-42: valid Qwen response, zero actionable findings. E1: three valid model-backed second-Critic repetitions. E2: five valid first-Critic calls. | The seed-42 call is not a model review of the exact Task 8A argument. Critic silence is not semantic correctness |
| Revision | Production Revision experiments completed in RQ4 and Task 8B; integrated fresh chain did not activate Revision | RQ4 Qwen pilot produced 9/9 correct repairs on three planted defects; Conditions A/B each accepted 0/3 revisions. E1 used deterministic repair followed by genuine second Critic | RQ4 is development-only; Conditions A/B abstained; no general repair guarantee. Fresh chain skipped Revision because no actionable first-Critic finding |
| Second Critic | Genuine model-backed calls completed conditionally | E1 three repeated calls on one deterministically revised argument; fresh chain correctly skipped second Critic | E1 had 21 additional findings with high repetition variability; semantic review pending; no silence-as-correctness claim |
| Integrated robustness | CPU-only validator regression complete | 52/52 frozen mutations detected and 6/6 controls accepted | Validator-level robustness, not model inference or physical safety evidence |
| Physical evidence admission / safety verification | Not demonstrated | Admission flags remained false in the cited Drafter runs | No result in this package certifies physical safety |

## Validation levels

Production implementation means the callable framework paths and contracts in the repository. Scripted CPU integration tests exercise fixtures and validators without a model. Genuine GPU inference is identified only where request-bound model traces exist. Host validation checks schema, hashes, bindings and rules. Human reasoning evaluation is reported only for the exact argument reviewed. Physical evidence admission and physical safety verification are separate and were not established by these results.

See the [experiment reproduction index](EXPERIMENT_REPRODUCTION_INDEX.md) for CPU-only verification commands and the [final publication package](../final_publication_20261202/) for consolidated tables, figures and reproducibility records.

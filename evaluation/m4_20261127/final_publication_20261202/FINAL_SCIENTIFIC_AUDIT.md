# Final scientific audit and publication results

**Audit date:** 2026-12-02  
**Frozen implementation base:** `300db245677246927620833c22737c63c3a7985e`  
**Scope:** original RQ1–RQ4, human reasoning review, Task 8A/8B, Conditions A/B, fresh genuine integrated execution, robustness regression, and supplementary E1–E3. This package consolidates and audits existing results. It does not rerun inference or alter frozen scores.

## Executive summary

The work demonstrates functioning evidence retrieval, deterministic validation, structured argument generation, and several bounded model-backed framework paths. It does **not** establish physical safety or general effectiveness. Results are development or retrospective evaluations with small or repeated cohorts; semantic correctness and physical evidence admission remain separate requirements.

RQ1 Phase 5K verified 133 complete retrievals and 71 appropriate abstentions among 216 query instances; 12 normal replay records remain unavailable because their fault fixtures were not run. A separate 12-case source-integrity fault set was rejected correctly. RQ2 Task 7C scored 18/20 available cases (TP=7, FP=2, TN=8, FN=1); same-scene coverage was 20/120 applicable object units, with 100 abstentions, and cross-task decisions were 0/100. RQ3's exposed development pilot detected 8/24, 9/24, and 10/24 mutations under T/R/C, with limited clean-control false positives. RQ4's earlier repeated Qwen revision pilot repaired three planted defects across nine outputs, but it is not an independent effectiveness study.

The original Task 8A Drafter generated five unresolved object-level conclusions, with no evidence admitted for a physical safety claim. Two project contributors agreed on 30/30 reasoning-review judgments for those exact five graphs; that is not independent physical validation. Task 8B Conditions A and B each abstained on all three cases; Condition B's independent CPU verifier confirmed 0/3 accepted revisions and 0/3 repairs. The fresh genuine integrated execution accepted the Drafter output, received a valid model-backed first Critic report with zero actionable findings, and correctly skipped Revision and second Critic. A 58-case CPU robustness regression detected 52/52 mutations and accepted 6/6 controls using deterministic input-bound validators; it did not use model inference.

Supplementary E1 made three genuine second-Critic calls on the same deterministically revised argument: 21 additional findings were emitted (10, 0, 11), while the planted target defect was reflagged 0/3 times. These findings require blinded semantic adjudication; Critic silence is not proof of correctness. Supplementary E2's five accepted Drafter runs had identical object/node/outcome structure after removing only run-specific provenance, and each had a valid model-backed Critic response with zero findings. This is structural/outcome stability for one argument template, not five independent cases or semantic validation. Supplementary E3's strict frozen scoring produced deterministic case-level TP=1, FP=0, FN=3; model-proposed repeated-response TP=0, FP=10, FN=12; combined repeated-response TP=3, FP=10, FN=9. Combining increased scored true positives relative to the model-only channel by importing deterministic detections, but also retained ten model false positives; it did not improve recall over deterministic rules (both 0.25) and reduced precision to 0.231.

## Experimental setup and provenance

### Models and execution configuration

The supplementary GPU runs used `Qwen/Qwen3-32B`, checkpoint revision `9216db5781bf21249d130ec9da846c4624c16137`, served with vLLM 0.31.0, BF16, tensor parallelism 2, maximum model length 24,576, XGrammar structured output, and thinking disabled. Experiment-specific sampling settings are in `MODEL_AND_CONFIGURATION.csv` and the supplementary frozen protocol. E2 Drafter used temperature 0.7/top-p 0.8; Critic used temperature 0.6/top-p 0.95/top-k 20. E1 used the saved production second-Critic configuration without a seed override. E3 used seeds 20261211–20261225. These supplementary model calls used authorized GPUs 1 and 2. No new checkpoint was downloaded.

Earlier Task 8A/8B and original RQ3/RQ4 runs used the same Qwen3-32B checkpoint family where specified by their recorded configuration, but their sampling parameters, prompts, saved inputs, and study units differ. Refer to the exact source protocol for each experiment; the supplementary configuration must not be retroactively assigned to original experiments. The production validators and CPU analyses are deterministic software checks, not model evaluations.

### Samples and experimental units

| Study | Unit and denominator | Status |
|---|---|---|
| RQ1 Phase 5K | 216 query instances across 24 executions, 18 variants, 72 templates; includes repeated instances | Exposed development replay |
| RQ2 calibration | 3 variants in one source group; binary metrics on 2 applicable rows, third row NA | Retrospective calibration |
| RQ2 Task 7C | 20 cases/10 matched source groups; 18 scored, 2 provenance-unavailable | Retrospective, no prospective holdout |
| RQ2 expanded coverage | 60 same-scene executions, 300 object units; 120 applicable; plus 38 cross-scene preflights | Coverage only; no accuracy labels |
| RQ3 original pilot | 12 cases (8 mutations, 4 controls), 2 parent groups, 3 repeats/condition; 108 valid responses; 9 failed attempts retained | Development-only; labels are developer-authored |
| RQ4 original Revision | 3 planted defect cases, 2 parent groups; Qwen 3 repeats/case (9), template 1/case (3) | Development pilot; one defect family |
| Task 8A reasoning review | 5 object graphs × 6 GSN questions = 30 judgments | Two project contributors, exact Task 8A argument only |
| Integrated robustness | 58 inputs: 52 mutations and 6 clean controls | CPU-only deterministic regression; validator-level |
| Task 8B A/B | 3 seeds per condition | Model-backed chain with CPU validation; all abstained |
| Fresh genuine integrated | One genuine chain, 2 model requests | Model-backed generation and Critic; no revision activated |
| E1 | One deterministically revised argument, 3 second-Critic repetitions | Repeated measurements; same parent argument |
| E2 | One genuine case/argument template, 5 Drafter seeds and 5 Critic calls | Repeated measurements, not independent cases |
| E3 | One human-reviewed parent, 4 development mutations + one clean control, 3 Critic repetitions per input | Development-associated mutations; 5 cases, 15 model calls |

### Metric definitions and validation levels

Precision = TP/(TP+FP), recall = TP/(TP+FN), F1 = harmonic mean of precision and recall. Counts are presented with the unit explicitly identified: source case, query, object, mutation, model response repetition, or human judgment. An unavailable or abstained result is not a negative label. Coverage is the proportion of applicable units receiving a determinate output. Agreement is raw agreement unless a chance-adjusted statistic is defined and estimable. Repeated outputs over the same parent are not independent cases.

Validation levels are kept distinct: (1) schema/contract or deterministic host validation; (2) genuine model generation/review; (3) human reasoning evaluation; (4) physical evidence admission; and (5) physical safety verification. Success at an earlier level does not imply success at a later level. No consolidated result is a physical safety certification.

## Original research-question results

### RQ1 — Evidence retrieval

Phase 5K actual replay and corrected offline adjudication found 133/216 verified complete, 71/216 correct abstentions, 12/216 unavailable normal-run records, and zero confirmed false-complete retrievals. The separate source-integrity fault suite rejected/abstained on 12/12 frozen faults. It independently checked 150 numeric samples and 232 citations. The historical C4 subset reported exact 10/18, semantic 10/18, lexical 8/18. These cohorts differ and should not be pooled. See `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/RQ1_FINAL_RESULTS.md` and `OFFLINE_ADJUDICATION_V3.md` at the source repository.

### RQ2 — Checker

Calibration applicability agreement was 3/3. On the two applicable rows, TP=1, TN=1, FP=0, FN=0; the third was NA. Task 7C's 18 executed cases yielded TP=7, FP=2, TN=8, FN=1: precision 77.78%, recall 87.50%, F1 82.35%, accuracy 83.33%. Coverage was 18/20; the two unexecuted cases are not negatives. Expanded same-scene coverage was 20/120 applicable object units (16.7%), with 100/120 abstentions (83.3%). Cross-task determinate decisions were 0/100. The 100 cross-task rows shared a no-in-scope-fall plus incomplete-static-negative path; this is a coverage/root-cause finding, not accuracy. Physical checker admission remains blocked and one reference/state conflict remains unresolved.

### RQ3 — Critic

Across T/R/C, mutation detections were 8/24, 9/24 and 10/24; with deterministic rules combined: 10/24, 10/24 and 11/24. Clean-control false positives were 0/12, 1/12 and 3/12; reference-correct responses were 20/36, 20/36 and 19/36. The 12 cases came from two parent groups, with no independent cases; labels await independent review. Condition C is checker-status only. The task-specific source tables retain per-case scores and failed attempts.

### RQ4 — Revision

On three planted unsupported-guarantee cases, Qwen produced correct repairs in 9/9 repetitions; the deterministic template did so in 2/3 cases. Qwen fixed the planted defect 9/9, preserved evidence support 9/9 and scope 9/9, and introduced no new problem in 9/9. The template's corresponding counts were 3/3, 2/3, 2/3, and 2/3. The second Critic reflagged the target defect 0/9 for both approaches and raised new objections on 2/9 Qwen outputs and 2/3 template outputs. Human judgments came from one consensus form; inter-rater reliability is unavailable. This is a small repeated development pilot, not broad repair effectiveness.

## Integration, reasoning review, and robustness

### Task 8A and Task 8B

Task 8A used one genuine Qwen Drafter request. It produced five object graphs, five `insufficient_information` outcomes, 135 context-only evidence items, zero graph-eligible/admitted items, and 15 explicit evidence gaps. Host validation accepted the structure; physical evidence admission was false. Two project contributors agreed on all 30 reasoning-review judgments across six questions for these exact five graphs. This review is neither independent nor physical safety verification.

Condition A and Condition B each made three model requests and yielded zero accepted revisions. Condition B produced three valid abstentions and zero repairs; the independent production CPU verifier passed all three seeds. A and B must remain separate conditions; no second-Critic request occurred for B.

### Seed-42 Critic provenance reconciliation

The apparent conflict is a report-path attribution error, not evidence that the genuine model request did not occur. The genuine first-Critic report at `task8b-execution-retrieved-20261201/fresh_genuine/task8b/genuine/first/CRITIC_REPORT_1.json` records `openai_compatible`, `called=true`, Qwen/Qwen3-32B, a valid response, and request hash `e62551e7…3549`. Its exact argument bundle hash is `b3ac541e…d1d1`. The supplementary E2 comparison initially read the separate CPU-only downstream comparison report (`backend=none`, `called=false`) for the same argument and same request-object hash. Both saved records exist; only the first is a genuine model call. E2's corrected five-run table uses that genuine report. All five E2 model-backed Critic reports are valid and contain zero findings.

The five Drafter argument bundle hashes differ because run provenance differs. Removing only the run-specific `run_id` yields the same normalized semantic bundle hash, `05e348bc…d277e`; graphs, objects, nodes, edges and outcomes are identical. Thus this is exact structural/outcome consistency under seed variation, not variation across five unique cases. Across all 25 object outcomes the label was `insufficient_information`; there were zero citations, empirical admission remained false, and `safety_claim_verified` remained false. Four newly generated Drafter calls have no request-bound token-usage record, so their token counts are unavailable; their recorded runtimes are 115.052, 114.237, 114.847 and 113.553 seconds. Do not impute token usage from other runs.

The five arguments are not the exact Task 8A argument bundle used in the historical contributor review. Although normalized semantic structure matches after removing `run_id`, historical human judgments do not bind to these exact artifacts and are not reused. A blinded GSN review packet has been prepared privately for all five; the public package includes no human-review identifiers or answer key.

### Fresh genuine integrated execution

The seed-42 genuine integrated chain has one accepted Drafter output and one valid genuine model-backed first Critic call, with zero actionable findings. Revision and second Critic were correctly skipped. Drafter usage was 4,418 input/2,313 output tokens and 113.815 s; Critic usage was 3,390/6 tokens and 1.128 s model latency. The complete chain took 117.688 s (reported pipeline total 7,808 input/2,319 output tokens includes the recorded stage totals). This establishes a successful bounded framework path and correct conditional stage control, not repair effectiveness, independent semantic correctness, evidence admission or safety.

### Integrated robustness

The frozen CPU regression detected 52/52 mutations and accepted 6/6 controls across 58 input cases. 47 mutation detections came from request/argument validators and 5 from deterministic C12 rules. This is contract/validator robustness evidence, not a model-backed Critic experiment and not a sample of real-world safety cases.

## Supplementary E1 — Second-Critic finding variability

Three valid model-backed second-Critic repetitions on the same deterministic repair yielded 10, 0 and 11 findings (mean 7, sample SD 6.08, sample variance 37, range 0–11). The original planted C12 unsupported-guarantee target was reflagged 0/3. The 21 additional findings were: repetition 1, ten C02 findings; repetition 2, none; repetition 3, five C02, five C09 and one unlocalized C12. All cited-evidence lists were empty.

Under the frozen signature (category + object + node + exact quoted statement), repetition 1 versus 3 shared 5 of a 16-signature union (Jaccard 0.3125); 1 versus 2 and 2 versus 3 shared zero. The five shared C02 locations are near-duplicate concerns; the full finding texts differ. Twenty C02/C09 findings are semantic judgments for blinded review. One unlocalized C12 is not a valid localized reflag under the frozen scoring contract, although any broader concern still merits review. No finding was silently relabeled using model output. A private blinded review packet separates judgments from the answer key and is excluded from this publication package.

## Supplementary E2 — Stochastic stability

Five accepted Drafter outputs (seed 42 existing run and supplementary seeds 43–46) contain the same five object graphs and 20 nodes/15 edges, with one outcome category repeated across the 25 object-run units. Each had one valid model-backed Critic call with zero findings. All model Critic calls used 3,390 prompt and 6 completion tokens; latencies were 1.128, 0.533, 0.326, 0.323 and 0.323 seconds. Drafter tokens for seeds 43–46 are unavailable, while run times are available. No evidence citations were emitted; all admission flags remained false. Structural acceptance does not establish reasoning correctness. A blinded packet applies the existing six GSN questions; human review remains pending.

## Supplementary E3 — Targeted Critic robustness

Four development mutations (two unsupported guarantees, two scope narrowings) and one clean control were each evaluated in three genuine Critic repetitions (15 valid responses). The deterministic rule channel is scored once per input case, so its case-level TP=1, FP=0, FN=3 (precision 1.00, recall .25, F1 .40). The frozen legacy aggregate multiplied deterministic detections across response repetitions; that historical count is preserved in `E3_SCORING_SUMMARY.json`, but the protocol-consistent case-level table here avoids pseudo-replication. The model-proposed channel yielded response-level TP=0, FP=10, FN=12; combined scoring yielded TP=3, FP=10, FN=9. Model proposals had no exact frozen `claim_quote` match for any of the 12 positive response slots. The model-only strict score therefore has zero TP despite some generic or partially localized objections.

By mutation family, deterministic rules detected the Orange unsupported-guarantee case (1/2 guarantees) and neither scope narrowing (0/2); the model strict score detected neither family. In repeated response slots, the model produced 3 guarantee-family and 7 scope-family false positives, with 0 TP in both families; combined scoring had guarantee TP=3, FP=3, FN=3, and scope TP=0, FP=7, FN=6. Strictly correct target localization occurred in 4/12 positive repetitions, but correct target plus expected category in 3/12; exact quote compliance was 0/12. These localization counts are descriptive and do not override the frozen primary scoring rule. The clean control had zero score-relevant false positives in 3/3 repeats; its third response contained five off-target C02 findings that did not match the frozen defect criteria.

Combining did not improve recall over deterministic rules: both were 0.25. It raised apparent TP by importing the three repeated Orange rule detections, while retaining ten response-level model FPs, reducing precision from 1.00 to 3/13=0.231 and F1 from 0.40 to 0.24. These are repeated outputs over a single fixed parent and development mutations, not independent safety-case estimates. Critic findings and deterministic flags are not human determinations of semantic correctness.

## Request reconciliation and integrity notes

The frozen plan reserved 34 request slots: E1=3, E2=16, E3=15. Actual generation requests were E1=3, E2=8 and E3=15, total 26. E2's four Revision slots were inapplicable after zero actionable first-Critic findings; its four second-Critic slots were inapplicable because no Revision was accepted. The server log contains exactly 26 successful chat-completion POSTs; request-bound raw response digests match all 26 source records; no automatic retries are recorded. Where available, summed token usage was 74,865 input and 7,094 output tokens; E2 Drafter token counts are unavailable. Sum of recorded inference latencies is 804.314249 seconds. The server log is aggregate corroboration, not a per-response identity source; identities are reconciled using request-bound records and raw digests.

Two source-checksum entries in the supplementary manifests do not match the merge-commit source snapshot: `integration/revision_r1v3.py` matches an older commit and `drafter/revision/r1v3.py` also matches an older commit. The latter hash appears in the E3 manifest although E3 Critic inference did not use that revision source. The frozen manifests, saved outputs and reports are preserved unchanged; this discrepancy is explicitly listed in `INPUT_SOURCE_CHECKSUM_AUDIT.csv` and is not repaired by substituting new hashes. E1's run manifest reports commit `300db…` and clean tree, so the mismatch requires provenance follow-up before any claim of exact source reproduction.

## Human-review tasks and publication guidance

1. Review the 20 unresolved E1 C02/C09 findings in the blinded packet; adjudicate semantic validity, duplicate status, and whether correction is justified. Treat the unlocalized C12 separately.
2. Review all five E2 arguments with the existing GSN questions. These are project-generated repeated arguments; the historic Task 8A review is not transferable to these exact bundles.
3. Complete the already planned independent review of the original RQ3 developer-authored labels before making any general Critic accuracy claim.
4. Keep physical evidence admission and physical safety verification as explicit uncompleted stages. Do not describe model stability, host validation, Critic silence, or reviewer agreement as safety certification.

The full metric-to-source map, denominator, configuration, development status, validation level and limitations are in `FINAL_METRIC_PROVENANCE.csv`. Exact supplementary run records are in the source experiment directories named in `SUPPLEMENTARY_REQUEST_RECONCILIATION.csv`; private raw responses and blinded review keys are excluded from the public pull request. Earlier results remain immutable dated snapshots.

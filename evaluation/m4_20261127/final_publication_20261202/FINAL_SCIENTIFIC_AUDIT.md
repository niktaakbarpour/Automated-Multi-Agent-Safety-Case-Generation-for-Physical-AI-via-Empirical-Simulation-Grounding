# Final scientific audit and publication results

**Audit date:** 2026-12-02  
**Frozen implementation base:** `300db245677246927620833c22737c63c3a7985e`  
**Scope:** original RQ1–RQ4, human reasoning review, Task 8A/8B, Conditions A/B, fresh genuine integrated execution, robustness regression, and supplementary E1–E3. This package consolidates and audits existing results. It does not rerun inference or alter frozen scores.

## Executive summary

The work demonstrates functioning evidence retrieval, deterministic validation, structured argument generation, and several bounded model-backed framework paths. It does **not** establish physical safety or general effectiveness. Results are development or retrospective evaluations with small or repeated cohorts; semantic correctness and physical evidence admission remain separate requirements.

RQ1 Phase 5K verified 133 complete retrievals and 71 appropriate abstentions among 216 query instances; 12 normal replay records remain unavailable because their fault fixtures were not run. A separate 12-case source-integrity fault set was rejected correctly. RQ2 Task 7C scored 18/20 available cases (TP=7, FP=2, TN=8, FN=1); same-scene coverage was 20/120 applicable object units, with 100 abstentions, and cross-task decisions were 0/100. RQ3's exposed development pilot detected 8/24, 9/24, and 10/24 mutations under T/R/C, with limited clean-control false positives. RQ4's earlier repeated Qwen revision pilot repaired three planted defects across nine outputs, but it is not an independent effectiveness study.

The original Task 8A Drafter generated five unresolved object-level conclusions, with no evidence admitted for a physical safety claim. Two project contributors agreed on 30/30 reasoning-review judgments for those exact five graphs; that is not independent physical validation. Task 8B Conditions A and B each abstained on all three cases; Condition B's independent CPU verifier confirmed 0/3 accepted revisions and 0/3 repairs. The fresh genuine integrated execution accepted the Drafter output, received a valid model-backed first Critic report with zero actionable findings, and correctly skipped Revision and second Critic. A 58-case CPU robustness regression detected 52/52 mutations and accepted 6/6 controls using deterministic input-bound validators; it did not use model inference.

Supplementary E1 made three genuine second-Critic calls on the same deterministically revised argument: 21 additional findings were emitted (10, 0, 11), while the planted target defect was reflagged 0/3 times. These findings require blinded semantic adjudication; Critic silence is not proof of correctness. Supplementary E2's five accepted Drafter runs passed their saved generation and contract-validation records and had identical object/node/outcome structure after removing only run-specific provenance; each had an exact request-bound genuine Critic report with zero findings. This is structural/outcome stability for one argument template, not five independent cases or semantic validation. Supplementary E3 evaluator v2 corrected a production representation mismatch without changing the protocol: deterministic case-level TP=1, FP=0, FN=3; accepted model findings TP=3, FP=7, FN=9; combined accepted TP=6, FP=7, FN=6. Corrected combined response-level precision/recall/F1 are .462/.500/.480. The original v1 scores remain preserved and are explicitly historical; see [E3 evaluator correction v2](E3_EVALUATOR_CORRECTION_V2.md).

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

The apparent conflict involves two saved reports evaluating the same seed-42 argument/request provenance, not two model requests. The genuine report at `task8b-execution-retrieved-20261201/fresh_genuine/task8b/genuine/first/CRITIC_REPORT_1.json` has file SHA-256 `586ece0d…9a9c`, backend `openai_compatible`, `called=true`, model Qwen/Qwen3-32B, raw response SHA-256 `9d0f2143…631b`, request SHA-256 `e62551e7…3549`, and argument-bundle SHA-256 `b3ac541e…d1d1`. The separate `fresh_genuine/drafter/downstream-cpu/CRITIC_REPORT.json` has file SHA-256 `084a0267…c244`, backend `none`, `called=false`, the same provenance request and argument hashes, and is a CPU-only report. The earlier E2 table selected the CPU report by path; evaluator v2 uses the genuine report. The model call is counted once in the 26 actual requests. All five corrected E2 Critic reports are genuine and valid with zero findings.

The five Drafter argument bundle hashes differ because run provenance differs. Removing only the run-specific `run_id` yields the same normalized semantic bundle hash, `05e348bc…d277e`; graphs, objects, nodes, edges and outcomes are identical. Thus this is exact structural/outcome consistency under seed variation, not variation across five unique cases. Across all 25 object outcomes the label was `insufficient_information`; there were zero citations, empirical admission remained false, and `safety_claim_verified` remained false. Four newly generated Drafter calls have no request-bound token-usage record, so their token counts are unavailable; their recorded runtimes are 115.052, 114.237, 114.847 and 113.553 seconds. Do not impute token usage from other runs.

The five arguments are not the exact Task 8A argument bundle used in the historical contributor review. Although normalized semantic structure matches after removing `run_id`, historical human judgments do not bind to these exact artifacts and are not reused. A blinded GSN review packet has been prepared privately for all five; the public package includes no human-review identifiers or answer key.

### Fresh genuine integrated execution

The seed-42 genuine integrated chain has one accepted Drafter output and one valid genuine model-backed first Critic call, with zero actionable findings. Revision and second Critic were correctly skipped. Drafter usage was 4,418 input/2,313 output tokens and 113.815 s; Critic usage was 3,390/6 tokens and 1.128 s model latency. The complete chain took 117.688 s (reported pipeline total 7,808 input/2,319 output tokens includes the recorded stage totals). This establishes a successful bounded framework path and correct conditional stage control, not repair effectiveness, independent semantic correctness, evidence admission or safety.

### Integrated robustness

The frozen CPU regression detected 52/52 mutations and accepted 6/6 controls across 58 input cases. 47 mutation detections came from request/argument validators and 5 from deterministic C12 rules. This is contract/validator robustness evidence, not a model-backed Critic experiment and not a sample of real-world safety cases.

## Supplementary E1 — Second-Critic finding variability

Three valid model-backed second-Critic repetitions on the same deterministic repair yielded 10, 0 and 11 findings (mean 7, sample SD 6.08, sample variance 37, range 0–11). The original planted C12 unsupported-guarantee target was reflagged 0/3. The 21 additional findings were: repetition 1, ten C02 findings; repetition 2, none; repetition 3, five C02, five C09 and one unlocalized C12. All cited-evidence lists were empty.

Under the frozen signature (category + object + node + exact quoted statement), repetition 1 versus 3 shared 5 of a 16-signature union (Jaccard 0.3125); 1 versus 2 and 2 versus 3 shared zero. The five shared C02 locations are near-duplicate concerns; the full finding texts differ. Twenty C02/C09 findings are semantic judgments for blinded review. One unlocalized C12 is not a valid localized reflag under the frozen scoring contract, although any broader concern still merits review. No finding was silently relabeled using model output. Per-finding quotes, evidence IDs, proposed corrections, duplicate signatures, and review disposition are in `tables/E1_FINDING_DETAILS_V2.csv`; the blinded packet and answer key remain separately permissioned and are excluded from this package.

## Supplementary E2 — Stochastic stability

Five accepted Drafter outputs (seed 42 existing run and supplementary seeds 43–46) contain the same five object graphs and 20 nodes/15 edges, with one outcome category repeated across the 25 object-run units. Each had one valid model-backed Critic call with zero findings. All model Critic calls used 3,390 prompt and 6 completion tokens; latencies were 1.128, 0.533, 0.326, 0.323 and 0.323 seconds. Drafter tokens for seeds 43–46 are unavailable, while run times are available. No evidence citations were emitted; all admission flags remained false. Structural acceptance does not establish reasoning correctness. All ten seed pairs have identical normalized argument structure after removing only `run_id`, but no exact argument bundles are identical. Per-seed graph, edge, node statement, evidence-reference and object outcome/citation comparisons are in `tables/E2_GRAPH_COMPARISON_V2.csv`, `tables/E2_EDGE_COMPARISON_V2.csv`, `tables/E2_NODE_COMPARISON_V2.csv`, and `tables/E2_OBJECT_OUTCOME_COMPARISON_V2.csv`. The existing blinded GSN packet applies six questions; human review remains pending.

## Supplementary E3 — Targeted Critic robustness (evaluator v2)

Four development mutations (two unsupported guarantees, two scope narrowings) and one clean control were each evaluated in three genuine Critic repetitions (15 valid responses). A production representation mismatch caused v1 to read `claim_quote` from accepted production findings even though the production adapter embeds the exact quote at the start of `explanation` and drops the field. Evaluator v2 joins each request-bound raw proposal to its accepted production finding through the exact lossless adapter transformation or to an explicit rejection record; no fuzzy matching is used and rejected proposals are not scored as accepted detections. Frozen inputs, reference judgments and rules are unchanged.

Corrected deterministic case-level counts are TP=1, FP=0, FN=3 (precision 1.00, recall .25, F1 .40). On matched repeated response slots, deterministic projection is TP=3, FP=0, FN=9 (same rates; the same rule output is repeated three times per case). Accepted model findings are TP=3, FP=7, FN=9 (P=.30, R=.25, F1=.273); combined accepted findings are TP=6, FP=7, FN=6 (P=.462, R=.50, F1=.48). Raw proposals also score 6/7/6 as a diagnostic, but include three Orange proposals rejected as duplicates; they are not accepted detections. In total, 21 raw proposals were mapped to 18 accepted and 3 rejected findings.

By mutation family, deterministic rules detected 1/2 unsupported guarantees and 0/2 scope narrowings. Accepted model findings detected 3/6 guarantee response slots and 0/6 scope response slots; combined accepted findings detected 6/6 guarantee slots and 0/6 scope slots. The model produced seven false-positive findings on the scope-family slots. Across 12 mutated response slots, target localization was 8/12 for raw proposals and 5/12 for accepted findings; target plus expected category was 6/12 and 3/12; target plus exact mutation quotation was 8/12 and 5/12. These are descriptive repeated-measure diagnostics, not independent cases.

The earlier statement that combined evaluation did not improve recall is superseded: corrected combined recall is .50 versus .25 for the deterministic repeated-slot projection, while precision drops from 1.00 to .462 because seven accepted relevant findings do not satisfy the frozen criteria. F1 is .48 versus .40. The clean control produced five off-target C02 findings in one response (1/3 responses with any findings), but these are outside the frozen targeted category set; relevant false-positive findings and relevant false-alarm responses are 0 and 0/3. The seven false positives refer to the mutated scope slots, not the clean control. All results remain development-associated mutations from a single parent, not independent safety cases or human semantic judgments. Full versioned tables and examples are in `tables/E3_V2_*` and `E3_EVALUATOR_CORRECTION_V2.md`.

## Request reconciliation and integrity notes

The frozen plan reserved 34 slots: E1=3, E2=16, E3=15. Actual model requests were E1=3, E2=8 and E3=15, total 26; there are 26 unique mapped request IDs, no duplicates, and no unexpected requests. All 26 recorded model completions and execution-artifact digests verify at their correct digest layers. Exact serialized request objects are retained and rehashed for 23/26; the three E1 repeated second-Critic request objects were not retained, although each report binds to the exact revised argument bundle and carries a valid self-recorded request hash. E2's four Revision slots were skipped after saved valid zero-finding Critic reports; its four second-Critic slots were skipped because no Revision was accepted. The 26 successful server-log POSTs are aggregate corroboration only, not per-request identity proof. No retries are recorded. Summed token usage is 74,865 input and 7,094 output tokens where recorded; four E2 Drafter token counts remain unavailable. Summed recorded inference latency is 804.314249 seconds. E3 execution-ledger response hashes are hashes of saved `RESPONSE_REP*.json` artifacts, not raw completion strings; the reconciliation path column points to `RESULT_REP*.json` projections, while v2 verifies the actual response artifact and inner raw completion digest separately.

The manifest hash for `integration/revision_r1v3.py` exactly matches commit `94d15453ffd6fdb3e110c476cfc5f22e573dee92`; the manifest hash for `drafter/revision/r1v3.py` exactly matches `a4fbbc05fe5a91b3a49a48f0225cda717487ea3f`. Both differ from the files at merge commit `300db245677246927620833c22737c63c3a7985e`. The integration file changed by 528 insertions and 18 deletions between those versions; the Revision module by 22 insertions and 6 deletions. E1's deterministic-template run manifest records a clean detached checkout at 300db, but no independent remote checkout receipt or executed-file hash was retained. A stale preflight checksum list is plausible, not proven; exact source attribution for E1 remains unresolved. E2 did not execute Revision; E3 Critic did not execute Revision. The mismatches therefore do not change the E2 or E3 scoring conclusions; they limit exact Revision-source reproducibility for E1. Original manifests remain unchanged; details are in `tables/SUPPLEMENTARY_SOURCE_PROVENANCE_FINDINGS.csv`.

## Human-review tasks and publication guidance

1. Review the 20 unresolved E1 C02/C09 findings in the blinded packet; adjudicate semantic validity, duplicate status, and whether correction is justified. Treat the unlocalized C12 separately.
2. Review all five E2 arguments with the existing GSN questions. These are project-generated repeated arguments; the historic Task 8A review is not transferable to these exact bundles.
3. Complete the already planned independent review of the original RQ3 developer-authored labels before making any general Critic accuracy claim.
4. Keep physical evidence admission and physical safety verification as explicit uncompleted stages. Do not describe model stability, host validation, Critic silence, or reviewer agreement as safety certification.

The full metric-to-source map, denominator, configuration, development status, validation level and limitations are in `FINAL_METRIC_PROVENANCE.csv`. Exact supplementary run records are in the source experiment directories named in `SUPPLEMENTARY_REQUEST_RECONCILIATION.csv`; private raw responses and blinded review keys are excluded from the public pull request. Earlier results remain immutable dated snapshots.

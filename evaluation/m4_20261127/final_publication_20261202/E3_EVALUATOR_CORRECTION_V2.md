# Supplementary E3 scoring correction — evaluator v2

**Status:** post hoc CPU-only evaluator correction. The frozen mutation set, reference judgments, response files, model outputs, request manifest, and scoring rules were not changed. Historical v1 tables remain preserved in `tables/E3_METRICS.csv`, `tables/E3_CASE_RESULTS.csv`, and the original `analyze_supplementary.py`.

## Root cause

The frozen protocol requires an exact `claim_quote` match for accepted Critic findings. Raw model JSON contains that field. Production screening checks the raw quote, then converts accepted proposals into a production finding whose `explanation` begins exactly `Quoted statement: {claim_quote}\n{raw explanation}` and removes the standalone `claim_quote` key. Both the original scorer and the first supplementary audit scorer tested `accepted_finding.get("claim_quote")`. The field was absent by design, so the exact-quote predicate failed even for proposals accepted after production had already checked their quote. This caused the reported zero exact quotation matches and zero accepted model true positives.

Evaluator v2 verifies the raw completion digest, parses the request-bound raw response, and joins each raw proposal one-to-one to either (a) an accepted production finding using the exact, lossless production transformation, or (b) an explicit rejected-finding record. It does not use fuzzy quote matching or accept a rejected finding as an accepted detection. Duplicate ambiguous proposals, missing mappings, altered embedded text, or inconsistent acceptance counters fail closed. The three Orange proposals are raw correct proposals, but production rejected them as duplicate findings because the deterministic rule already covered the same target/category; they remain excluded from accepted-model detections.

The response-slot table stores relevant-finding counts and clean-control false-alarm flags from that response's own `all_corrected_metrics` entry. These diagnostics are not cumulative across repetitions. This accounting correction changes no aggregate score.

## Before and after

| Channel | v1 historical TP/FP/FN (P/R/F1) | v2 corrected TP/FP/FN (P/R/F1) | Unit |
|---|---:|---:|---|
| Deterministic rules | 1/0/3 (1.000/.250/.400) | 1/0/3 (1.000/.250/.400) | One score per four mutation cases; one clean control |
| Accepted model findings | 0/10/12 (0/0/0) | 3/7/9 (.300/.250/.273) | 12 mutated response opportunities plus 3 clean responses; repeated responses |
| Combined accepted rules + model | 3/10/9 (.231/.250/.240) | 6/7/6 (.462/.500/.480) | Same repeated response slots |
| Raw model proposals, diagnostic | Not reported | 6/7/6 (.462/.500/.480) | Includes three correct but production-rejected Orange proposals; not the accepted-finding score |

The v2 changes are exactly three additional accepted-model true positives, three fewer false-positive findings, and three fewer missed response opportunities. Combined accepted scoring changes by the same counts. Deterministic case-level scoring is unchanged. A separate deterministic repeated-slot projection is TP=3, FP=0, FN=9; these are the same frozen rule outputs copied across repetitions, not 12 independent cases.

Precision and false-positive counts follow the frozen protocol: TP is a mutated response slot with at least one correct detection; FP is a relevant-category finding that fails the frozen target/category/quote/characterization criteria; FN is a missed mutated response slot. Thus TP/FN use response opportunities and FP uses findings. The unit and both denominators are reported explicitly in `tables/E3_V2_METRICS.csv`.

## Corrected results and diagnostics

- Five development cases: four mutations (two unsupported guarantees, two requirement-scope narrowings) and one clean control; three Critic repetitions per case; 15 valid model responses.
- Raw model proposals: 21 total; 18 accepted by production; 3 rejected as duplicates. Among the 12 mutated response opportunities, raw proposals satisfy the full frozen detection criterion in 6; accepted production findings satisfy it in 3; deterministic rules satisfy it in one case, repeated across its three response slots.
- Family results: unsupported guarantees — deterministic case 1/2; raw proposals 6/6 response slots; accepted model 3/6; combined accepted 6/6. Scope narrowing — deterministic 0/2 cases; raw and accepted model 0 TP, 7 FP findings, 6 FN response slots; combined same.
- Localization among 12 mutated response slots: raw proposals localized the exact target object+node in 8/12, target plus expected category in 6/12, and target plus exact mutation quotation in 8/12. Accepted model findings: 5/12, 3/12, and 5/12 respectively. These descriptive measures do not replace the frozen primary criterion.
- Mutation-case response false alarms: 2/12 slots for raw proposals, accepted findings, and combined accepted findings. The clean control had zero relevant-category false-alarm findings in 3/3 slots. It did produce five off-target C02 findings in one response (1/3 responses with any findings); those C02 findings are outside the frozen targeted category set and are excluded from scored false positives.
- A representative accepted false positive is a C12 finding on the cream temporal-scope mutation: it targets the right statement and repeats the exact quote, but has the wrong expected category and does not meet the frozen scope-characterization cue. A ketchup scope response includes a C03 target proposal with the exact quote, but C03 is outside the relevant expected categories; other C12/C10 findings are off target or unlocalized. The detail table preserves every proposal status and classification.

The earlier claim that combined scoring did not improve recall is no longer correct. On matched repeated response slots, corrected combined recall is .500 versus .250 for the deterministic rule projection, while precision falls from 1.000 to .462 because seven accepted relevant findings fail the frozen criteria. F1 is .480 versus .400. These are repeated responses over one fixed parent, not independent safety cases; the change does not establish general Critic superiority.

## Reproducibility and review

The CPU-only v2 scorer is `score_e3_representation_aware_v2.py`; raw-to-production mappings are in `tables/E3_V2_PROPOSAL_TRACE.csv`, response slots in `tables/E3_V2_RESPONSE_SLOTS.csv`, case and family results in `tables/E3_V2_CASE_RESULTS.csv` and `tables/E3_V2_FAMILY_METRICS.csv`, and examples in `tables/E3_ERROR_EXAMPLES_V2.csv`. Tests use realistic accepted production findings with the quote embedded in `explanation`; rejected duplicate findings, lossy mappings, invalid digests, and incomplete validation records are also covered. No inference was run for this correction.

All five cases are development-associated mutations from one human-reviewed parent. The two E3 scope mutation labels and Critic interpretation remain development judgments, not independent human semantic adjudications. Original RQ3 human review is still pending. Critic silence, deterministic rule matches, or host validation are not evidence of physical safety.

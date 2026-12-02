# Final audit summary for presentation

## Verified supplementary execution

- 26 unique model requests were executed against 34 frozen slots: E1 3/3, E2 8 requests across four additional seeds plus the seed-42 prior run, and E3 15/15. No duplicate or unexpected request IDs and no retries were found. Eight downstream E2 slots were skipped based on saved upstream reports and gate records.
- Request-bound response digests and correct execution-artifact digests verify for all 26 calls. Exact serialized request objects are available for 23/26; three E1 second-Critic requests were not retained, although those reports bind to the exact revised argument bundle. The server's 26 successful POSTs are aggregate corroboration only.
- E2: five accepted Drafter outputs match their actual generation reports and production validation records. All five Critic reports are genuine and bound to their exact argument and request records. The five outputs share graph/node/outcome structure after removing only `run_id`; all 25 object-run outcomes are `insufficient_information`, with zero citations and no evidence admission. This is repeated stability on one argument template, not five independent cases or semantic correctness.

## E3 evaluator correction

The production Critic adapter verifies a raw model quote, then stores it inside `explanation` as `Quoted statement: …` and omits `claim_quote`. The historical evaluator looked for a standalone field on the accepted production finding and incorrectly scored three valid accepted proposals as quote failures. Evaluator v2 maps raw proposals to accepted or rejected production findings by exact lossless transformation; no fuzzy matching or score-rule changes were used.

| Channel | TP / FP / FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Deterministic, case-level | 1 / 0 / 3 | 1.000 | .250 | .400 |
| Accepted model findings | 3 / 7 / 9 | .300 | .250 | .273 |
| Combined accepted rules + model | 6 / 7 / 6 | .462 | .500 | .480 |
| Raw proposals, diagnostic only | 6 / 7 / 6 | .462 | .500 | .480 |

The v2 results cover four development mutations and one clean control from one parent, with three repeated Critic responses per case. TP and FN are response opportunities; FP counts relevant false-positive findings. The deterministic repeated-slot projection is 3/0/9, the same fixed rule result repeated three times per case. Three correct Orange proposals were rejected as production duplicates and do not count as accepted-model TPs. The clean control produced five off-target C02 findings in one response; these are outside the frozen targeted categories, so it has 0/3 relevant false-alarm responses. Corrected combined recall rises versus deterministic rules (.50 vs .25), while precision falls (.462 vs 1.0) due seven false findings. All scores remain development-only; no general superiority or safety claim follows.

## Provenance and review boundaries

The seed-42 E2 report conflict was a report-selection error: a genuine model-backed report and a separate CPU-only report exist for the same argument/request provenance. Only the genuine report counts as a model call. Two source hashes match earlier commits rather than merge commit `300db…`; the run manifest attributes E1 to a clean `300db…` checkout, but no per-file execution receipt proves which source bytes were used. E1 exact source attribution remains unresolved; E2 and E3 did not execute Revision.

E1's 21 additional Critic findings and all five E2 arguments remain pending blinded human reasoning review. Original RQ3 labels also await independent review. Host validation is not semantic correctness; Critic silence is not correctness; physical evidence admission and physical safety were not established.

See `FINAL_SCIENTIFIC_AUDIT.md` for the consolidated original and supplementary results. Corrected tables are `tables/E3_V2_METRICS.csv`, `tables/E3_V2_FAMILY_METRICS.csv`, `tables/E3_V2_LOCALIZATION.csv`, `tables/E3_V1_TO_V2_SCORE_COMPARISON.csv`; corrected figure files are `figures/E3_CRITIC_DETECTION_V2.pdf`, `.svg`, and `.png`. Historical v1 results remain unchanged and labeled historical.

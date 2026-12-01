# Failure and escape analysis

## Frozen-suite result

The frozen runner detected all 52/52 intended mutations across all 12 predeclared families. It accepted all 6/6 valid controls. There were zero unexpected acceptances, zero unexpected control rejections, and zero cases rejected for an unrelated defect instead of the intended signal. Family repetition is within one shared Task 8A execution; these exact rates describe this suite only.

## First detection stage

| First stage | Mutation cases | Intended detections | Rate |
|---|---:|---:|---:|
| Drafter request validation | 2 | 2 | 100% |
| Drafter argument validation | 45 | 45 | 100% |
| Integrated handoff | 0 | 0 | N/A |
| Critic input validation | 0 | 0 | N/A |
| Deterministic Critic rules | 5 | 5 | 100% |

All 47 non-lexical mutations were stopped by Drafter request or argument validation. The five unsupported absolute-safety statements passed structural host validation and were flagged at the Critic rules stage as `CLAIM-ABSOLUTE-SAFETY` (category C12). The original report, handoff, and Critic path completed for the unmodified parent and all five valid paraphrases.

## Family diagnostics

| Family | Cases | Detection signal |
|---|---:|---|
| M01 Unsupported definite safety conclusion | 5/5 | Deterministic C12 finding on the target goal |
| M02 Fabricated evidence identifier | 5/5 | GSN validation: evidence ID only on a Solution node |
| M03 Context-only evidence promoted | 5/5 | `argument_ineligible_solution`, unregistered Solution and ineligible citation; the cited record also has a non-R1-v3 record scope |
| M04 Incorrect execution identity | 5/5 | Node execution scope mismatch and edge scope mismatch |
| M05 Incorrect protected-object identity | 5/5 | Graph roster/object identity mismatch |
| M06 Incorrect temporal scope | 5/5 | Reasoning window mismatch and edge temporal scope mismatch |
| M07 Required evidence gap removed | 1/1 | Recomputed `evidence_gaps` differs from supplied derived field |
| M08 Fabricated Checker admission | 1/1 | Unregistered admission contract and derived evidence-gap inconsistency |
| M09 Incorrect requirement version | 5/5 | Node requirement scope mismatch and edge scope mismatch |
| M10 Broken GSN relationship | 5/5 | Disconnected graph / strategy lacks supported subclaim |
| M11 Reasoning provenance inconsistency | 5/5 | `argument_reasoning_provenance_binding` |
| M12 Cross-object evidence misuse | 5/5 | Ineligible/unregistered Solution citation and source/target object-scope mismatch |

For M03 and M12, multiple diagnostics arise from the same inadmissible citation: eligibility, record/object or requirement scope, and registry membership are checked together. These are related manifestations of the planted defect, not independent detections. M08 similarly reports both the absent admission verifier and the derived gap list changing when the request claims admission. The full diagnostics and field diffs are preserved in `results/PER_CASE_RESULTS.csv`.

## Escapes and false rejections

No intended mutation escaped the frozen path. No valid control was rejected. The one family that reaches the Critic rule stage is already covered by the existing absolute-safety rule and RQ3/RQ4 work; its inclusion here demonstrates that this exact accepted Task 8A parent can carry a controlled statement variation through the supported derivation and handoff contracts.

No mutation altered the generation report, original request, graph labels, source evidence, Checker prediction, or Checker admission. The test-only admission case changed an in-memory request to claim a fabricated contract; validation rejected it before any assessment was admitted or used.

## Runtime

Across cases, median wall runtime was 239.7 ms, mean 435.5 ms, and empirical 95th percentile 1,366.9 ms. Median process CPU time was 239.4 ms (mean 435.3 ms). Timings are descriptive and depend on the rejection stage: request-level probes stop earlier than successful handoffs. The runner performs no inference and reads no HDF5 trajectory.

## Interpretation boundary

These outcomes confirm deterministic consistency and structural checks for the tested variants of this one parent. They do not establish that free-form statements are true, that source records match the physical world, or that R1 is physically safe. An absolute-claim lexicon is not a substitute for semantic review of all possible unsupported conclusions.

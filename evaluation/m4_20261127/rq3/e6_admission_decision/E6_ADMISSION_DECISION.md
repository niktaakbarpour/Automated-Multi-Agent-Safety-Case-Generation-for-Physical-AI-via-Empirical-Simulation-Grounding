# E6 RQ3 independent-source and condition-C admission decision

**Decision date:** 2026-11-23, before the 2026-11-24 scientific-results freeze
**Repository baseline:** origin/main at 333cedc428360a6fe8bc8c57f70ebf6f09ba992a
**Overall decision:** **NO-GO for new RQ3 model inference**
**Condition C physical-checker decision:** **NO-GO; status-only**
**New admitted independent source groups:** **0**

This decision reuses the existing source and eligibility audits. It does not re-open source recordings, access reviewer submissions, restore data, alter eligibility criteria, build cases, or modify frozen results.

## Decision

No canonical independent source group currently satisfies all required RQ3 gates: source identity and access, approved execution-bound R1 scope/reference, source-evidence binding, exposure clearance, and protocol authorization. Historical hashes and manifests establish recorded provenance claims or prior build-time checks; they do not establish current bytes, independent source grouping, source reuse approval, or outcome labels. The approved DRAFTER_GENERATION_MANIFEST.csv still has zero data rows.

Do not make additional Qwen calls for the M4 RQ3 expansion. Freeze the existing 108-response T/R/C run as the M4 RQ3 evidence boundary: 12 semantic cases (8 mutations, 4 clean controls) from two development parent groups and **zero independent groups**. The independent mutation-label review is pending. These results remain development-only and must not be described as independent-source performance.

Condition C in this run exposes checker-admission status only. It contains no independently verified physical checker judgment. Physical checker admission remains blocked; C cannot be interpreted as checked physical evidence or used to claim an effect of checker evidence.

## Audit evidence and source-restoration check

- **Merged PR #39** ([PR](https://github.com/niktaakbarpour/Automated-Multi-Agent-Safety-Case-Generation-for-Physical-AI-via-Empirical-Simulation-Grounding/pull/39), merge commit f2c5e1989c3d829644008871b2a98306d19a50bd) records 20 conditional R1-v3 executions. They have 20 distinct execution IDs and historical trajectory-hash receipts, but 0 verified independent source-group IDs, 0 fresh original-HDF5 rechecks in that audit, 0 admitted cases, and 0 approved generation requests. The aggregate intake had no frozen cohort or labels.
- **Merged PR #41** ([PR](https://github.com/niktaakbarpour/Automated-Multi-Agent-Safety-Case-Generation-for-Physical-AI-via-Empirical-Simulation-Grounding/pull/41), merge commit b64285f3ef3c6b201689e478c305f3d647121432) is a follow-up merged into PR #39’s feature branch, not into main. Its source-binding receipts agree with the prior 20 expected HDF5 hashes, but the 20 exact paths were absent at the one documented root: 0 current files, 0 fresh hashes, and 0 current HDF5 identity checks. It explicitly did not search fallback roots. Its proposed four candidates were owner-review suggestions only, not source-group or scientific approvals. The branch-only follow-up is considered here as audit evidence; it is not present in the latest main tree.
- The **N2 60-candidate inventory** is a separate preparation/eligibility layer. Its 60 same-task-reserved and changed-task/same-scene rows are provisional in shared/ELIGIBILITY_DECISIONS.md, not approved independent RQ3 cases. The 20 RQ3 conditional IDs join to 10 same-task-reserved plus 10 changed-task/same-scene N2 rows. Those 20 have no human reference in the inventory. N2’s run_id-based execution grouping, inventory eligibility flags, or checker_compatible values do not establish RQ3 source independence or physical checker admission.
- An existing **30-execution RQ1-v4 source-recovery/authoring package** is a separate cohort, already present in repository history before the conditional-source audits. It has 30 verified source recordings and 67 distinct referenced source-file hashes in its summary, but 0 exact execution-ID overlap with the 20 RQ3 candidates, 0 independently authored query references, and 0 MP4 recordings. It does not supply RQ3 source authorization, R1 references, or physical-checker evidence. Do not substitute it into RQ3.
- A read-only review of the main history after PR #39 found no later source-restoration receipt, owner authorization, independent source-group assignment, R1-reference freeze, or RQ3 admission decision. The later main changes are RQ3 result documentation, the RQ2 evaluator, and paper technical materials; none closes a source gate. PR #41’s feature-branch receipts do not change that finding.

Thus, **no genuinely new, qualifying source-restoration or authorization evidence postdates and clears the source audits**. Current-byte availability remains unverified for the RQ3 20 in main, and the follow-up audit records them absent at the stated root. Do not infer approval from a producer manifest, prior hash receipt, archive existence, successful table build, or closed/merged PR.

## Gate decision summary

The linked [evidence-to-gate matrix](E6_EVIDENCE_TO_GATE_MATRIX.csv) records each status, artifact, owner, and blocker.

| Gate | Decision | Basis |
|---|---|---|
| Independent source identity/grouping | **FAIL / 0 admitted** | 20 distinct execution IDs are not 20 verified independent groups; source-group IDs/rationale are absent. The N2 60 remain provisional. |
| Current original-source access | **FAIL / 0 of 20 verified** | PR #41 found 0/20 exact HDF5 paths at its documented root; historical hash agreement is not a fresh read or restoration. |
| R1 scope and independent reference | **FAIL / pending** | A general R1 boundary exists, but the complete approved execution-bound configuration and independent R1 review/adjudication/reference freeze are missing for the candidates. |
| Source-evidence binding | **FAIL / 0 requests** | No validated execution/object/selector/hash/interval-bound evidence bundle or request exists; approved generation manifest remains empty. |
| Exposure and partition clearance | **FAIL / pending** | Prior R1 review exposure is known; Critic/source leakage and case partition/blinding approvals are not closed. Existing development parents remain exposed. |
| RQ3 expansion protocol and owner approvals | **FAIL / pending** | The paired design is approved in principle, but required expansion scope, source reuse, reference, leakage, evidence-arm and run-setting approvals remain outstanding. |
| Independent mutation-label review | **PENDING** | Developer-authored 12-case labels have not received a finalized independent review. No reviewer submissions were accessed. |
| Physical checker admission for C | **NO-GO** | shared/ELIGIBILITY_DECISIONS.md marks physical R1 checker admission blocked. The frozen RQ3 C arm is status-only. |
| New Qwen inference | **NO-GO** | No source is admitted, no approved generation row exists, and labels/protocol gates remain open. |

## Frozen-result consistency

The frozen full experiment is evaluation/m4_20261127/rq3/experiment/real_run_20261122T142300Z/. Structural checks found 108 matched requests, 117 retained attempts, 108 server replies, 108 saved per-case rows, and 92 summary rows across T/R/C and repeats 1–3. experiment/make_tables.py regenerated scored_pr34_20261123/RQ3_TABLES.md byte-for-byte from the saved CSVs. The repository-level RQ3_PER_CASE_RESULTS.csv and RQ3_SUMMARY.csv have the same SHA-256 values as the final scored files. The root RQ3_TABLES.md differs from the final scored table only by omitting its concluding evidence-link, independence, pending-review, and condition-C limitation note; the quantitative table content is identical. Frozen files were not rewritten. SHA-256 values observed:

| Artifact | SHA-256 |
|---|---|
| RQ3_RESPONSES.jsonl | 42f1aef874af00435cb892a5b78de7879629a91229e9b2fe30125903411e4fe7 |
| scored_pr34_20261123/RQ3_PER_CASE_RESULTS.csv | 6df445fb11c4d4f669527b20e9f93b4884c38dc69429de304f459b73c491099c |
| scored_pr34_20261123/RQ3_SUMMARY.csv | 2767768748b51caf88c8b945e417b7e85b8e4a75c926efbfcfe7dcd639097f6d |
| scored_pr34_20261123/RQ3_TABLES.md | 8ea0986ad3c563ed8205276de8b4d92bbc9411179acd23c17f3255dc8d29ae4a |

The approved RQ3 generation manifest validator also reports 0 rows and inference=NOT_RUN for the expansion manifest.

This consistency check confirms the saved reports reproduce from frozen scores. It does not re-score against new labels, validate source truth, or convert the current run into an independent evaluation.

## Owners and reconsideration conditions

The RQ3/project owners (Nikta and Alex under the M4 protocol) would need to record scope, cohort, partition, model/run and evidence-arm approvals. The R1 owner must approve source reuse, the exact requirement configuration, source-bound interval and evidence policy. The authorized review coordinator must obtain and freeze independent R1 references before scoring. The Critic owner must close or explicitly accept the exposure/contract audit. A source custodian must provide restored current bytes at an authorized location with exact path/hash/identity receipt, and an accountable source-group owner must document canonical group identity and independence rationale. Only after all those artifacts exist should the generation manifest be populated and revalidated on CPU.

These are prerequisites for a new decision, not an authorization to proceed. The November 24 freeze remains in force. No further Qwen calls are recommended for the current M4 evidence boundary.

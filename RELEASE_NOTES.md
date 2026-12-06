# M6 release notes — draft for review

## Included

- Clean-machine Python 3.12 setup using pinned CPU and visualization dependencies, tested model download commands, and CPU/GPU resource requirements.
- Dataset preparation instructions for an authorized local directory, with the exact public inventory, checksum list, package configuration, and destination map. DOI download is implemented but remains gated until the published DOI is supplied.
- Exact saved-result, table, figure, integration, and experiment replay commands, with seeds, outputs, input prerequisites, and explicit CPU/GPU/human-decision boundaries.
- Script inventory, editable integration workflow diagram, MIT license scope, third-party/data notices, citation metadata, and team contribution records.
- Cleanup-branch result map and Table 2 exporter/CLI test, preserving their contribution history.

## Results and validation

- Table 2 exporter regenerates the selected frozen Task 7C metrics (18/20 scored; precision 77.8%, recall 87.5%, F1 82.4%, accuracy 83.3%) and same/changed-task coverage (20/20 and 0/100). The checked-in TeX source is still a technical skeleton whose RQ2 rows need author reconciliation with this presentation.
- Frozen results can be checked and public CPU figures regenerated. This is not a claim that all original experiments can be replayed from a clean public clone.
- M4 CPU command groups passed locally, including the 45-test revision/pipeline group, 37-test production/framework/regression group, and 12 Condition B binding tests. The historical pre-PR #63 rejection reproduced with exit code 2.
- Visualization dependency lock installed in a fresh Python 3.12 environment; `pip check` passed. Visualization tests: 47 passed, 4 skipped. Twenty figure records and 26 panel outputs regenerated; F07 and F12 remained input-gated.
- Dataset interface tests: 15 passed. The Terminal 3 public package passed its 24 supplied checksum entries; the new interface verified the 25-file, 1,786,335,870-byte local candidate and staged 25 configured symlink destinations without copying data. Saved-result checks passed, including the 8-file fixture with zero model calls. Table 1–4 regeneration passed. All 80 publication checksums passed.
- README local links, M4/visualization `pip check`, and `git diff --check` passed. Latest fetched `origin/main` (`80eadadb87a32823f7c4771f0c17f8979b330528`) is merged into the candidate.

## Remaining boundaries

- RQ1/RQ2 fresh replay requires source-bound recordings and joins not included in the repository. RQ3/RQ4 fresh inference requires the recorded Qwen3-32B checkpoint and compatible GPU service; some stages require human review. F07/F12 figure outputs remain gated by their specified inputs.
- No complete end-to-end total runtime is claimed where evidence is incomplete. Historical measured runtimes and explicit unmeasured stages are listed in `docs/M6_REPRODUCTION.md`.
- The public v1.0.0 dataset candidate is prepared but not deposited; no DOI has been supplied. The anonymized human-reference supplement is approved for publication and awaits integration into the final inventory. The original coordinator-only reviewer return archive remains excluded.
- Publication metadata names Mhd Ryiad Almohamad Alelaioy; historical Git author metadata remains unchanged.
- Author reconciliation of the checked-in RQ2 TeX skeleton with the selected Task7C Table 2 result and approval of final manuscript/contribution prose remain pending.
- The local unsanitized branch still has the restricted original reviewer archive in historical objects. A separate archive-only sanitized candidate is prepared; remote history is unchanged. The original return is distinct from the approved anonymized supplement.
- The candidate includes the latest fetched `origin/main` ancestry. Do not create the `m6` tag or publish this draft until DOI and final inventory integration, manuscript reconciliation, and final remote review are complete.

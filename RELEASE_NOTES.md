# M6 release notes — draft for review

## Included

- Clean-machine Python 3.12 setup using pinned CPU and visualization dependencies, tested model download commands, and CPU/GPU resource requirements.
- A flat 29-file Zenodo upload package preserving root documentation and archives, placing the four `data/` files at root, and packaging complete `human-reference/` and `scripts/` trees in gzip tar files. Original inventory/checksum sidecars remain intact and upload-level manifests are distinct. Published record [`10.5281/zenodo.24887208`](https://doi.org/10.5281/zenodo.24887208) is open access under CC BY 4.0; the download utility validates the record’s actual title and null version field, remote checksums, and reconstructs the original hierarchical 60-file dataset.
- Exact saved-result, table, figure, integration, and experiment replay commands, with seeds, outputs, input prerequisites, and explicit CPU/GPU/human-decision boundaries.
- Script inventory, editable integration workflow diagram, MIT license scope, third-party/data notices, citation metadata, and team contribution records.
- Cleanup-branch result map and Table 2 exporter/CLI test, preserving their contribution history.

## Results and validation

- Table 2 exporter regenerates the selected frozen Task 7C metrics (18/20 scored; precision 77.8%, recall 87.5%, F1 82.4%, accuracy 83.3%) and same/changed-task coverage (20/20 and 0/100). The checked-in TeX source is still a technical skeleton whose RQ2 rows need author reconciliation with this presentation.
- Frozen results can be checked and public CPU figures regenerated. This is not a claim that all original experiments can be replayed from a clean public clone.
- M4 CPU command groups passed locally, including the 45-test revision/pipeline group, 37-test production/framework/regression group, and 12 Condition B binding tests. The historical pre-PR #63 rejection reproduced with exit code 2.
- Visualization dependency lock installed in a fresh Python 3.12 environment; `pip check` passed. Visualization tests: 47 passed, 4 skipped. Twenty figure records and 26 panel outputs regenerated; F07 and F12 remained input-gated.
- Dataset interface tests: 19 passed, including published DOI metadata/checksum validation, mocked download, flat-layout round-trip and corruption rejection. Zenodo API returned HTTP 200; all 29 remote MD5 values and file sizes matched the local upload (1,786,412,567 bytes). Live download reconstructed exactly 60 files (1,786,743,293 bytes) and passed all 59 original checksums, including the approved anonymized scientific supplement. Saved-result checks passed, including the 8-file fixture with zero model calls. Table 1–4 regeneration passed. All 80 publication checksums passed.
- README local links, M4/visualization `pip check`, and `git diff --check` passed. Latest fetched `origin/main` (`80eadadb87a32823f7c4771f0c17f8979b330528`) is merged into the candidate.

## Remaining boundaries

- RQ1/RQ2 fresh replay requires source-bound recordings and joins not included in the repository. RQ3/RQ4 fresh inference requires the recorded Qwen3-32B checkpoint and compatible GPU service; some stages require human review. F07/F12 figure outputs remain gated by their specified inputs.
- No complete end-to-end total runtime is claimed where evidence is incomplete. Historical measured runtimes and explicit unmeasured stages are listed in `docs/M6_REPRODUCTION.md`.
- The public dataset is available at [Zenodo record 24887208](https://zenodo.org/records/24887208). Zenodo’s record version field is absent; the local package manifests identify this dataset bundle as v1.0.0. Approved anonymized human-reference scientific artifacts are included in the 60-file inventory; the original coordinator-only reviewer return archive remains excluded.
- Publication metadata names Mhd Ryiad Almohamad Alelaioy; historical Git author metadata remains unchanged.
- Author reconciliation of the checked-in RQ2 TeX skeleton with the selected Task7C Table 2 result and approval of final manuscript/contribution prose remain pending.
- The restricted original coordinator-only reviewer return archive remains excluded; approved anonymized research derivatives are included. The archive-only sanitized candidate is updated separately; remote history is unchanged.
- The candidate includes the latest fetched `origin/main` ancestry. Do not create the `m6` tag or publish the GitHub release until final remote review and explicit approval are complete.

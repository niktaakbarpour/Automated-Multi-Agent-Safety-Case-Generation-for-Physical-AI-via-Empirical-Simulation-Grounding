# M6 release preparation

## Summary

- Adds the instructor-facing installation, data preparation, framework, experiment, table, figure, seed, hardware, runtime, and script documentation.
- Integrates the existing cleanup-branch result map and Table 2 exporter while retaining their original commits and contribution metadata.
- Keeps the M4 CPU workflow bound to the original Condition B execution commit and records the exact Task7B freeze artifact as non-executed provenance in the approval record.
- Adds the exact public v1.0.0 Zenodo inventory, checksum sidecar, package metadata, and 60-file destination map without adding the large payloads to Git.
- Corrects the publication name to Mhd Ryiad Almohamad Alelaioy while preserving historical Git authorship.
- Integrates the approved anonymized RQ1, RQ2/Task7C, RQ4, and integrated human-reference artifacts. Published dataset DOI `10.5281/zenodo.24887208` is recorded in both configs and cited separately from the software.
- Adds a storage-efficient flat 29-file Zenodo upload package: four `data/` files at root, complete `human-reference/` and `scripts/` trees in gzip tar archives, original sidecars retained, and separate upload inventory/checksum manifests. The existing preparation CLI validates downloads and reconstructs the exact hierarchical 60-file dataset.
- Documents public dataset coverage and documents public machine/numeric artifacts and approved anonymized human-reference materials; the original coordinator-only reviewer return archive remains excluded.
- Adds an editable framework diagram and clarifies that Table 2 regenerates from frozen Task7C rows while the checked-in TeX report remains a technical skeleton.

## Validation

- Python 3.12 M4 CPU workflow test groups passed locally. The 45-test revision/pipeline suite, the 37-test production/framework/regression suite, and the 12 Condition B binding tests passed. The historical pre-PR #63 rejection was reproduced with exit code 2 against its original commit.
- Fresh Python 3.12 visualization environment installed from `visualization/requirements-lock.txt`; `pip check` passed. Visualization tests: 47 passed, 4 skipped. Public saved figures and all 26 panels regenerated; the 20-record figure manifest correctly blocks F07/F12.
- Published Zenodo API verified HTTP 200, submitted/done, open access, CC BY 4.0, creator order/names, and the actual title (record version field is absent). The 29 remote files total 1,786,412,567 bytes; all 29 remote MD5 values match the local upload. Live DOI download and 60-file reconstruction are recorded in the final validation results.
- Dataset interface tests: 19 passed, including strict published metadata validation, mocked DOI download, size/hash failures, flat package round-trip, and corruption rejection. The reconstructed dataset contains exactly 60 files (1,786,743,293 bytes) and passes all 59 original checksums, including the approved anonymized supplement.
- Saved RQ result verification passed; the saved fixture verified 8 files with zero model calls. Table 1–4 regeneration passed, and the Task 7C Table 2 exporter produced the documented frozen metrics.
- Publication checksum manifest: 80/80 passed. M4 CPU and visualization environments both passed `pip check`. README/document local links and `git diff --check` passed.
- Fetched `origin/main` at `80eadadb87a32823f7c4771f0c17f8979b330528` and merged it into this candidate. The candidate retains the fuller M6 materials and team attribution.

## Reproduction boundary and pending work

- Frozen-result verification and CPU table/figure regeneration are separate from fresh experimental replay.
- Fresh RQ1/RQ2 replay needs unavailable source-bound recordings and joins. RQ3/RQ4 fresh model runs need the pinned model and authorized GPU inputs; RQ4 and framework paths can also require human approval. Figure F07/F12 remain input-gated.
- Zenodo record `https://zenodo.org/records/24887208` is published. Its `metadata.version` is null; the local package manifests retain internal package version `1.0.0`. The downloader checks this actual metadata without inventing a record version.
- The approved anonymized human-reference scientific artifacts are included in the checked-in 60-file dataset inventory, including RQ1, RQ2/Task7C, RQ4, and integrated framework materials. The original coordinator-only reviewer return archive is a distinct restricted submission and remains excluded.
- The report TeX source is not a finished manuscript. Authors need to reconcile its RQ2 table presentation with the verified Table 2 export and approve contribution/citation prose.
- The local unsanitized branch history still contains the restricted original reviewer archive. A separate archive-only sanitized trial is prepared; no remote refs were rewritten. The contents review confirms that the restricted original return is distinct from the approved anonymized supplement.
- No PR has been opened and no tag or release has been created.

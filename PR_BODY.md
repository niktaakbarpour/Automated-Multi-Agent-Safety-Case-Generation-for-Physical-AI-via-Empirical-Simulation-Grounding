# M6 release preparation

## Summary

- Adds the instructor-facing installation, data preparation, framework, experiment, table, figure, seed, hardware, runtime, and script documentation.
- Integrates the existing cleanup-branch result map and Table 2 exporter while retaining their original commits and contribution metadata.
- Keeps the M4 CPU workflow bound to the original Condition B execution commit and records the exact Task7B freeze artifact as non-executed provenance in the approval record.
- Adds the exact public v1.0.0 Zenodo inventory, checksum sidecar, package metadata, and 25-file path map without adding the large payloads to Git.
- Corrects the publication name to Mhd Ryiad Almohamad Alelaioy while preserving historical Git authorship.
- Records owner approval to publish the prepared anonymized human-reference supplement; final combined Zenodo inventory and reserved DOI integration remain pending.
- Extends the existing preparation CLI to validate the public CSV inventory, all SHA-256 layers, package size/count, map files into stable `rq1/`, `rq2/`, `rq4/`, `artifacts/`, and `metadata/` paths, and download only a published, version-matching DOI.
- Documents public dataset coverage and separates machine/numeric artifacts from the approved anonymized human-reference supplement; the original coordinator-only reviewer return archive remains excluded.
- Adds an editable framework diagram and clarifies that Table 2 regenerates from frozen Task7C rows while the checked-in TeX report remains a technical skeleton.

## Validation

- Python 3.12 M4 CPU workflow test groups passed locally. The 45-test revision/pipeline suite, the 37-test production/framework/regression suite, and the 12 Condition B binding tests passed. The historical pre-PR #63 rejection was reproduced with exit code 2 against its original commit.
- Fresh Python 3.12 visualization environment installed from `visualization/requirements-lock.txt`; `pip check` passed. Visualization tests: 47 passed, 4 skipped. Public saved figures and all 26 panels regenerated; the 20-record figure manifest correctly blocks F07/F12.
- Dataset interface tests: 15 passed, including mocked published-record download, unpublished DOI rejection, size/hash failures, and safe path mapping. The actual public candidate passed all 24 supplied checksum entries and was validated as a 25-file/1,786,335,870-byte package; a temporary symlink staging run verified all 25 configured destinations without copying payload bytes.
- Saved RQ result verification passed; the saved fixture verified 8 files with zero model calls. Table 1–4 regeneration passed, and the Task 7C Table 2 exporter produced the documented frozen metrics.
- Publication checksum manifest: 80/80 passed. M4 CPU and visualization environments both passed `pip check`. README/document local links and `git diff --check` passed.
- Fetched `origin/main` at `80eadadb87a32823f7c4771f0c17f8979b330528` and merged it into this candidate. The candidate retains the fuller M6 materials and team attribution.

## Reproduction boundary and pending work

- Frozen-result verification and CPU table/figure regeneration are separate from fresh experimental replay.
- Fresh RQ1/RQ2 replay needs unavailable source-bound recordings and joins. RQ3/RQ4 fresh model runs need the pinned model and authorized GPU inputs; RQ4 and framework paths can also require human approval. Figure F07/F12 remain input-gated.
- The dataset has not been deposited; no DOI is supplied. `data_manifests/zenodo-v1-public-package.json` intentionally remains `doi: null` / `prepared_not_published`. DOI citation and remote download become active only after the published version DOI is provided and recorded.
- The anonymized human-reference supplement is approved for publication but is not yet integrated in the checked-in dataset inventory. The original coordinator-only reviewer return archive is a distinct restricted submission and remains excluded.
- The report TeX source is not a finished manuscript. Authors need to reconcile its RQ2 table presentation with the verified Table 2 export and approve contribution/citation prose.
- The local unsanitized branch history still contains the restricted original reviewer archive. A separate archive-only sanitized trial is prepared; no remote refs were rewritten. The contents review confirms that the restricted original return is distinct from the approved anonymized supplement.
- No PR has been opened and no tag or release has been created.

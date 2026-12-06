# M6 release notes — draft, not for publication

## Included

- Instructor-oriented setup, dataset preparation, experiment/result mapping, and script documentation.
- CPU validation and saved-result/figure regeneration instructions, separated from actual experimental replay.
- Pinned model identifiers and download commands, available seed records, measured runtime evidence, and resource requirements.
- MIT license scope, third-party and data notices, citation metadata, and a local dataset validation/mapping interface.
- Portable active source-result configuration and an editable integrated-framework workflow diagram.
- A tested disposable history-rewrite plan that preserves main-tree science and genuine author/committer metadata while removing the confirmed restricted archive.

## Validation recorded

- Python 3.12 focused dataset/path test suite: 12 passed.
- Archive-only sanitized candidate: RQ1–RQ4 manuscript table replay passed; saved-result validation passed; dataset-preparation tests 12/12; visualization tests 47 passed and 4 skipped; all 20 figure records and 26 public panels regenerated with F07/F12 input-gated.
- The full M4 CPU workflow is not yet green after the history rewrite. Three Condition B binding assertions fail with `pinned_commit_unavailable` because the frozen Condition B package names the original execution commit `eaa5611e788d059f366db5de3cc62ffdb608b07a`. Updating that source binding requires an author-reviewed sanitized-commit mapping; the original commit cannot be retained without restoring the confidential archive.
- Publication checksum manifest: 80/80 entries passed.
- Clean-network setup evidence: 11.516 seconds on macOS ARM64 with Python 3.12 and an empty pip cache; `pip check` passed.
- Disposable Git mirror trial verified that the restricted archive can be removed from all reachable refs without changing other main-tree files or author/committer metadata.
- The sanitized disposable main checkout passed all 80 publication checksums.
- The sanitized M6 branch has the same tree as its local source tip; its 87 refs contain no archive-named path or archive blob, and the restricted blob is absent from the pruned object store.

## Known limits and release blockers

- The current public upstream history still contains a reviewer archive explicitly restricted to private coordinator use. The local branch deletion and disposable trial do not purge GitHub history, pull-request refs, forks, cached objects, or existing clones.
- The recovered dataset's versioned Zenodo DOI and manifest are pending. Dataset redistribution terms and the LIBERO dataset-license discrepancy need resolution.
- Complete end-to-end runtime estimates are unavailable for several controlled-data/model/human-review workflows. No total reproduction runtime is claimed.
- Some full experimental replays require controlled inputs, a compatible Qwen GPU server, and/or human approval. F07/F12 figure exports remain input-gated.

Do not create or push the `m6` tag, publish a release, or treat this draft as a readiness approval until privacy, dataset, licensing, and final validation blockers are cleared.

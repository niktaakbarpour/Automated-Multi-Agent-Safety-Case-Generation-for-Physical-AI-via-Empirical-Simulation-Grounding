## Summary

- Adds the instructor-facing README, result map, full script inventory, and an editable workflow diagram for the actual integration framework.
- Adds a focused, tested Git history sanitization plan and records the current-tree email-pattern review.
- Documents pinned model revisions, download commands, recorded seeds, run commands, hardware, measured runtimes, and explicit limits where a complete replay/runtime cannot be substantiated.
- Adds the local dataset validation/mapping interface, MIT scope and third-party/data notices, citation metadata, and configurable source-result paths.
- Removes the restricted reviewer-return archive from this branch's current tree while preserving the original privately.

## Validation

- Python 3.12 dataset/source-path tests: 12 passed.
- On the sanitized candidate, manuscript table replay passed for RQ1–RQ4; saved-result validators passed; visualization tests reported 47 passed and 4 skipped; 20 figure records and 26 public panels regenerated, with F07/F12 correctly blocked.
- The M4 CPU workflow did not fully pass on rewritten history: its Condition B binding suite reports two errors and one failure because the frozen package still pins pre-rewrite commit `eaa5611e788d059f366db5de3cc62ffdb608b07a`. The old commit cannot be retained without restoring its confidential tree. The existing source-binding record needs an author-reviewed sanitized-commit mapping before this workflow can pass.
- Current publication checksum manifest: 80/80 passed.
- README/document links and `git diff --check` passed.
- A disposable mirror rewrite removed the archive blob from all 87 mirrored refs; main-tree files, commit count, and author/committer metadata were preserved except for the removed archive. The sanitized checkout passed 80/80 publication checksums.
- The archive-only sanitized candidate also preserves the current M6 branch tree byte-for-byte, passes dataset-preparation tests (12/12), saved-fixture verification (8 files, zero model calls), and `integration/replay_m4_tables.py` (all RQ tables pass).

## Release/privacy status

This branch is not by itself a history purge. The currently public upstream repository and multiple historical refs still contain the restricted archive. Do not interpret the branch deletion or disposable trial as public-release clearance. The archive requires owner-approved history remediation, and GitHub's PR refs, forks, and cached objects require separate handling. The branch also does not include the pending Zenodo DOI/manifest integration or a complete end-to-end runtime estimate for all experiments.

This PR body is prepared for review only. Do not merge or use it as approval to rewrite or publish history.

# M6 release preparation

## Summary

- Adds the instructor-facing installation, data preparation, framework, experiment, table, figure, seed, hardware, runtime, and script documentation.
- Integrates the existing cleanup-branch result map and Table 2 exporter while retaining their original commits and contribution metadata.
- Keeps the M4 CPU workflow bound to the original Condition B execution commit and records the exact Task7B freeze artifact as non-executed provenance in the approval record.
- Prepares the existing local dataset manifest interface for later Zenodo integration; no dataset archive or DOI is included.
- Adds an editable framework diagram and clarifies that Table 2 regenerates from frozen Task7C rows while the checked-in TeX report remains a technical skeleton.

## Validation

- Python 3.12 M4 CPU workflow test groups passed locally. The 45-test revision/pipeline suite, the 37-test production/framework/regression suite, and the 12 Condition B binding tests passed. The historical pre-PR #63 rejection was reproduced with exit code 2 against its original commit.
- Fresh Python 3.12 visualization environment installed from `visualization/requirements-lock.txt`; `pip check` passed. Visualization tests: 47 passed, 4 skipped. Public saved figures and all 26 panels regenerated; the 20-record figure manifest correctly blocks F07/F12.
- Dataset preparation tests: 9 passed. Saved RQ result verification passed; the saved fixture verified 8 files with zero model calls. Table 1–4 regeneration passed, and the Task 7C Table 2 exporter produced the documented frozen metrics.
- Publication checksum manifest: 80/80 passed. M4 CPU and visualization environments both passed `pip check`. README/document local links and `git diff --check` passed.
- Fetched `origin/main` at `80eadadb87a32823f7c4771f0c17f8979b330528` and merged it into this candidate. The candidate retains the fuller M6 materials and team attribution.

## Reproduction boundary and pending work

- Frozen-result verification and CPU table/figure regeneration are separate from fresh experimental replay.
- Fresh RQ1/RQ2 replay needs unavailable source-bound recordings and joins. RQ3/RQ4 fresh model runs need the pinned model and authorized GPU inputs; RQ4 and framework paths can also require human approval. Figure F07/F12 remain input-gated.
- The Zenodo DOI and authoritative dataset manifest are pending from the separate recovery effort. The existing preparation command can validate and map that package when supplied.
- The report TeX source is not a finished manuscript. Authors need to reconcile its RQ2 table presentation with the verified Table 2 export and approve contribution/citation prose.
- Repository history was not rewritten. The previously documented restricted reviewer archive remains reachable in historical Git objects; this branch does not remove it.
- No PR has been opened and no tag or release has been created. Repository history remains unchanged; the previously documented reviewer archive is still present in historical objects.

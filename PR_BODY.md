# M6 release preparation

## Summary

- Adds the instructor-facing installation, data preparation, framework, experiment, table, figure, seed, hardware, runtime, and script documentation.
- Integrates the existing cleanup-branch result map and Table 2 exporter while retaining their original commits and contribution metadata.
- Keeps the M4 CPU workflow bound to the original Condition B execution commit and records the exact Task7B freeze artifact as non-executed provenance in the approval record.
- Prepares the existing local dataset manifest interface for later Zenodo integration; no dataset archive or DOI is included.
- Adds an editable framework diagram and clarifies that Table 2 regenerates from frozen Task7C rows while the checked-in TeX report remains a technical skeleton.

## Validation

- Python 3.12 M4 CPU CI commands: results to be recorded after the final-candidate run.
- Visualization CPU workflow: results to be recorded after the final-candidate run.
- Dataset preparation tests, saved-result validators, Table 2 and manuscript table regeneration, and the 80-entry publication checksum manifest: results to be recorded after the final-candidate run.
- `git diff --check`, README links/commands, and `pip check`: results to be recorded after the final-candidate run.

## Reproduction boundary and pending work

- Frozen-result verification and CPU table/figure regeneration are separate from fresh experimental replay.
- Fresh RQ1/RQ2 replay needs unavailable source-bound recordings and joins. RQ3/RQ4 fresh model runs need the pinned model and authorized GPU inputs; RQ4 and framework paths can also require human approval. Figure F07/F12 remain input-gated.
- The Zenodo DOI and authoritative dataset manifest are pending from the separate recovery effort. The existing preparation command can validate and map that package when supplied.
- The report TeX source is not a finished manuscript. Authors need to reconcile its RQ2 table presentation with the verified Table 2 export and approve contribution/citation prose.
- Repository history was not rewritten. The previously documented restricted reviewer archive remains reachable in historical Git objects; this branch does not remove it.
- Remote fetch was unavailable during preparation, so this candidate is reconciled only against the locally known `origin/main` and release branch refs. No PR has been opened and no tag or release has been created.

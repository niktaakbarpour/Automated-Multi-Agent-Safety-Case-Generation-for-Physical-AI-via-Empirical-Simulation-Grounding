# M6 release notes

The current public dataset version is [Zenodo DOI 10.5281/zenodo.25212734](https://doi.org/10.5281/zenodo.25212734). It retains all 29 files from the [original M4 version](https://doi.org/10.5281/zenodo.24887208) and adds `M6-Zenodo-Reproducibility-Supplement.zip`. See [download and checksum instructions](DATA_LICENSE.md#download-and-verify-the-m6-supplement).

## Included

- Instructor-facing installation and reproduction documentation for the framework, RQ1–RQ4, integration, manuscript tables and figures, scripts, seeds, hardware, and runtime boundaries.
- Dataset preparation configuration for the original [M4 Zenodo version](https://doi.org/10.5281/zenodo.24887208). Its 29 upload files reconstruct the 60-file hierarchical dataset; public-download validation checks all 59 original checksums.
- Approved anonymized scientific supplements and frozen results, with provenance, inventory, checksum manifests, licensing notices, and citation metadata.
- The archive-only history cleanup for the original restricted coordinator-only reviewer ZIP. Approved scientific derivatives, project contributions, and original author attribution are preserved.
- The cleanup-branch result map and Table 2 exporter/CLI test.

## Validation

- M4 CPU and visualization CPU reproduction workflows passed on the candidate tree. The post-merge visualization CPU workflow passed; the post-merge M4 CPU run is being monitored.
- Focused dataset tests: 19 passed. The live published dataset download reconstructed exactly 60 files totaling 1,786,743,293 bytes and passed all 59 original SHA-256 entries.
- Earlier M4 CPU validation included the revision/pipeline, production/framework/regression, and Condition B binding checks. The historical pre-PR #63 rejection was reproduced with exit code 2.
- Visualization validation regenerated public figures and panels; F07 and F12 remain gated on their documented inputs. All 80 publication checksums passed in prior final validation.

## Results and reproducibility limits

- The Table 2 exporter reproduces the selected frozen Task 7C metrics: 18/20 scored; precision 77.8%, recall 87.5%, F1 82.4%, accuracy 83.3%; same-task and changed-task coverage 20/20 and 0/100. The checked-in TeX remains a technical skeleton whose RQ2 rows need author reconciliation with the verified export.
- Public saved-result verification and figure/table regeneration do not imply complete fresh experimental replay. RQ1/RQ2 fresh replay needs source-bound recordings and joins not included here. RQ3/RQ4 and some integration stages require model checkpoints, compatible GPU resources, authorized inputs, or human decisions.
- The original M4 Zenodo record is open under CC BY 4.0; its version field is absent. The local package manifests retain internal package version 1.0.0. The MIT license applies to original software and does not replace upstream data/model/asset terms.
- Publication authors: Nikta Akbarpour, Alex Hashemi, and Mhd Ryiad Almohamad Alelaioy, York University. Historical Git authorship is unchanged.

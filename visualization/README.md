# Reproducible research figures

Frozen saved-results source commit: `14d10980ddeef236b689370b33b0d53f4a9844f2`. Generated provenance also records the visualization checkout commit and hashes of the exact generation code. This package reads published saved-result artifacts. It does not run inference, simulations, retrieval experiments, or human review.

## Install and reproduce

Use Python 3.11 or 3.12.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r visualization/requirements.txt
python -m visualization.validate_data --repo-root /path/to/clean/repository
python -m visualization.generate_all --repo-root /path/to/clean/repository --output-dir figures/generated
SAFETY_REPO_ROOT=/path/to/clean/repository python -m pytest visualization/tests
```

Select a figure using `--figure F05`. Outputs are PDF, editable SVG, 600-DPI PNG, plotted-data JSON, and source-hash provenance. See `configurations/figures.json` for IDs. `requirements-lock.txt` records the tested dependency environment.

### Independent caption-free Overleaf panels

The independent-panel entry point preserves the original combined-figure command above:

```sh
SUBFIGURE_OUT="$(mktemp -d)"
python -m visualization.generate_subfigures --repo-root . --output-dir "$SUBFIGURE_OUT"
```

The output path must be new or empty. The public run produces 15 unrestricted split panels and 11 intact figures (26 filesets); all four F12 panels are explicitly blocked with no image files, and F07 remains blocked. A complete authorized run can produce 19 split panels plus 11 intact figures (30 filesets) by adding `--rq4-detail-root /path/to/authorized/rq4/detail`. That directory is read only and must contain source-bound RQ4 details. The renderer verifies the authoritative frozen response-bundle digest, exact evaluated output identity, archived response/result binding, and finalized judgment before rendering F12. Do not commit or share authorized-input outputs.

`configurations/subfigures.json` is the panel inventory: it identifies each panel, its parent figure, filename stem, scientific source artifacts, and restricted-input requirements. Generation provenance separates frozen source commit `14d10980ddeef236b689370b33b0d53f4a9844f2` from the current visualization implementation commit and records the exporter and renderer hashes. Split heatmaps each carry a complete color bar; related heatmaps use the same normalization and physical dimensions.

F07 is not rendered by the independent-panel package until authorized source-bound trajectories and approved labels are recovered. Required inputs are described in `data/README.md` and `data/controlled_fall_schema.csv`, `data/controlled_fall_labels_schema.csv`, and the source-binding schemas. The combined renderer remains available through `python -m visualization.generate_all` with its F07 input options.

F07 requires separately authorized, source-bound trajectories and approved labels matching the CSV schemas in `data/`; supply `--trajectory-csv`, `--approved-labels-csv`, `--source-manifest`, and independently obtained `--source-manifest-sha256`. The manifest binds approved labels, source observations, frame identities, designated object, matched initialization group, and recording digests. Missing inputs yield an explicit blocked record. F12 requires a separately authorized local RQ4 detail-artifact directory via `--rq4-detail-root`; actual local Qwen result artifacts are not bundled. The generator verifies the frozen response-bundle digest, exact archived output identity, reply and result checksums, revision-request binding, applied statement, and finalized judgment. Neither figure runs if those inputs are absent.

The F12 source-binding integration test is explicitly reported as skipped unless `RQ4_DETAIL_ROOT` points to the separately authorized local artifacts; with that environment variable, the test checks the actual bindings. Synthetic fixtures test validation failures only and are never used to render empirical figures.

The permitted plotting data are derived public values. RQ3 references are development-authored, not independently human validated. RQ4 judgments are consensus judgments grouped within three planted defects. RQ2 classification is retrospective development evaluation; transfer results measure coverage, not accuracy.

## Final targeted figure corrections

F01 draws directed inter-layer dependencies and the approved revision loop; conditional Checker-assessment routes remain distinct from admitted evidence. F02 labels human approval, rejection, and deferral separately. GSN Strategy nodes use a four-vertex parallelogram geometry, covered by a geometry test. The individual review generator fits each complete preview to one US Letter page while preserving aspect ratio; the F07 blocked page is text-only. The delivery bundle includes the visual-design audit and automated-test record alongside this source package.

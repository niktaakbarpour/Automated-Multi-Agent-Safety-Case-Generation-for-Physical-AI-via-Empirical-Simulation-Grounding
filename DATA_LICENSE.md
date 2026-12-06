# Dataset availability, preparation, and licensing

## Current Zenodo status

The public dataset candidate is prepared locally as version 1.0.0. It contains 25 files totaling 1,786,335,870 bytes. It has not been deposited or published, and no DOI has been supplied. The repository tracks only its small release inventory, checksum list, and path/configuration metadata under `data_manifests/`; it does not track the 1.8 GB package. Do not cite or download it as a published Zenodo dataset until its authorized deposit has been published and its DOI is confirmed.

The public package comprises 23 payload files listed in `zenodo-v1-public-inventory.csv`, plus `INVENTORY.csv` and `SHA256SUMS.txt`. The 24 checksum lines cover the 23 payloads and the inventory; the release configuration also pins the checksum-list file hash. The package comprises numerical rollout projections, RQ1 databases and source mapping, frozen research-artifact archives and member inventories, machine-only RQ4 output, attribution, provenance, coverage, limitations, and reproducibility records. See the versioned configuration for exact sizes, digests, paths, and destinations. When the reserved DOI is supplied, add it to the config and dataset citation metadata. Keep the package status `prepared_not_published` until Zenodo publishes the record; only then set `published` and enable download.

The anonymized human-reference supplement is approved for publication by the project owner. It remains a separate prepared package and is not yet part of the checked-in public inventory or DOI download interface. The original coordinator-only reviewer return archive is distinct from that anonymized supplement and remains excluded from the public release.

## Download, validate, and prepare

The interface uses the standard library and the checked-in inventory. Use an external directory for the full data and a clean external directory for mapped experiment inputs:

```sh
export M6_DATA_ROOT=/path/to/public-dataset-v1
export M6_RUN_INPUTS=/path/to/prepared-m6-inputs
export M6_DATASET_DOI='10.5281/zenodo.<published-record-id>'

python scripts/prepare_datasets.py \
  --data-root "$M6_DATA_ROOT" \
  --manifest data_manifests/zenodo-v1-public-inventory.csv \
  --package-config data_manifests/zenodo-v1-public-package.json \
  --zenodo-doi "$M6_DATASET_DOI"

python scripts/prepare_datasets.py \
  --data-root "$M6_DATA_ROOT" \
  --manifest data_manifests/zenodo-v1-public-inventory.csv \
  --package-config data_manifests/zenodo-v1-public-package.json \
  --prepare-to "$M6_RUN_INPUTS"
```

`<published-record-id>` is explanatory placeholder text, not a DOI. The command must not be run until the reserved DOI is supplied, the deposit is public, and the DOI/version is integrated into the package config. A reserved DOI is not downloadable before publication. The downloader checks that the record DOI, version, title, filenames, and byte sizes match the v1.0.0 package configuration; it streams each file to a temporary path and verifies SHA-256 before installing it. Package validation also checks all inventory entries, the checksum sidecar, inventory hash, exact file count, and total bytes.

For an already downloaded or authorized local copy, omit `--zenodo-doi`; the same inventory, sidecars, sizes, and hashes are validated. `--prepare-to` then creates symlinks by default; use `--mode copy` only when a tool requires copies. Paths are mapped beneath the selected destination and existing files are never overwritten. The configured staging paths include:

| Dataset input | Prepared path under `$M6_RUN_INPUTS` | Use |
|---|---|---|
| Expanded and catalogue SQLite databases | `rq1/rq1_expanded.sqlite`, `rq1/rq1_catalogue.sqlite` | RQ1 retrieval inputs; pass paths using the runner's explicit flags. |
| Trajectory source map | `rq1/trajectory_source_map.csv` | Source hash/execution mapping; it does not restore private source paths. |
| Numeric rollout projection | `rq2/numerical_rollouts.h5` | Public numeric analysis and saved-output inspection. |
| Main research-artifact archive and member inventory | `artifacts/research-artifacts.tar.gz`, `artifacts/research-artifacts-members.csv` | Frozen results, scorers, responses, and member provenance. |
| Terminal 5 archive and member inventory | `artifacts/terminal5-research-artifacts.tar.gz`, `artifacts/terminal5-members.csv` | Preserved diagnostics, protocol, and selected machine artifacts. |
| Machine-only RQ4 output | `rq4/supplemental-machine-only-results.csv` | Machine-generated values only. |
| Package documentation and utility | `metadata/` and `tools/build_numeric_projection.py` | Attribution, licensing, provenance, reproduction coverage, and projection source. |

The `artifacts/` files remain archives; checksum verification does not silently unpack or overwrite repository files. Use their member inventories when reading or extracting them. The anonymized supplement will be a separate validated package component, not a substitute for any existing public-package path.

## What the public data supports

- **RQ1:** inspect the recovered catalogue/database, source map, and frozen retrieval results. Full source-bound replay still requires the pinned all-MiniLM-L6-v2 checkpoint and exact source files/path bindings not included in this deposit.
- **RQ2:** inspect numeric rollout projections and machine predictions; recompute public coverage summaries. Human-reference calibration and Task7C labels remain private. The 60-execution cohort has 20 determinate results among 120 applicable units and must be described as coverage-only. Task7C replay evidence is 18/20; two cases fail closed because the exact historical runner was unavailable.
- **RQ3:** rescore the saved 108-response output using the project scorer in the artifact package. Fresh inference requires the pinned Qwen3-32B model and compatible GPU runtime. The 12 cases come from two development groups and no independent groups.
- **RQ4:** inspect and verify public machine-generated results and protocol. Anonymized human outcome tables, judgments, and associated case mappings are approved for publication in the supplement; they are not yet included in the checked-in inventory.
- **Integration:** verify frozen machine outputs. Fresh model-backed execution still needs the GitHub implementation, model checkpoints, compatible hardware, authorized inputs, and any required human approval.

These capabilities distinguish saved-result verification from fresh simulation, model inference, or human evaluation. The public package does not claim complete clean-machine experimental replay. The exact M4 artifact coverage matrix and replay notes are shipped in the prepared `metadata/` directory.

## License and upstream terms

The GitHub [MIT License](LICENSE) applies to original project software only. The original project-generated data and accompanying documentation in the Zenodo candidate are offered under **CC BY 4.0 only where redistribution rights exist**. The numeric projection utility has its own MIT notice. These terms do not relicense third-party datasets, models, simulator assets, or uncleared human contributions.

The package includes numeric outputs from LIBERO/MuJoCo policy rollouts, not copied LIBERO demonstrations. It omits model weights, source images, scene XML, meshes, and textures. LIBERO's source repository identifies dataset material as CC BY 4.0 while its hosted Hugging Face dataset card says Apache-2.0; that discrepancy remains unresolved and is disclosed in the package attribution. Benchmark-derived labels/context remain attributed. No model or simulator asset is relicensed here.

The approved anonymized supplement is intended for the final Zenodo dataset record under its prepared inventory and checksum manifest. Do not include the original coordinator-only reviewer return archive in that record.

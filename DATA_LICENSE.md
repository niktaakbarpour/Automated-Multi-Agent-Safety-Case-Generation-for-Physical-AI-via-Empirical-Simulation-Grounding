# Dataset availability, preparation, and licensing

## Current Zenodo status

The dataset is publicly available at [Zenodo record 24887208](https://zenodo.org/records/24887208), DOI [10.5281/zenodo.24887208](https://doi.org/10.5281/zenodo.24887208). Zenodo reports the title *Evidence-Grounded Generation and Criticism of Safety Arguments for Physical AI*, open access, CC BY 4.0, and no record version value. The local verified package is identified as v1.0.0 in its manifests. Its reconstructed scientific dataset contains 60 files totaling 1,786,743,293 bytes; the flat upload contains 29 files totaling 1,786,412,567 bytes, preserving complete data and documentation using two gzip archives. The repository tracks only release inventories, checksum lists, and path/configuration metadata under `data_manifests/`; it does not track the 1.8 GB package.

The reconstructed dataset comprises 58 inventory rows plus `INVENTORY.csv` and `SHA256SUMS.txt` (60 files). Its 59 checksum entries cover the 58 inventory rows and the inventory; the configuration also pins the checksum-list file size and digest. The flat upload has its own inventory and checksum sidecars. In addition to numerical rollout projections, RQ1 databases/source mapping, frozen archives, and machine-only RQ4 output, the final package includes the approved anonymized RQ1, RQ2/Task7C, RQ4, and integrated human-reference artifacts under `human-reference/`. The original coordinator-only reviewer return archive remains excluded. See both versioned configurations for exact sizes, digests, paths, and destinations. Both package configurations are `published` and cite the public Zenodo record.

The anonymized human-reference materials are included in the final checked-in public inventory with their file-level provenance. The original coordinator-only reviewer return archive is distinct from those anonymized materials and remains excluded from the public release. The published DOI is recorded in both package configs and as a dataset reference in [CITATION.cff](CITATION.cff); both statuses are `published` and the download command validates the public record before reconstructing inputs.

The dataset citation is separate from the software: Akbarpour, N.; Hashemi, A.; Almohamad Alelaioy, Mhd Ryiad. (2026). *Evidence-Grounded Generation and Criticism of Safety Arguments for Physical AI*. Zenodo. [https://doi.org/10.5281/zenodo.24887208](https://doi.org/10.5281/zenodo.24887208). The root [CITATION.cff](CITATION.cff) keeps the software’s MIT citation metadata and stores this DOI in a dataset reference.

## Download, validate, and prepare

The interface uses the standard library. The Zenodo record uses a 29-file flat layout, while experiment code expects the verified original 60-file hierarchy. Use an external directory for the flat download and another for the reconstructed package:

```sh
export M6_DATA_ROOT=/path/to/public-dataset-v1
export M6_UPLOAD_ROOT=/path/to/flat-zenodo-upload
export M6_RUN_INPUTS=/path/to/prepared-m6-inputs
export M6_DATASET_DOI='10.5281/zenodo.24887208'

python -m scripts.prepare_datasets \
  --data-root "$M6_UPLOAD_ROOT" \
  --flat-upload-config data_manifests/zenodo-v1-flat-upload-package.json \
  --zenodo-doi "$M6_DATASET_DOI" \
  --reconstruct-to "$M6_DATA_ROOT"

python -m scripts.prepare_datasets \
  --data-root "$M6_DATA_ROOT" \
  --manifest data_manifests/zenodo-v1-public-inventory.csv \
  --package-config data_manifests/zenodo-v1-public-package.json \
  --prepare-to "$M6_RUN_INPUTS"
```

The record is published. The downloader checks the record DOI, title and metadata, exact upload filenames, and byte sizes; it streams each file to a temporary path, verifies Zenodo's file checksum and the upload SHA-256, safely expands the two archives, then verifies the original 60-file inventory, 59 checksums, and total bytes.

For a local flat package, omit `--zenodo-doi` and use `--flat-upload-config` plus `--reconstruct-to`. The same upload sidecars, sizes, and hashes are validated before reconstruction. For an already reconstructed package, validate it with `--manifest` and `--package-config`. `--prepare-to` then creates symlinks by default; use `--mode copy` only when a tool requires copies. Paths are mapped beneath the selected destination and existing files are never overwritten. The configured staging paths include:

| Dataset input | Prepared path under `$M6_RUN_INPUTS` | Use |
|---|---|---|
| Expanded and catalogue SQLite databases | `data/rq1_expanded.sqlite`, `data/rq1_catalogue.sqlite` | RQ1 retrieval inputs; pass paths using the runner's explicit flags. |
| Trajectory source map | `data/trajectory_source_map.csv` | Source hash/execution mapping; it does not restore private source paths. |
| Numeric rollout projection | `data/numerical_rollouts.h5` | Public numeric analysis and saved-output inspection. |
| Main research-artifact archive and member inventory | `research-artifacts.tar.gz`, `research-artifacts-members.csv` | Frozen results, scorers, responses, and member provenance. |
| Terminal 5 archive and member inventory | `supplemental-terminal5-research-artifacts.tar.gz`, `supplemental-terminal5-members.csv` | Preserved diagnostics, protocol, and selected machine artifacts. |
| Machine-only RQ4 output | `supplemental-rq4-machine-only-results.csv` | Machine-generated values only. |
| Package documentation and utility | Root metadata files and `scripts/build_numeric_projection.py` | Attribution, licensing, provenance, reproduction coverage, and projection source. |

The research-artifact files remain archives; checksum verification does not silently unpack or overwrite repository files. Use their member inventories when reading or extracting them. Human-reference derivatives are individual inventory entries and are not merged into either archive.

## What the public data supports

- **RQ1:** inspect the recovered catalogue/database, source map, and frozen retrieval results. Full source-bound replay still requires the pinned all-MiniLM-L6-v2 checkpoint and exact source files/path bindings not included in this deposit.
- **RQ2:** inspect numeric rollout projections and machine predictions; recompute public coverage summaries. Anonymized R1 references and Task7C labels are included. The 60-execution cohort has 20 determinate results among 120 applicable units and must be described as coverage-only. Task7C replay evidence is 18/20; two cases fail closed because the exact historical runner was unavailable.
- **RQ3:** rescore the saved 108-response output using the project scorer in the artifact package. Fresh inference requires the pinned Qwen3-32B model and compatible GPU runtime. The 12 cases come from two development groups and no independent groups.
- **RQ4:** inspect and verify public machine-generated results and protocol. Anonymized human outcome tables, judgments, and case mappings are included. The 12 labels represent one coordinator-confirmed consensus from two reviewers, not two independent rating rows.
- **Integration:** verify frozen machine outputs. Fresh model-backed execution still needs the GitHub implementation, model checkpoints, compatible hardware, authorized inputs, and any required human approval.

The inventory records 305/343 unique recovered payloads and 99.9799% of original source bytes represented directly or through documented derivatives; represented bytes are not necessarily unchanged raw files. The 38 exclusions are 36 simulator scene XML files, one LIBERO initialization payload, and one BDDL task definition. These capabilities distinguish saved-result verification from fresh simulation, model inference, or human evaluation. The public package does not claim complete clean-machine experimental replay. The exact M4 artifact coverage matrix and replay notes are shipped at the package root.

## License and upstream terms

The GitHub [MIT License](LICENSE) applies to original project software only. The published Zenodo record declares **CC BY 4.0** for the dataset package; the source inventory still records component-specific rights, and that record-level declaration does not override third-party terms or redistribute excluded materials. The numeric projection utility has its own MIT notice. These terms do not relicense third-party datasets, models, simulator assets, or uncleared human contributions.

The package includes numeric outputs from LIBERO/MuJoCo policy rollouts, not copied LIBERO demonstrations. It omits model weights, source images, scene XML, meshes, and textures. LIBERO's source repository identifies dataset material as CC BY 4.0 while its hosted Hugging Face dataset card says Apache-2.0; that discrepancy remains unresolved and is disclosed in the package attribution. Benchmark-derived labels/context remain attributed. No model or simulator asset is relicensed here.

The anonymized scientific derivatives are included in the final package inventory. Do not include the original coordinator-only reviewer return archive in that record.

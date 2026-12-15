# Dataset availability, preparation, and licensing

## Current Zenodo status

The current public dataset version is [Zenodo DOI 10.5281/zenodo.25212734](https://doi.org/10.5281/zenodo.25212734). It retains all 29 files from the [original M4 version](https://doi.org/10.5281/zenodo.24887208) and adds `M6-Zenodo-Reproducibility-Supplement.zip`. The current record is open under CC BY 4.0. The supplement includes controlled-fall numerical trajectories for 20 historical and 20 compatible-environment regenerated recordings, frozen Checker predictions and run provenance, the RQ1 E5 diagnostic, RQ2 development calibration metrics, and anonymized retrospective Task 7C counts and analysis code. Full HDF5 recordings, rendered images, private response traces, and confidential source bindings remain outside the release.

Retrospective Task 7C measures Critic sensitivity to archived Checker predictions in seven selected executions with true-positive predictions and a shared fall interval. Zero Checker assessments were independently admitted, and the original H2 remains unvalidated.

The M4 package is identified as v1.0.0 in its manifests. Its reconstructed scientific dataset contains 60 files totaling 1,786,743,293 bytes; the flat upload contains 29 files totaling 1,786,412,567 bytes, preserving complete data and documentation using two gzip archives. The repository tracks only release inventories, checksum lists, and path/configuration metadata under `data_manifests/`; it does not track the 1.8 GB package.

The reconstructed dataset comprises 58 inventory rows plus `INVENTORY.csv` and `SHA256SUMS.txt` (60 files). Its 59 checksum entries cover the 58 inventory rows and the inventory; the configuration also pins the checksum-list file size and digest. The flat upload has its own inventory and checksum sidecars. In addition to numerical rollout projections, RQ1 databases/source mapping, frozen archives, and machine-only RQ4 output, the final package includes the approved anonymized RQ1, RQ2/Task7C, RQ4, and integrated human-reference artifacts under `human-reference/`. The original coordinator-only reviewer return archive remains excluded. See both versioned configurations for exact sizes, digests, paths, and destinations. Both package configurations are `published` and pin the original M4 DOI for exact reconstruction.

The anonymized human-reference materials are included in the final checked-in public inventory with their file-level provenance. The original coordinator-only reviewer return archive is distinct from those anonymized materials and remains excluded from the public release. The published DOI is recorded in both package configs and as a dataset reference in [CITATION.cff](CITATION.cff); both statuses are `published` and the download command validates the public record before reconstructing inputs.

The dataset citation is separate from the software: Akbarpour, N.; Hashemi, A.; Almohamad Alelaioy, Mhd Ryiad. (2026). *Evidence-Grounded Generation and Criticism of Safety Arguments for Physical AI*. Zenodo. [Zenodo DOI 10.5281/zenodo.25212734](https://doi.org/10.5281/zenodo.25212734). The root [CITATION.cff](CITATION.cff) keeps the software’s MIT citation metadata and stores this DOI in a dataset reference.

## Download, validate, and prepare

### Download and verify the M6 supplement

Download [`M6-Zenodo-Reproducibility-Supplement.zip`](https://zenodo.org/records/25212734/files/M6-Zenodo-Reproducibility-Supplement.zip?download=1) from [Zenodo DOI 10.5281/zenodo.25212734](https://doi.org/10.5281/zenodo.25212734). Verify the ZIP's SHA-256 before extracting it.

```sh
printf '%s\n' '304b8f5b239eea42d389722519e723f686efc02107be4bacbfa050ef8be6acf8  M6-Zenodo-Reproducibility-Supplement.zip' | shasum -a 256 -c -
unzip M6-Zenodo-Reproducibility-Supplement.zip -d m6-supplement
(cd m6-supplement && shasum -a 256 -c SHA256SUMS.txt)
(cd m6-supplement/controlled-fall && shasum -a 256 -c SHA256SUMS.txt)
(cd m6-supplement/task7c-retrospective && shasum -a 256 -c SHA256SUMS.txt)
python3 m6-supplement/task7c-retrospective/reproduce.py
```

Cite and download the M6 supplement using DOI `10.5281/zenodo.25212734`. In the automated reconstruction command below, `--zenodo-doi` takes the historical M4 DOI `10.5281/zenodo.24887208` because the downloader validates exactly 29 files. To reconstruct M4 from the current record, download its 29 M4 files into the flat input directory, keep the M6 ZIP elsewhere, and use the local reconstruction command without `--zenodo-doi`.

### Download and reconstruct the M4 baseline

The standard-library downloader validates the original 29-file flat package and reconstructs the 60-file hierarchy. Use separate directories for the flat package and the reconstructed package.

```sh
export M6_DATA_ROOT=/path/to/public-dataset-v1
export M6_UPLOAD_ROOT=/path/to/flat-zenodo-upload
export M6_RUN_INPUTS=/path/to/prepared-m6-inputs
export M4_DATASET_DOI='10.5281/zenodo.24887208'

python -m scripts.prepare_datasets \
  --data-root "$M6_UPLOAD_ROOT" \
  --flat-upload-config data_manifests/zenodo-v1-flat-upload-package.json \
  --zenodo-doi "$M4_DATASET_DOI" \
  --reconstruct-to "$M6_DATA_ROOT"

python -m scripts.prepare_datasets \
  --data-root "$M6_DATA_ROOT" \
  --manifest data_manifests/zenodo-v1-public-inventory.csv \
  --package-config data_manifests/zenodo-v1-public-package.json \
  --prepare-to "$M6_RUN_INPUTS"
```

The M4 downloader checks the record DOI, title and metadata, exact upload filenames, and byte sizes; it streams each file to a temporary path, verifies Zenodo's file checksum and the upload SHA-256, safely expands the two archives, then verifies the original 60-file inventory, 59 checksums, and total bytes.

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

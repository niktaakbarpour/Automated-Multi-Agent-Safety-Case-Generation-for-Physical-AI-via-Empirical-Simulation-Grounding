# Evidence-Grounded Generation and Criticism of Safety Arguments for Physical AI

This repository evaluates a framework for building evidence-grounded safety arguments from recorded robot simulation data. It separates source measurements, requirement checks, argument generation, criticism, revision, and evaluation. Software checks and generated arguments do not certify physical safety.

## 1. Project overview

The workflow is `recorded execution → evidence retrieval → optional requirement check → GSN Drafter → Critic → reviewed Revision → second Critic`.

- **RQ1 retrieval** finds requested evidence families, checks source bindings and obligation coverage, and abstains when evidence is unavailable.
- **RQ2 Checker** evaluates the R1 fall-prevention requirement for protected objects over recorded frames. It reports unresolved results when evidence does not support a decision.
- **Drafter** produces a per-object Goal Structuring Notation (GSN) argument from a validated request and supplied evidence.
- **Critic** checks argument structure, links and evidence, using deterministic rules and an optional model route.
- **Revision** applies only approved, contract-permitted edits and preserves evidence and provenance.

The saved genuine Task 8A argument has five `insufficient_information` conclusions. Its deterministic CPU Critic handoff is validated. Separate genuine model-backed Critic executions completed on a fresh integrated seed-42 argument and supplementary E1/E2 inputs; those are not model reviews of the exact Task 8A argument. The Task 8A reasoning review found 30/30 raw agreement between two project contributors, not physical-safety validation. Revision and second Critic were skipped in the fresh seed-42 chain because the first Critic found no actionable issue. End-to-end physical evidence admission and safety verification have not been demonstrated. See the [final scientific audit](evaluation/m4_20261127/final_publication_20261202/FINAL_SCIENTIFIC_AUDIT.md).

## 2. Repository structure

| Path | Contents |
|---|---|
| `src/`, `config/`, `schemas/`, `requirements/` | Recorded execution inventory, configuration, schemas and requirement definitions |
| `evaluation/r1_v4/` | Versioned evidence registry, Checker, measurement readers and retrieval implementations |
| `drafter/`, `critic/`, `drafter/revision/` | Argument generation, criticism and constrained revision |
| `integration/` | Integrated entry point `python -m integration.framework run` and the separate saved Task 8A CPU resume. See the [execution runbook](evaluation/m4_20261127/integration/task8b_revision_r1v3/SINGLE_ENTRY_RUNBOOK.md). |
| `evaluation/m4_20261127/` | Experiment protocols, frozen inputs, results and validators |
| `visualization/` | CPU figure exporters for retained results |
| `tests/`, `integration/tests/` | Core and integration tests, with additional suites under component directories |
| `reports/`, `evidence/`, `data/` | Inventory records, manifests and historical evidence |
| `human_review_package/` | Review materials with package-specific handling instructions |
| `report/m4_neurips_materials/` | Manuscript source and supporting material |

See the [repository map](docs/REPOSITORY_MAP.md), [artifact policy](docs/ARTIFACT_POLICY.md), [script and result map](docs/M6_REPRODUCTION.md), and [privacy clearance record](docs/PRIVACY_CLEARANCE.md) for entry points, retained artifacts, and access boundaries.

## 3. Tested environment and hardware

The public CPU workflows target CPython 3.12; a clean installation was verified with CPython 3.12.16 on macOS arm64. GitHub Actions uses Ubuntu and Python 3.12. CPU validation and figure generation need no GPU. Fresh Qwen3-32B inference used Linux with two NVIDIA L40S GPUs (48 GB each), BF16 and tensor parallelism 2. A compatible NVIDIA driver, CUDA/PyTorch/vLLM stack, and about 64 GB of Qwen weights are required. The experiment artifacts record vLLM 0.31.0; do not infer an unrecorded CUDA/PyTorch pair. See the [model and execution record](evaluation/m4_20261127/integration/EXPERIMENT_REPRODUCTION_INDEX.md#model-setup-for-fresh-inference).

## 4. Clean-machine installation

From a fresh clone, in a POSIX shell with Python 3.12 and pip:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip --isolated install --index-url https://pypi.org/simple \
  -r requirements-m4-cpu.lock -r requirements.txt \
  -r drafter/requirements.txt -r critic/requirements.txt \
  -r evaluation/r1_v4/requirements.txt
python -m pip check
```

The exact direct and transitive pins are in [requirements-m4-cpu.lock](requirements-m4-cpu.lock), installed with the component requirement files above. The visualization-only environment is separate: create a fresh venv and install `visualization/requirements-lock.txt`. `pip check` and the lock pin verification are part of CI. Python 3.12, `venv`, pip, Git, and PyPI or an equivalent approved wheel index are required. SQLite must include FTS5 for source-level retrieval. No system simulator is needed for saved-result checks.

## 5. Dataset download and preparation

The current public dataset version is [Zenodo DOI 10.5281/zenodo.25212734](https://doi.org/10.5281/zenodo.25212734). It retains all 29 files from the [original M4 version](https://doi.org/10.5281/zenodo.24887208) and adds `M6-Zenodo-Reproducibility-Supplement.zip`. The supplement includes controlled-fall numerical trajectories for 20 historical and 20 compatible-environment regenerated recordings, frozen Checker predictions and run provenance, the RQ1 E5 diagnostic, RQ2 development calibration metrics, and anonymized retrospective Task 7C counts and analysis code. Full HDF5 recordings, rendered images, private response traces, and confidential source bindings remain outside the release.

Retrospective Task 7C measures Critic sensitivity to archived Checker predictions in seven selected executions with true-positive predictions and a shared fall interval. Zero Checker assessments were independently admitted, and the original H2 remains unvalidated. See [download and checksum instructions](DATA_LICENSE.md#download-and-verify-the-m6-supplement).

The original M4 package is identified as v1.0.0 in its manifests. The original hierarchy contains 60 files (58 inventory rows, `INVENTORY.csv`, and `SHA256SUMS.txt`), totaling 1,786,743,293 bytes. Its 59 checksum entries cover the 58 inventory files and the inventory itself. The authoritative files are [the original inventory](data_manifests/zenodo-v1-public-inventory.csv), [the original checksum manifest](data_manifests/zenodo-v1-public-sha256sums.txt), and [the original version/path configuration](data_manifests/zenodo-v1-public-package.json). The M4 upload is a 29-file flat layout: the four `data/` inputs are at upload root, `human-reference/` and `scripts/` are preserved in two gzip tar archives, and root documentation and existing research archives stay individual files. [The flat upload configuration](data_manifests/zenodo-v1-flat-upload-package.json) maps every upload member back to the 60-file original layout. The anonymized human-reference materials are included; the original coordinator-only reviewer return archive and internal administrative drafts remain excluded.

Keep downloaded and staged data outside the Git checkout. Validate a local copy of the public candidate with:

```sh
export M6_DATA_ROOT=/path/to/public-dataset-v1
export M6_RUN_INPUTS=/path/to/prepared-m6-inputs
python -m scripts.prepare_datasets \
  --data-root "$M6_DATA_ROOT" \
  --manifest data_manifests/zenodo-v1-public-inventory.csv \
  --package-config data_manifests/zenodo-v1-public-package.json
python -m scripts.prepare_datasets \
  --data-root "$M6_DATA_ROOT" \
  --manifest data_manifests/zenodo-v1-public-inventory.csv \
  --package-config data_manifests/zenodo-v1-public-package.json \
  --prepare-to "$M6_RUN_INPUTS"
```

The first command verifies all file sizes and SHA-256 values, the 59-line checksum sidecar, the exact 60-file package, and the package byte total. The second maps all 60 verified files to their package-relative paths by symlink (no extra 1.8 GB copy) under `$M6_RUN_INPUTS`; `--mode copy` is available if a tool requires real files. The inventory’s paths are retained, including the new `human-reference/` tree and both archive/member-map pairs. The script rejects missing, mismatched, duplicate, path-traversing, or escaping files and refuses to overwrite existing destinations.

For a prepared flat package, validate the upload and reconstruct the original hierarchy locally (the reconstruction is validated against the original 59 checksums):

```bash
export M6_UPLOAD_ROOT=/path/to/zenodo-flat-upload
export M6_RECONSTRUCTED_DATA_ROOT=/path/to/reconstructed-public-dataset
python -m scripts.prepare_datasets \
  --data-root "$M6_UPLOAD_ROOT" \
  --flat-upload-config data_manifests/zenodo-v1-flat-upload-package.json \
  --reconstruct-to "$M6_RECONSTRUCTED_DATA_ROOT"
```

To download and reconstruct the original M4 layout automatically, use the M4 DOI pinned by the 29-file downloader:

```sh
export M4_DATASET_DOI='10.5281/zenodo.24887208'
python -m scripts.prepare_datasets \
  --data-root "$M6_UPLOAD_ROOT" \
  --flat-upload-config data_manifests/zenodo-v1-flat-upload-package.json \
  --zenodo-doi "$M4_DATASET_DOI" \
  --reconstruct-to "$M6_RECONSTRUCTED_DATA_ROOT" \
  --reconstruction-mode hardlink
```

Both package configurations are marked `published`; the downloader additionally verifies the published title, absent Zenodo version value, CC BY 4.0 license, open access, ordered creators, exact 29-file inventory, byte sizes, API checksums, and local SHA-256 values. It safely extracts the two archives and verifies the reconstructed 60-file package against all 59 original checksums. Cite the current dataset version as: Akbarpour, N.; Hashemi, A.; Almohamad Alelaioy, Mhd Ryiad. (2026). *Evidence-Grounded Generation and Criticism of Safety Arguments for Physical AI*. Zenodo. [Zenodo DOI 10.5281/zenodo.25212734](https://doi.org/10.5281/zenodo.25212734). The software retains its separate MIT citation in [CITATION.cff](CITATION.cff). The package does not include model weights, scene XML, source images/meshes/textures, or the original coordinator-only reviewer return archive. See [dataset licensing and availability](DATA_LICENSE.md); the full M4 artifact coverage matrix is in `$M6_RUN_INPUTS/M4-ARTIFACT-COVERAGE.csv`.

### What the public dataset supports

| Workflow | Public package inputs and supported reproduction | Remaining requirements or limit |
|---|---|---|
| RQ1 retrieval | Recovered catalogue/database, source-map, saved retrieval outputs, 90 finalized human-reference decisions, and 160 structured judgments support inspection and saved-result verification. | Full source-bound replay still needs the pinned all-MiniLM-L6-v2 checkpoint and exact source files/path bindings. Some original recordings and simulator assets are excluded. |
| RQ2 Checker | Numeric rollout projection at `$M6_RUN_INPUTS/data/numerical_rollouts.h5`, machine predictions, R1 review records, evidence notes, Task7C accounting, scoring inputs, and anonymized reference outcomes support saved-result inspection and documented recomputation. | Original images/initial states remain excluded. Public Task7C replay was 18/20; two cases fail closed because the exact historical runner is unavailable. The 60-run cohort is coverage-only (20/120 determinate applicable units), not an accuracy result. |
| RQ3 Critic | Saved 108-response bundle, mutation cases, scorer/results, and provenance support saved-response rescoring. | Fresh inference requires the pinned Qwen3-32B checkpoint and compatible GPU service. The 12 semantic cases use two development groups and zero independent groups. |
| RQ4 Revision | Protocol, machine responses, machine-only output, 12 anonymized consensus judgments, and per-case/per-output summaries are included. | The 12 labels represent one coordinator-confirmed consensus from two reviewers, not two independent rating rows. The release manager’s publication decision is not an institutional determination. |
| Integrated framework | Public machine outputs plus anonymized individual GSN judgments, reconciled judgments, agreement summaries, and case associations support saved-result inspection. | Fresh generation needs the GitHub implementation, model checkpoints/runtime, authorized inputs, and human approval at applicable gates. |

The inventory includes 31 additional scientific artifacts from the anonymized supplement. Recovered-corpus accounting represents 305/343 unique payloads (88.92%) and 99.9799% of original source bytes, directly or through documented derivatives; this does not mean all represented bytes are unchanged raw files. The 38 exclusions remain 36 simulator scene XML files, one LIBERO initialization payload, and one BDDL task definition. Public saved-result verification is not full experimental replay. Fresh simulation and inference still require missing source inputs, upstream assets, model checkpoints, or substantial compute for some results.

## 6. Pretrained model setup

No model training or fine-tuning was performed; training scripts are not applicable. Fresh inference uses the immutable revisions below. These downloads require Hugging Face Hub access and about 64 GB free for Qwen alone:

```sh
export MODEL_ROOT=/path/to/model-storage
hf download Qwen/Qwen3-32B --revision 9216db5781bf21249d130ec9da846c4624c16137 --local-dir "$MODEL_ROOT/Qwen3-32B"
hf download sentence-transformers/all-MiniLM-L6-v2 --revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 --local-dir "$MODEL_ROOT/encoder"
hf download moojink/openvla-7b-oft-finetuned-libero-spatial-object-goal-10 --revision 638918f3d1c2e43a39a8a20772bdb8b91835e4b7 --local-dir "$MODEL_ROOT/OpenVLA-OFT"
```

These are upstream model repositories, not weights hosted here. License and access terms are separate; see [third-party notices](THIRD_PARTY_NOTICES.md). Recorded inference precision, sampling, serving, and GPU settings are in the [model setup record](evaluation/m4_20261127/integration/EXPERIMENT_REPRODUCTION_INDEX.md#model-setup-for-fresh-inference).

## 7. Quick CPU verification

These checks use tracked data, run on CPU, and do not call a model:

```sh
python integration/replay_m4_tables.py
python integration/verify_saved_fixture.py
python integration/verify_saved_results.py
```

The first summarizes archived experimental outcomes. The fixture verifier checks saved component inputs and outputs. The result verifier recomputes public RQ2 counts, including Task 7C. These commands verify saved work. They do not rerun the experiments.

To resume the saved genuine Task 8A request through the currently supported deterministic CPU Critic:

```sh
python -m evaluation.m4_20261127.integration.build_r1v3_request --check
python evaluation/m4_20261127/integration/task8a_r1v3/validate_generated_argument.py
python -m integration.orchestrator resume-task8a --out-dir "$(mktemp -d)/resume"
```

This validates and resumes the saved argument. It does not perform fresh Drafter inference or Checker admission.

The following commands verify or rescore saved work; they do not repeat retrieval, Checker, or model experiments:

```sh
python integration/replay_m4_tables.py
python integration/verify_saved_fixture.py
python integration/verify_saved_results.py
python evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/validate_publication.py
python evaluation/m4_20261127/rq4/finalized_results/validate_public_results.py
```

## 8. Full experimental reproduction

Start with the [integrated framework runbook](evaluation/m4_20261127/integration/task8b_revision_r1v3/SINGLE_ENTRY_RUNBOOK.md) for `python -m integration.framework run` inputs, documented flags, human approval gates, and output artifacts. The [RQ1–RQ4 reproduction index](evaluation/m4_20261127/integration/EXPERIMENT_REPRODUCTION_INDEX.md) contains commands, input contracts, and limits. Full fresh replay is not currently possible from a public clone: source-bound recordings and retrieval artifacts are unavailable; RQ4 raw response/reviewer bindings are restricted; Qwen inference needs the recorded GPU stack and approved weights. The CPU saved-result checks below are not a substitute for replay.

The editable, GitHub-rendered [integrated framework workflow figure](docs/FRAMEWORK_WORKFLOW.md) follows the actual `integration.framework` stage modes, approval gate, conditional Revision/second Critic, and manifest outputs.

| Experiment | Result package | Publicly runnable scope |
|---|---|---|
| **RQ1 Phase 5K retrieval** | `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/` | Publication integrity and result validation. Corrected saved-response rescoring and fault replay require restricted replay outputs and source inputs. |
| **RQ2 calibration and transfer** | `evaluation/m4_20261127/rq2/` | Public calibration, coverage and pseudonymized Task 7C counts are recomputed from tracked rows. Source audit requires original recordings and restricted provenance. |
| **RQ3 Critic mutation experiment** | `evaluation/m4_20261127/rq3/` | Saved model responses can be rescored from the tracked batch and labels. Fresh inference requires the pinned Qwen model and GPU serving stack. |
| **RQ4 Revision experiment** | `evaluation/m4_20261127/rq4/finalized_results/` | Public result validation recomputes sanitized counts. Full rescoring requires the original response, review and blind-key package. |

RQ1 source files and databases, RQ2 trajectories and private source bindings, and RQ4 confidential review bindings are not distributed. The index records exact known filenames, sizes, hashes, access boundaries, and preparation steps. Redistribution rights for source datasets require confirmation. See also the [complete table and figure map](docs/M6_REPRODUCTION.md).

Verify the December publication package from the repository root:

```sh
(cd evaluation/m4_20261127/final_publication_20261202 && shasum -a 256 -c SHA256SUMS.txt)
```

### 9. Table and figure reproduction

Use the complete [manuscript result map](docs/MANUSCRIPT_RESULT_MAP.md) for each numbered table and figure, source script, exact command, required inputs, expected outputs, CPU runtime, and match status. To regenerate the public saved-result Table 2 exporter output from the repository root with the installed Python 3.12 environment:

```sh
TABLE_OUT="$(mktemp -d)"
python3.12 -m scripts.reproduce_table_2 > "$TABLE_OUT/table-2.csv"
cat "$TABLE_OUT/table-2.csv"
```

This regenerates the printed metrics and coverage from tracked frozen rows; it does not rerun the Checker or recover original recordings. To regenerate the result-map appendix rows from tracked result files, run `python3.12 -m scripts.replay_manuscript_tables` and redirect stdout to a new output file. The complete output mapping and blocked-result qualifications are in the result map.

The final report source currently contains four table environments (`tab:rq1`, `tab:rq2`, `tab:rq3-conditions`, `tab:rq4`) and a workflow figure placeholder (`fig:workflow`); the captions and paper prose remain author placeholders. The data-backed result package exports are mapped in [docs/M6_REPRODUCTION.md](docs/M6_REPRODUCTION.md). Do not present the technical manuscript skeleton as a finished report.

For frozen publication figures, run:

The `visualization/` package regenerates the publication figures from saved results using CPU-only Python; it does not launch experiments, inference, simulations, or human evaluations. From the repository root, create an isolated environment and run:

```sh
python3.12 -m venv .venv-visualization
. .venv-visualization/bin/activate
python -m pip install -r visualization/requirements-lock.txt
python -m visualization.validate_data --repo-root .
python -m visualization.generate_all --repo-root . --output-dir figures/generated
SAFETY_REPO_ROOT="$PWD" python -m pytest visualization/tests -q
```

Use `--figure F05` to generate one figure in an empty output directory. Public CPU regeneration covers available plotted data and leaves F07 and F12 explicitly blocked without authorized inputs. F07 needs source-bound trajectories, approved labels, and an independently supplied source-manifest hash. F12 needs authorized local RQ4 detail artifacts. Provenance records source and generator hashes.

### Independent Overleaf subfigures

`visualization.generate_subfigures` exports 19 independent panels and 11 intact caption-free figures as vector PDF, editable SVG, and 600-DPI PNG. This entry point does not replace or alter `visualization.generate_all`, which continues to generate the original combined figures. The inventory at `visualization/configurations/subfigures.json` maps each panel to its parent figure, output filename, scientific sources, and restricted-input requirements.

The public run needs no restricted inputs and writes only to a new or empty directory:

```sh
SUBFIGURE_OUT="$(mktemp -d)"
python -m visualization.generate_subfigures --repo-root . --output-dir "$SUBFIGURE_OUT"
```

With separately authorized local RQ4 detail artifacts, add `--rq4-detail-root /path/to/authorized/rq4/detail` to produce the four source-bound F12 panels. The renderer verifies the frozen response bundle, exact evaluated output, archived revision result, and finalized judgment; an invalid or missing binding blocks F12 without image files. F07 remains blocked and has no exported image until authorized trajectory measurements, approved labels, source-binding manifest, and independently supplied manifest SHA-256 are available. No private inputs are stored in the repository. Keep authorized-input outputs private.

### 10. Script inventory and tests

Run the maintained component tests with:

```sh
python -m unittest integration.tests.test_handoff integration.tests.test_r1v3_handoff \
  integration.tests.test_replay_m4_tables integration.tests.test_orchestrator -v
python -m unittest discover -s evaluation/m4_20261127/rq4/tests -p 'test_*.py' -v
python -m unittest drafter.tests.test_r1v3_profile drafter.tests.test_r1v3_generation -v
```

The complete test commands are in [the M4 CI workflow](.github/workflows/m4-cpu.yml) and [visualization workflow](.github/workflows/visualization-cpu.yml). The [script inventory](docs/M6_REPRODUCTION.md#script-inventory) describes retained entry points. Fresh Qwen inference uses the pinned checkpoint on a compatible Linux GPU server.

### 11. Expected outputs and runtime

Saved-result commands write either to their documented result directories or to a new temporary directory. Figure exporters produce PDF, SVG, PNG, plotted-data JSON, and provenance under the selected output directory. Recorded individual inference runtimes and dataset sizes are preserved in experiment metadata; there is no verified end-to-end clean-clone runtime because required data are not all available. CPU CI is designed for under 30 minutes for visualization and runs the complete M4 validation job; use the workflow durations as CI reference, not as an experimental runtime estimate. See [reproduction limits and timings](docs/M6_REPRODUCTION.md#runtime-and-resource-estimates).

### 12. Known reproducibility limitations

See [dataset availability](DATA_LICENSE.md), [reproduction index](evaluation/m4_20261127/integration/EXPERIMENT_REPRODUCTION_INDEX.md), and the [scientific audit](evaluation/m4_20261127/final_publication_20261202/FINAL_SCIENTIFIC_AUDIT.md). Public saved-result and plotting workflows do not imply fresh experiment replay. Independent human evaluations remain pending in several cohorts; the reported evidence does not establish physical safety. The checked-in manuscript source remains a technical skeleton; authors must reconcile its RQ2 rows with the verified Table 2 export before using it as a final manuscript.

### 13. Authors and contributions

The project was developed by Nikta Akbarpour, Alex Hashemi, and Mhd Ryiad Almohamad Alelaioy, all affiliated with York University. See the [recorded group contributions](docs/GROUP_CONTRIBUTIONS.md) and experiment registry. Historical Git author metadata is preserved; each author must approve their final contribution statement.

### 14. Citation and licensing

Please cite the project using [CITATION.cff](CITATION.cff) after author confirmation of the citation metadata. The [MIT License](LICENSE) covers original project software only. Third-party software, model, simulator, dataset, recording, and asset terms remain separate; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [DATA_LICENSE.md](DATA_LICENSE.md). The MIT license does not grant redistribution rights for third-party datasets, restricted recordings, confidential human evaluation materials, or external assets.

### 15. Interpretation

RQ1–RQ4 results are bounded development results with experiment-specific limitations. RQ2 retrospective scoring is not an independent holdout. RQ3 uses exposed development groups and awaits independent label review. RQ4 is a small planted-defect pilot. The supplementary Task 8A reasoning review is complete with 30/30 raw agreement; project-contributor reviewers did not perform independent physical safety validation. No result establishes physical safety or general system effectiveness. Read the [final scientific audit](evaluation/m4_20261127/final_publication_20261202/FINAL_SCIENTIFIC_AUDIT.md), [current integration status](evaluation/m4_20261127/integration/CURRENT_INTEGRATION_STATUS.md), and [experiment registry](evaluation/m4_20261127/EXPERIMENT_REGISTRY.md) before interpreting metrics.

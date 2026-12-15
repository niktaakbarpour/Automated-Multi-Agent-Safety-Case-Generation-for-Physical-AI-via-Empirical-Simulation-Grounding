# M6 experiment and artifact map

Run commands from the repository root unless a command says otherwise. These
instructions separate verification of saved results, regeneration of tables
and figures, and new experimental execution. Frozen artifacts are inputs and
must not be overwritten.

The current public dataset version is [Zenodo DOI 10.5281/zenodo.25212734](https://doi.org/10.5281/zenodo.25212734). It retains all 29 files from the [original M4 version](https://doi.org/10.5281/zenodo.24887208) and adds `M6-Zenodo-Reproducibility-Supplement.zip`. Cite the current dataset using the dataset reference in the root `CITATION.cff`.

Follow the [download and checksum instructions](../DATA_LICENSE.md#download-and-verify-the-m6-supplement) to verify and extract the supplement. The supplement includes controlled-fall numerical trajectories for 20 historical and 20 compatible-environment regenerated recordings, frozen Checker predictions and run provenance, the RQ1 E5 diagnostic, RQ2 development calibration metrics, and anonymized retrospective Task 7C counts and analysis code. Full HDF5 recordings, rendered images, private response traces, and confidential source bindings remain outside the release.

Run `python3 m6-supplement/task7c-retrospective/reproduce.py` from the directory containing the extracted supplement. The script recomputes the saved aggregate counts and paired contrasts. Adding the archived prediction to recorded frame observations changed screened mutation hits from 0/21 to 2/21 (+9.5 percentage points, exploratory two-sided paired sign-flip p = 1.000) and control objections from 3/21 to 1/21 (−9.5 percentage points, p = 0.625). The execution is the paired unit. Retrospective Task 7C measures Critic sensitivity to archived Checker predictions in seven selected executions with true-positive predictions and a shared fall interval. Zero Checker assessments were independently admitted, and the original H2 remains unvalidated.

## Manuscript results

The checked-in manuscript source is a technical skeleton. `report/m4_neurips_materials/tables.tex`
contains four table environments (`tab:rq1`, `tab:rq2`, `tab:rq3-conditions`,
`tab:rq4`); `main.tex` contains the placeholder `fig:workflow`. Their captions
and author prose are not complete. The verified result packages below are the
source for measured values. Do not call the placeholders a finished manuscript.

| Manuscript identifier | Question / content | Source script or artifact | Exact public command | Inputs and output | Replay boundary |
|---|---|---|---|---|---|
| Table `tab:rq1` | Retrieval cohorts and Phase 5K outcomes | Frozen table evidence plus `publication_v1/validate_publication.py` | `python evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/validate_publication.py` | Uses tracked publication CSVs and manifests; validates in place without rewriting them. The manuscript source is `report/m4_neurips_materials/tables.tex`. | Verifies saved aggregate results. Actual Phase 5K retrieval needs the pinned SQLite database, catalogue, encoder, source recordings and a source-root mapping; exact runner invocation is in `ACTUAL_RETRIEVAL_REPLAY_V2.md`. |
| Table `tab:rq2` | Checker calibration, historical development reference, and coverage-only expansion | `integration/verify_saved_results.py`; `rq2/final_evaluation_v1/score_rq2.py` for its separate frozen scoring package | `python integration/verify_saved_results.py` | Reads committed RQ2 rows, public Task 7C scoring inputs, and provenance; prints verification results. Saved outputs are under `evaluation/m4_20261127/rq2/`. | Public saved-result verification is available. Source replay requires restricted HDF5 trajectories, execution manifests, reference and prediction bindings. No single public command can recreate that input set. |
| Table `tab:rq3-conditions` | Paired Critic T/R/C comparison | `evaluation/m4_20261127/rq3/experiment/score.py`, then `make_tables.py` | See the exact scoring block below. | Frozen batch and 108 saved responses; output to a fresh `OUT` directory, then compare against the frozen scorer outputs. | This rescoring is CPU-only and uses saved model responses. New inference is a separate GPU run and uses the same frozen batch. |
| Table `tab:rq4` | Revision software checks and one-pass integration scope | `integration/verify_saved_fixture.py`, revision tests, scientific audit | `python integration/verify_saved_fixture.py`; `python -m unittest discover -s evaluation/m4_20261127/rq4/tests -p 'test_*.py' -v` | Fixture and test results are read from tracked inputs; tests write only temporary files. | These checks verify a saved fixture and scripted revision behavior. Full experiment rescoring needs restricted response and reviewer bindings; fresh revisions require Qwen inference and human decisions. |
| Figure `fig:workflow` | Integrated framework stage and approval flow | [`docs/FRAMEWORK_WORKFLOW.md`](FRAMEWORK_WORKFLOW.md) | Editable Mermaid source in that document; GitHub renders it. | The source describes the actual `integration.framework` stage modes, model and human gates, and run-root manifest. The manuscript source still has a placeholder and no figure include. |
| Publication figures F01–F13, F06 combined, F11 object panels | Saved-result visualizations | `visualization.generate_all` | `python -m visualization.generate_all --repo-root . --output-dir "$FIGURE_OUT"` | `FIGURE_OUT` must be a new or empty directory. Creates PDF, SVG, PNG, plotted-data JSON and provenance. The exact ID list is in `visualization/configurations/figures.json`. | CPU regeneration from frozen results; not fresh experiments. F07 and F12 remain blocked without controlled inputs. |
| Independent panels (26 public exports) | Caption-free panels and intact figures | `visualization.generate_subfigures` | `python -m visualization.generate_subfigures --repo-root . --output-dir "$PANEL_OUT"` | New or empty `PANEL_OUT`; files and exact stems are in `visualization/configurations/subfigures.json`. | F07 and F12 source-bound outputs are withheld without authorized inputs. |

### Figure IDs, plotted content, and output names

All entries below use the same saved-result generation command; they are
individual figure IDs passed with `--figure ID`. They do not launch model
inference or experiments. They use the data packages named in the renderer
and configuration files; only F07 and F12 need additional controlled inputs.

```sh
FIGURE_OUT="$(mktemp -d)"
python -m visualization.generate_all --repo-root . --output-dir "$FIGURE_OUT"
# For one configured figure, add --figure F05 (replace F05 with an ID below).
```

For a generated ID with stem `<stem>`, outputs are
`$FIGURE_OUT/pdf/<stem>.pdf`, `$FIGURE_OUT/svg/<stem>.svg`,
`$FIGURE_OUT/png/<stem>.png`, `$FIGURE_OUT/<stem>.data.json`, and
`$FIGURE_OUT/<stem>.provenance.json`. The run also writes
`$FIGURE_OUT/provenance/figure_manifest.json`. Blocked figures still have a
plotted-data record and provenance record, but no image files.

| Figure ID | Content / question | Output stem | Additional inputs |
|---|---|---|---|
| F01 | Framework architecture | `F01_framework_architecture` | None; diagram uses tracked design data. |
| F02 | Critic workflow | `F02_critic_workflow` | None; workflow diagram. |
| F03 | Retrieval performance | `F03_retrieval_performance` | None; tracked historical/Phase 5K result rows. |
| F04 | Retrieval outcomes and source integrity | `F04_retrieval_outcomes` | None; tracked publication result rows. |
| F05 | Checker transfer | `F05_checker_transfer` | None; tracked RQ2 transfer outputs. |
| F06 | Checker classification | `F06_checker_classification` | None; tracked RQ2 calibration rows. |
| F06 combined | Classification and transfer coverage | `F06_combined_checker_results` | None; tracked RQ2 outputs. |
| F07 | Controlled-fall trajectory | `F07_controlled_fall_trajectory` | **Blocked:** trajectory CSV, approved-label CSV, source manifest, and independently supplied source-manifest SHA-256. |
| F08 | Critic mutation heatmaps | `F08_critic_mutation_heatmaps` | None; tracked RQ3 saved responses and labels. |
| F09 | Critic detection / false-positive tradeoff | `F09_critic_tradeoff` | None; tracked RQ3 scored outputs. |
| F10 | Revision outcome matrix | `F10_revision_outcome_matrix` | None; public saved RQ4 counts. |
| F11 | Genuine GSN graph | `F11_genuine_GSN` | None; tracked saved argument. |
| F11V | Verbatim genuine GSN graph | `F11_genuine_GSN_verbatim` | None; tracked saved argument. |
| F11_OBJ1 | Cream-cheese object argument | `F11_object_cream_cheese` | None; tracked saved argument. |
| F11_OBJ2 | Ketchup object argument | `F11_object_ketchup` | None; tracked saved argument. |
| F11_OBJ3 | Orange-juice object argument | `F11_object_orange_juice` | None; tracked saved argument. |
| F11_OBJ4 | Milk object argument | `F11_object_milk` | None; tracked saved argument. |
| F11_OBJ5 | Butter object argument | `F11_object_butter` | None; tracked saved argument. |
| F12 | Original argument, Critic objection, and revisions | `F12_GSN_revision_comparison` | **Blocked:** authorized local RQ4 detail tree via `--rq4-detail-root`; confidential raw reviewer inputs are not required or shipped. |
| F13 | Retrieval planning and remediation | `F13_retrieval_planning_remediation` | None; tracked saved RQ1 planning and remediation outputs. |

No random seed is used by these plotting commands: they read saved rows and
fixed graph structures. Parent/panel relationships and scientific source files
for each independent export are listed in `visualization/configurations/subfigures.json`.

### RQ3 saved-result scoring and table regeneration

```sh
OUT="$(mktemp -d)"
env PYTHONPATH=. python evaluation/m4_20261127/rq3/experiment/score.py \
  --batch evaluation/m4_20261127/rq3/experiment/batch \
  --responses evaluation/m4_20261127/rq3/experiment/real_run_20261122T142300Z/RQ3_RESPONSES.jsonl \
  --out-dir "$OUT"
python evaluation/m4_20261127/rq3/experiment/make_tables.py \
  --results-dir "$OUT" --out "$OUT/RQ3_TABLES.md"
diff -u evaluation/m4_20261127/rq3/experiment/real_run_20261122T142300Z/scored_pr34_20261123/RQ3_PER_CASE_RESULTS.csv "$OUT/RQ3_PER_CASE_RESULTS.csv"
diff -u evaluation/m4_20261127/rq3/experiment/real_run_20261122T142300Z/scored_pr34_20261123/RQ3_SUMMARY.csv "$OUT/RQ3_SUMMARY.csv"
diff -u evaluation/m4_20261127/rq3/experiment/real_run_20261122T142300Z/scored_pr34_20261123/RQ3_TABLES.md "$OUT/RQ3_TABLES.md"
```

## Fresh experimental replay commands and prerequisites

### RQ1: source-bound retrieval

The supported actual-retrieval implementation is
`evaluation/r1_v4/rag_evidence_database/retrieval_remediation/run_eval_v2.py`.
Its full exact CLI, checksums, input names and output contract are maintained
in [`ACTUAL_RETRIEVAL_REPLAY_V2.md`](../evaluation/r1_v4/rag_evidence_database/retrieval_remediation/ACTUAL_RETRIEVAL_REPLAY_V2.md).
That runbook gives the command with explicit `--database`,
`--database-sha256`, `--catalogue`, `--catalogue-sha256`, `--source-root`,
`--encoder`, `--encoder-sha256`, `--encoder-revision`, `--references`,
`--references-sha256`, `--output`, and optional `--case-id` arguments. Exact
source-bound databases and source files are not in this clone. The tracked
216-row reference file is exposed development data, not an independent holdout.

### RQ2: Checker

Publicly available RQ2 commands verify frozen results:

```sh
python integration/verify_saved_results.py
python evaluation/m4_20261127/rq2/final_evaluation_v1/score_rq2.py --help
```

The raw source replay is not runnable from the public input set. It requires
the exact recorded HDF5 trajectories, runner configuration, source manifests,
and sealed Task 7C prediction/reference join. The expanded evaluation script
`evaluation/m4_20261127/rq2/expanded_evaluation/build_supplementary_analysis.py`
also requires the restricted Task 7C source directory. No new command or
synthetic data are substituted for these inputs.

### RQ3: model inference

The frozen 108-request batch can be checked without inference:

```sh
PYTHONPATH=. python evaluation/m4_20261127/rq3/experiment/build_batch.py --check
```

For a new full inference run, start the approved Qwen server using the recorded
Linux/GPU configuration, then from the repository root run (with a new output
file and an immutable checkpoint revision):

```sh
PYTHONPATH=. python evaluation/m4_20261127/rq3/experiment/run_batch.py \
  --batch evaluation/m4_20261127/rq3/experiment/batch \
  --out /approved/new-run/RQ3_RESPONSES.jsonl \
  --base-url http://127.0.0.1:8000/v1 \
  --model Qwen/Qwen3-32B \
  --temperature 0.6 \
  --max-tokens 8192 \
  --timeout 600 \
  --model-revision 9216db5781bf21249d130ec9da846c4624c16137
```

This sends no per-request seed (`--seed-base` is deliberately absent), matching
the frozen RQ3 configuration. It sends 108 requests; use `--retry-transport-errors`
only for requests that received no server response. The GPU server and original
authorized input cases are prerequisites; this command was not run as part of
this local CPU validation.

### RQ4: Revision pilot

The CPU protocol test and public summary validator are:

```sh
python -m unittest discover -s evaluation/m4_20261127/rq4/tests -p 'test_*.py' -v
python evaluation/m4_20261127/rq4/finalized_results/validate_public_results.py
```

Actual rerun instructions are in
[`RQ4_PROTOCOL.md`](../evaluation/m4_20261127/rq4/RQ4_PROTOCOL.md). It requires
two Qwen serving stages, saved approvals and batches, and a completed human
review form. This repository does not contain the confidential review key and
original review bindings required for full rescoring. No new inference was
launched for this cleanup.

### Integration framework

The documented full entry point is `python -m integration.framework run`.
Use the [single-entry runbook](../evaluation/m4_20261127/integration/task8b_revision_r1v3/SINGLE_ENTRY_RUNBOOK.md)
for every argument, the mandatory `--run-root`, model configuration,
`--authorize-model-execution`, approval form, and optional retrieval/checker
inputs. The fresh genuine invocation documented there uses saved or separately
configured upstream inputs; it needs a model server for the first Critic and
may pause with exit code 3 for a human decision. Revision and the second Critic
run only for an accepted actionable finding. `--help` is interface discovery,
not a full-pipeline validation.

The locally runnable Task 8A saved-output resume is distinct and CPU-only:

```sh
python -m evaluation.m4_20261127.integration.build_r1v3_request --check
python evaluation/m4_20261127/integration/task8a_r1v3/validate_generated_argument.py
python -m integration.orchestrator resume-task8a --out-dir "$(mktemp -d)/resume"
```

This reuses a saved Drafter response, validates it, and executes the
deterministic CPU Critic. It does not call a model or rerun Retrieval or
Checker.

## Fixed seeds and randomness

| Workflow | Seed used / status | Implementation and evidence |
|---|---|---|
| RQ1 retrieval | Planner/retriever uses no random seed. Frozen source execution IDs contain seed components `1001, 1002, 1003, 1004, 1005, 1007, 1008, 1009, 1010, 1011, 1013, 1014, 1015, 1017, 1020, 1021, 1022, 1023, 1024, 1029, 1031, 1032, 1035, 1036, 1037, 1038, 1039, 1040, 1043, 1045, 1047, 1048, 1049`. | `evaluation/m4_20261127/rq1` source `execution_id`/manifest records; actual planner runner: `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/run_eval_v2.py`. |
| RQ2 Checker scoring | Scoring uses no new seed. Frozen source execution IDs span seeds `1000–1049`; they are bound source inputs, not selected by the scorer. | `evaluation/m4_20261127/rq2` Task 7C/source manifests and `evaluation/m4_20261127/rq2/final_evaluation_v1/score_rq2.py`. |
| RQ3 model sampling | Frozen source execution IDs span seeds `1000–1049`; the model runner sent no per-request inference seed (`--seed-base` defaults to `None`). | `evaluation/m4_20261127/rq3/MUTATION_MANIFEST.csv`, `rq3/experiment/run_batch.py`, `EXPERIMENT_CONFIG.md`, and response records (`seed_sent` absent). |
| RQ4 Qwen Revision | Frozen case source uses seed component `1000`; no per-request inference seed was sent and no fixed server RNG seed is recorded. | `evaluation/m4_20261127/rq4/experiment/cases/`; protocol in `RQ4_PROTOCOL.md`; stage runner is the RQ3 `run_batch.py`. |
| Integrated Task 8A | Seed **42** is recorded for the genuine saved request. | `evaluation/m4_20261127/integration/task8a_r1v3/RUN_METADATA_PUBLIC.json` and `DRAFTER_GENERATION_REPORT.json`. |
| Integrated framework development | Example fresh run uses seed **42**; Condition B development follow-up uses **42, 43, 44**. These are explicit run arguments, not global defaults. | `integration/framework.py` (`--seeds` required), `integration/revision_r1v3.py`, and `evaluation/m4_20261127/integration/task8b_revision_r1v3/SINGLE_ENTRY_RUNBOOK.md`. |

Source seed components identify the frozen simulator/execution inputs; they
do not make remote model sampling deterministic. Do not set a new model seed
for RQ3 or RQ4; that changes the frozen inference protocol. Where no seed was
fixed, record the model server's RNG configuration as observed rather than
claiming a fixed seed.

## Script inventory

The [complete tracked Python CLI inventory](SCRIPT_INVENTORY.md) lists every
non-test Python file with a direct `__main__` entry point and a concise purpose
from its module docstring. The key instructor-facing entry points are:

| Entry point | Purpose |
|---|---|
| `scripts/build_zenodo_upload.py` | Create the flat Zenodo upload layout and its separate upload manifests from a verified original dataset directory. |
| `scripts/prepare_datasets.py` | Validate an authorized manifest and map verified inputs by symlink or copy. |
| `scripts/zenodo_flat_package.py` | Shared builder, validator, safe archive extractor, and original-layout reconstruction functions used by the dataset CLI. |
| `scripts/reproduce_table_2.py` | Recompute the Table 2 output from tracked public RQ2 rows. |
| `scripts/replay_manuscript_tables.py` | Aggregate saved appendix result rows into the result-map JSON. |
| `pipeline.sh` | Inspect saved recorded-execution inventory and source transitions. |
| `run.sh` | Collect the original recorded-execution inventory. |
| `collect.sh` | Run inventory collection and redirect its log. |
| `audit.sh` | Inventory annotation keys in a supplied source-results tree. |
| `integration/framework.py` | Orchestrate requirements, saved/run retrieval, saved/replayed Checker, Drafter, Critic, approval, Revision and second Critic. |
| `integration/orchestrator.py` | Validate/resume saved Task 8A outputs and expose component-level handoffs. |
| `integration/replay_m4_tables.py` | Recompute the four historical table summaries from committed result artifacts. |
| `integration/verify_saved_fixture.py` | Validate the tracked one-pass integration fixture and provenance. |
| `integration/verify_saved_results.py` | Recompute public RQ2/RQ4 derived counts and saved-result checks. |
| `evaluation/.../rq3/experiment/build_batch.py` | Rebuild and verify the frozen RQ3 request batch. |
| `evaluation/.../rq3/experiment/run_batch.py` | Send the frozen RQ3 requests to an OpenAI-compatible model endpoint and save every response. |
| `evaluation/.../rq3/experiment/score.py` | Score saved RQ3 responses against the frozen cases and labels. |
| `evaluation/.../rq3/experiment/make_tables.py` | Render RQ3 Markdown tables from scored CSVs. |
| `evaluation/.../rq4/experiment/build_stage1.py` | Check/build approved RQ4 stage-one input batch. |
| `evaluation/.../rq4/experiment/build_stage2.py` | Build RQ4 second-Critic inputs from saved stage-one responses. |
| `evaluation/.../rq4/experiment/build_review.py` | Create the blinded review packet from bound RQ4 results. |
| `evaluation/.../rq4/experiment/score.py` | Score RQ4 response stages and completed authorized judgments. |
| `evaluation/.../rq4/finalized_results/validate_public_results.py` | Validate sanitized published RQ4 results. |
| `visualization/validate_data.py` | Validate saved data inputs and provenance for plotting. |
| `visualization/generate_all.py` | Generate all available combined publication figures from saved data. |
| `visualization/generate_subfigures.py` | Generate the independently mapped publication panels from saved data. |

Importable Python modules and tests are implementation or validation code,
not standalone experiment commands. Historical command-line tools under
`evaluation/`, `reports/`, `human_review_package/`, and `requirements/` are
retained evidence/tooling, not general-purpose clean-clone entry points.
Preserve their local package instructions and input gates.

## Runtime and resource estimates

| Work | Runtime evidence / estimate | Resources and limits |
|---|---|---|
| Clean CPU install | Measured previously at 11.516 seconds on macOS ARM64, Python 3.12, empty pip cache, PyPI; `pip check` passed. | Network and wheel availability affect setup time. |
| Saved-result/checksum validation | No single wall time recorded. The 80-entry publication manifest is a local checksum pass; CPU. | Python 3.12 CPU; no model or simulator. |
| Figure generation | Visualization CI timeout is 30 minutes; this is a ceiling, not a measured runtime. | CPU; 18/20 combined records public, with F07 and F12 blocked by controlled inputs. |
| RQ1 actual 216-query replay | No historical total runtime is available. No estimate is given without the bound database and source files. | CPU retriever; pinned SQLite database/catalogue, encoder artifact, 90 source-bound artifacts, and output storage. |
| RQ2 source replay | No historical total runtime is available. | CPU scoring plus authorized HDF5 trajectories, execution manifests, and sealed prediction/reference join. |
| RQ3 fresh model inference | Historical response log spans **1,752 seconds (29 min 12 s)** from first request start to final response finish for 108 unique requests (117 attempt records). This excludes model download/server startup and subsequent scoring. | Sequential requests to Qwen3-32B; recorded host used two NVIDIA L40S GPUs (48 GB each), BF16, tensor parallelism 2, 24,576 context, one sequence, GPU memory fraction 0.90. |
| RQ4 fresh two-stage inference and human review | No complete historical wall time is recorded. A single response latency is not enough for a run estimate. | Same Qwen GPU configuration as RQ3; two inference stages, authorized inputs, and a human approval/review step. |
| Integrated Task 8A model call | Measured one-request generation: **112.867 seconds**; separate CPU decoder compilation: **7.91 seconds**. | Qwen3-32B, BF16, two L40S 48-GB GPUs, vLLM 0.31.0, tensor parallelism 2. |
| Integrated fresh seed-42 chain | Measured end-to-end chain: **117.688 seconds**, including 113.815-second Drafter and 1.128-second Critic model latency; Revision and second Critic skipped because there was no actionable finding. | Same Qwen server setup; this was a bounded fresh chain, not a full run through every conditional stage. |
| Full integration Condition B / RQ4 | No complete end-to-end runtime estimate can be substantiated from saved evidence; approval and model stages are conditional. | Qwen GPU server, external bound run inputs, explicit seeds, and human decision/review. |

There is no defensible total runtime for reproducing all results: RQ1/RQ2
source replay, complete RQ4 inference/review, and some integration stages lack
available end-to-end measurements and require unavailable controlled inputs
or human decisions. The recorded RQ3 and integration times above are separate
measurements, not a claimed total. Do not present a CI timeout or a sum that
omits blocked stages as the complete reproduction runtime.

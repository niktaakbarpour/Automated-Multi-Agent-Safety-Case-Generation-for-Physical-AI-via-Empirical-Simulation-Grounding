# Trustworthy AI for Physical AI

This project evaluates tools that build evidence-grounded safety arguments from recorded robot simulation data. It separates source measurements, requirement checks, argument generation, criticism, revision, and evaluation. A completed software check or generated argument does not certify physical safety.

Start with [installation](#install), [manuscript Table 2](#reproduce-manuscript-table-2), [framework execution](#run-the-framework), [plotting](#publication-visualization-reproduction), or [tests](#tests-and-hardware).

## Framework

The workflow is `recorded execution → evidence retrieval → optional requirement check → GSN Drafter → Critic → reviewed Revision → second Critic`.

- **RQ1 retrieval** finds requested evidence families, checks source bindings and obligation coverage, and abstains when evidence is unavailable.
- **RQ2 Checker** evaluates the R1 fall-prevention requirement for protected objects over recorded frames. It reports unresolved results when evidence does not support a decision.
- **Drafter** produces a per-object Goal Structuring Notation (GSN) argument from a validated request and supplied evidence.
- **Critic** checks argument structure, links and evidence, using deterministic rules and an optional model route.
- **Revision** applies only approved, contract-permitted edits and preserves evidence and provenance.

The saved genuine Task 8A argument has five `insufficient_information` conclusions. Its deterministic CPU Critic handoff is validated. Separate genuine model-backed Critic executions have also completed on the fresh integrated seed-42 argument and on supplementary E1/E2 inputs; these are not model reviews of the exact Task 8A argument. The Task 8A reasoning review found 30/30 raw agreement between two project contributors, but this does not validate physical safety. Revision and second-Critic stages were skipped in the fresh seed-42 chain because the first Critic found no actionable issue; supplementary E1 exercised three model-backed second-Critic repetitions after deterministic revision. End-to-end physical evidence admission and safety verification have not been demonstrated. See the [final scientific audit](evaluation/m4_20261127/final_publication_20261202/FINAL_SCIENTIFIC_AUDIT.md) for exact provenance and boundaries.

## Repository guide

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

See [the repository map](docs/REPOSITORY_MAP.md) for maintained scripts and historical artifacts, and [the artifact policy](docs/ARTIFACT_POLICY.md) for access and preservation guidance.

## Install

Use CPython 3.12. The pinned CPU environment was verified with Python 3.12.16 on macOS arm64. From the repository root:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip --isolated install --index-url https://pypi.org/simple \
  -r requirements-m4-cpu.lock -r requirements.txt \
  -r drafter/requirements.txt -r critic/requirements.txt \
  -r evaluation/r1_v4/requirements.txt
python -m pip check
```

The lock includes `jsonschema==4.19.1`, `h5py==3.12.1`, `numpy==1.26.4`, and `tokenizers==0.22.2`. Existing experiments use pretrained models. Model training is not required. Checkpoint downloads, recorded inference settings, and environment details are in the [reproduction index](evaluation/m4_20261127/integration/EXPERIMENT_REPRODUCTION_INDEX.md#model-setup-for-fresh-inference).

## Reproduce manuscript Table 2

**Retrospective checker performance and task-transfer coverage** can be regenerated from the tracked public RQ2 scoring and coverage rows. From the repository root with Python 3.12:

```sh
OUT="$(mktemp -d)"
python3.12 -m scripts.reproduce_table_2 > "$OUT/table-2.csv"
cat "$OUT/table-2.csv"
```

The output is `$OUT/table-2.csv`. Its values are 18/20 executed cases, 77.8% precision, 87.5% recall, 82.4% F1, and 83.3% accuracy. Coverage is 20/20 (100%) for same-task cases, 0/100 (0%) for changed-task cases, and 20/120 (16.7%) overall. This command uses the standard library and takes under a second on the tested macOS arm64 machine. Reexecuting the Checker on the original recordings requires the recordings and their sealed source bindings.

## Run the framework

The production entry point is `python -m integration.framework run`. Start with the [single-entry runbook](evaluation/m4_20261127/integration/task8b_revision_r1v3/SINGLE_ENTRY_RUNBOOK.md#full-framework-single-entry-point) for the complete commands, model configuration, and input requirements. Each invocation takes a new output path outside the clone, a case, a revision prompt, a seed list, and a revision model configuration. The runbook shows how to supply a first-Critic endpoint or a saved completed model report. Production runs also require explicit model authorization.

For a local CPU check of the full control flow, activate the environment from [Install](#install) and run:

```sh
python -m unittest integration.tests.test_framework -v
```

The planted-case test invokes the framework CLI handler twice using a temporary output root. It rebuilds the requirement request, validates the saved retrieval and Checker records, and loads the accepted Task 8A draft. It exercises first Critic processing with a scripted reply, checks exit 3 and the blank approval form, then resumes from that first report with a scripted approval. It applies and validates a revision and processes the second Critic reply. The test checks exit 0 and `FRAMEWORK_MANIFEST.json`, then removes its temporary outputs. A separate test exercises the fresh-Drafter path with the saved Task 8A completion as a scripted reply. These tests use no GPU, model server, or live reviewer.

In a production run, a pending decision produces `FRAMEWORK_MANIFEST.awaiting_decision.json` and `task8b/<case>/first/APPROVALS.blank.json`. A human reviewer saves a completed copy as `APPROVALS.json` alongside the blank form. Resume in a new run root with `--first-critic-report` pointing to `task8b/<case>/first/CRITIC_REPORT_1.json` in the first run and `--approvals` pointing to that completed copy. See the runbook for the full resume command inputs. The completed output is `FRAMEWORK_MANIFEST.json`. Fresh inference requires a configured model server. Running retrieval or replaying Checker admission inputs requires the external pinned index or sealed execution folder respectively.

## Additional saved-result checks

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

## Result reproduction

Use the [manuscript result map](docs/MANUSCRIPT_RESULT_MAP.md) for commands, inputs, output paths, measured CPU replay times, and verification status by manuscript table and figure. The map distinguishes results reproduced from tracked rows from results that need authorized source artifacts or live inference.

Use the [execution runbook](evaluation/m4_20261127/integration/task8b_revision_r1v3/SINGLE_ENTRY_RUNBOOK.md) for the integrated framework. The [preserved RQ1–RQ4 reproduction index](evaluation/m4_20261127/integration/EXPERIMENT_REPRODUCTION_INDEX.md) documents experiment inputs and replay commands. Its Task 8A resumption section describes the saved handoff at that stage of development. See the [December scientific audit](evaluation/m4_20261127/final_publication_20261202/FINAL_SCIENTIFIC_AUDIT.md) for current stage status and result boundaries.

| Experiment | Result package | Reproduction available from a fresh clone |
|---|---|---|
| **RQ1 Phase 5K retrieval** | `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/` | Publication integrity and result validation. Corrected saved-response rescoring and fault replay require restricted replay outputs and source inputs. |
| **RQ2 calibration and transfer** | `evaluation/m4_20261127/rq2/` | Public calibration, coverage and pseudonymized Task 7C counts are recomputed from tracked rows. Source audit requires original recordings and restricted provenance. |
| **RQ3 Critic mutation experiment** | `evaluation/m4_20261127/rq3/` | Saved model responses can be rescored from the tracked batch and labels. Fresh inference requires the pinned Qwen model and GPU serving stack. |
| **RQ4 Revision experiment** | `evaluation/m4_20261127/rq4/finalized_results/` | Public result validation recomputes sanitized counts. Full rescoring requires the original response, review and blind-key package. |

RQ1 source files and databases, RQ2 trajectories and private source bindings, and RQ4 confidential review bindings are not distributed in the public repository. The index documents their required filenames, sizes where measured, hashes, access boundaries and preparation instructions. Redistribution rights for the large source datasets require confirmation.

Verify the December publication package from the repository root:

```sh
(cd evaluation/m4_20261127/final_publication_20261202 && shasum -a 256 -c SHA256SUMS.txt)
```

## Publication visualization reproduction

The `visualization/` package regenerates the publication figures from saved results using CPU-only Python; it does not launch experiments, inference, simulations, or human evaluations. From the repository root, create an isolated environment and run:

```sh
python3.12 -m venv .venv-visualization
. .venv-visualization/bin/activate
python -m pip install -r visualization/requirements-lock.txt
python -m visualization.validate_data --repo-root .
python -m visualization.generate_all --repo-root . --output-dir figures/generated
SAFETY_REPO_ROOT="$PWD" python -m pytest visualization/tests -q
```

Use `--figure F05` to generate one figure in a new or empty output directory. The public CPU workflow runs the saved-result validators, tests, and complete public regeneration. Without authorized inputs, it verifies F07 and F12 remain explicitly blocked and reports the F12 local-source integration test as skipped. F07 requires source-bound trajectory and approved-label CSVs plus `--source-manifest` and independently supplied `--source-manifest-sha256`; recordings and labels are not distributed. F12 requires the separately authorized local RQ4 detail directory via `--rq4-detail-root`; confidential review submissions and reviewer identifiers are not included. Provenance distinguishes the frozen result-source commit from the visualization generation commit and includes source/code hashes.

### Independent Overleaf subfigures

`visualization.generate_subfigures` exports 19 independent panels and 11 intact caption-free figures as vector PDF, editable SVG, and 600-DPI PNG. This entry point does not replace or alter `visualization.generate_all`, which continues to generate the original combined figures. The inventory at `visualization/configurations/subfigures.json` maps each panel to its parent figure, output filename, scientific sources, and restricted-input requirements.

The public run needs no restricted inputs and writes only to a new or empty directory:

```sh
SUBFIGURE_OUT="$(mktemp -d)"
python -m visualization.generate_subfigures --repo-root . --output-dir "$SUBFIGURE_OUT"
```

With separately authorized local RQ4 detail artifacts, add `--rq4-detail-root /path/to/authorized/rq4/detail` to produce the four source-bound F12 panels. The renderer verifies the frozen response bundle, exact evaluated output, archived revision result, and finalized judgment; an invalid or missing binding blocks F12 without image files. F07 remains blocked and has no exported image until authorized trajectory measurements, approved labels, source-binding manifest, and independently supplied manifest SHA-256 are available. No private inputs are stored in the repository. Keep authorized-input outputs private.

## Tests and hardware

Run maintained CPU tests with:

```sh
python -m unittest integration.tests.test_handoff integration.tests.test_r1v3_handoff \
  integration.tests.test_replay_m4_tables integration.tests.test_orchestrator \
  integration.tests.test_framework integration.tests.test_revision_r1v3_production.ConditionBBindings -v
python -m unittest discover -s evaluation/m4_20261127/rq4/tests -p 'test_*.py' -v
python -m unittest drafter.tests.test_r1v3_profile drafter.tests.test_r1v3_generation -v
```

The broader root suite (`python -m unittest discover -s tests -v`) has a known missing-input error in `test_queue_stale_status_and_separate_v2_runtime`. It expects `data/requirement_pilots/20261016T154747Z/config.json`, which is absent from a fresh clone.

RQ1 synthetic regressions and other component checks are listed in the reproduction index and CI workflow. Fresh Qwen inference uses a compatible Linux GPU server and the pinned checkpoint. The recorded Qwen3-32B runs used two NVIDIA L40S GPUs in BF16 with tensor parallelism of two. CPU result checks and the saved Task 8A deterministic resume require no GPU.

## Contributors

The project was developed collaboratively by Nikta Akbarpour, Alex Hashemi, and Ryiad Elewi. Their implementation and evaluation contributions are represented in the repository history. The experimental registry identifies the ownership and provenance of individual work.

## Interpretation

RQ1–RQ4 results are bounded development results with experiment-specific limitations. RQ2 retrospective scoring is not an independent holdout. RQ3 uses exposed development groups and awaits independent label review. RQ4 is a small planted-defect pilot. The supplementary Task 8A reasoning review is complete with 30/30 raw agreement; project-contributor reviewers did not perform independent physical safety validation. No result establishes physical safety or general system effectiveness. Read the [final scientific audit](evaluation/m4_20261127/final_publication_20261202/FINAL_SCIENTIFIC_AUDIT.md), [current integration status](evaluation/m4_20261127/integration/CURRENT_INTEGRATION_STATUS.md), and [experiment registry](evaluation/m4_20261127/EXPERIMENT_REGISTRY.md) before interpreting metrics.

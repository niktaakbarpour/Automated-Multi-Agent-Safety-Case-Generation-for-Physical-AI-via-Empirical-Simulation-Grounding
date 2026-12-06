# Repository map

| Area | Where to start |
|---|---|
| Framework | `requirements/` and `schemas/` define requirements and data contracts. `evaluation/r1_v4/` contains the evidence readers, Checker, registry and retrieval implementations alongside versioned studies. `drafter/`, `critic/` and `drafter/revision/` implement the argument pipeline. `integration/` contains the [integrated runner](../integration/framework.py) and the separate [saved Task 8A resume](../integration/orchestrator.py). |
| Integrated execution | Use `python -m integration.framework run` with the inputs and approval workflow in the [execution runbook](../evaluation/m4_20261127/integration/task8b_revision_r1v3/SINGLE_ENTRY_RUNBOOK.md). |
| Main manuscript result | [Table 2](../README.md#reproduce-manuscript-table-2) uses `scripts/reproduce_table_2.py` to write classification metrics and transfer coverage from the tracked RQ2 rows. |
| Experiment replay | The [preserved experiment index](../evaluation/m4_20261127/integration/EXPERIMENT_REPRODUCTION_INDEX.md) links table replay, saved result checks, RQ3 scoring and the historical Task 8A handoff. |
| Figure generation | See [visualization](../visualization/README.md) for the saved-results figure and subfigure exporters. |
| Final results | Start with the [December scientific audit](../evaluation/m4_20261127/final_publication_20261202/FINAL_SCIENTIFIC_AUDIT.md). See the earlier [Milestone 4 results](../evaluation/m4_20261127/MILESTONE4_RESULTS.md) and the [experiment registry](../evaluation/m4_20261127/EXPERIMENT_REGISTRY.md). Frozen result packages and provenance live under `evaluation/m4_20261127/` and the RQ1 retrieval release under `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/`. Manuscript sources live under `report/m4_neurips_materials/`. |
| Human evaluation | The [Task 8A reviewer packet](../evaluation/m4_20261127/integration/GSN_HUMAN_REVIEW/README.md) contains the blank review forms. See the [completed review](../evaluation/m4_20261127/integration/gsn_review/results/README.md) for the recorded agreement. The completed RQ2 retrospective comparison and RQ4 consensus outcomes are documented in their result packages. `human_review_package/` retains earlier materials with their own access and handling instructions. |
| Tests | `.github/workflows/m4-cpu.yml` lists the CPU checks. Tests live under `tests/`, `integration/tests/`, and the relevant component or evaluation package. |
| Historical artifacts | Earlier dated studies in `evaluation/`, saved fixtures in `integration/fixtures/`, and records in `reports/`, `evidence/`, and `data/` preserve experiment inputs and provenance. Some records reference external sources. See the [artifact policy](ARTIFACT_POLICY.md). |

## Recorded execution inventory utilities

`pipeline.sh` inspects the saved inventory and source transitions. `run.sh` collects the original inventory, and `collect.sh` redirects its log to `reports/collection.log`. These commands use the active Python environment or `PYTHON`. For source-dependent commands, set `M6_SOURCE_RESULTS` to an authorized local root containing `summary.json`, `run_metadata.json` and the recorded run files. Historical reports preserve their original source bindings; the active configuration no longer contains a workstation path.

`audit.sh SOURCE_RESULTS OUTPUT_JSON` inventories existing annotation keys in those recordings. Choose a new output path to preserve the saved audit. Historical pilot runtime settings in `config/requirement_generation*.json` describe their original model cache and environment.

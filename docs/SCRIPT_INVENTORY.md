# Python command-line script inventory

Inventory of tracked Python files with a direct `__main__` entry point, excluding test modules. Descriptions are taken from each script's module docstring; check the linked/package-local protocol before running historical utilities. Generated from the tracked tree at the M6 software-release candidate.

| Script | Purpose |
|---|---|
| `critic/__main__.py` | Command line: python3 -m critic --request FILE [--backend none\|openai] [--model NAME] Examples python3 -m critic --request critic/cases/case_a_unsupported_claim.json python3 -m critic --request critic/cases/case_a_uns... |
| `critic/cases/build_cases.py` | Generate the five synthetic review requests (TEST FIXTURES, not real measurements). python3 -m critic.cases.build_cases Objects, surface and interval follow requirements/r1_generalized_v2/EXAMPLE_CONFIGS/ B_SYNTHETIC_... |
| `critic/compare_models.py` | Small exploratory model comparison on the synthetic cases (run on Hestia). Start one vLLM server per model, then: python3 -m critic.compare_models --model openai/gpt-oss-20b=http://localhost:8000/v1 --model Qwen/Qwen3... |
| `drafter/__main__.py` | Validate a fixture, check a model, generate a draft, or run an explicit mock. |
| `drafter/revision/__main__.py` | Command line: python3 -m drafter.revision COMMAND ... (CPU only, no model, no network) build-request wrap a Critic request and its report into a revision request revise run one revision round on a revision request ver... |
| `drafter/revision/tools/build_examples.py` | Rebuild the saved examples with the real Critic and the real revision. No model, no network. python3 -m drafter.revision.tools.build_examples everything python3 -m drafter.revision.tools.build_examples --invalid-only... |
| `drafter/revision/tools/check_examples.py` | Verify the saved examples. No model, no network, nothing is written. python3 -m drafter.revision.tools.check_examples Exit code 0 only if every check passes. |
| `drafter/tools/build_scenario_a.py` | Build a contract fixture from unchanged archived evidence metadata. This does not read the original recordings, run a checker or call a model. Run from any directory with Python 3.12. Use --check to verify reproducibi... |
| `drafter/tools/check_outlines_compatibility.py` | CPU-only check: can Outlines compile the R1 v3 plan schemas with the model's tokenizer in time? No model weights, inference or GPU. Run it where the serving tokenizer is available, before a GPU run: python drafter/too... |
| `drafter/tools/check_xgrammar_compatibility.py` | CPU-only EOS-aware schema check; no model weights, inference or GPU required. Run in the serving environment that already contains XGrammar 0.1.25. This uses an explicit tiny ASCII tokenizer to test schema-language ac... |
| `evaluation/m4_20261127/final_publication_20261202/analyze_supplementary.py` | Historical v1 supplementary audit. Use analyze_supplementary_v2.py for final metrics. No inference is performed. Exact source packages remain outside the repository; the generated tables intentionally omit raw model t... |
| `evaluation/m4_20261127/final_publication_20261202/analyze_supplementary_v2.py` | Hardened CPU-only supplementary provenance/scoring audit, evaluator version 2. |
| `evaluation/m4_20261127/final_publication_20261202/build_supplementary_publication_v2.py` | Build derived, de-identified E1/E2/E3 audit tables from frozen saved reports. |
| `evaluation/m4_20261127/final_publication_20261202/score_e3_representation_aware_v2.py` | Representation-aware CPU rescoring of frozen E3 outputs (v2 correction). The frozen criteria are unchanged. Raw LLM proposals are joined losslessly to accepted production findings because the production adapter embeds... |
| `evaluation/m4_20261127/integration/build_r1v3_request.py` | Build the Drafter R1 v3 request (drafter-request/0.2.0) for the original execution. python3 -m evaluation.m4_20261127.integration.build_r1v3_request # write the request python3 -m evaluation.m4_20261127.integration.bu... |
| `evaluation/m4_20261127/integration/evidence_grounding_robustness/analyze_results.py` | Summarize frozen CPU mutation outputs without rerunning validators. |
| `evaluation/m4_20261127/integration/evidence_grounding_robustness/run_evaluation.py` | Frozen CPU-only robustness probes against genuine Task 8A host artifacts. This runner never calls a model, reads source recordings, changes project validators, or writes beside parent artifacts. ``--freeze`` writes th... |
| `evaluation/m4_20261127/integration/evidence_grounding_robustness/seal_artifacts.py` | Write provenance and a checksum inventory for the publication package. |
| `evaluation/m4_20261127/integration/gsn_review/gsn_agreement.py` | Checks, agreement and final counts for the simplified two-reviewer GSN review. CPU only; reads forms you name. python evaluation/m4_20261127/integration/gsn_review/gsn_agreement.py check-sources python .../gsn_agreeme... |
| `evaluation/m4_20261127/integration/task8b_revision_r1v3/preflight_v2/CPU_PREFLIGHT.py` | Versioned CPU-only Condition B preflight with raw-file and canonical request checks. The original v1 package and its checksum manifests are preserved unchanged. This preflight runs the integrated production binding fu... |
| `evaluation/m4_20261127/rq1/build_failure_analysis.py` | Trace saved RQ1 failures. No retrieval, new labels, or source replay. |
| `evaluation/m4_20261127/rq1/heldout_expansion/RYIAD_AUTHORING_PACKAGE/build_offline_evidence_extract.py` | One-time exporter for exact, selected evidence values from verified HDF5 sources. |
| `evaluation/m4_20261127/rq1/heldout_expansion/RYIAD_AUTHORING_PACKAGE/verify_offline_handoff.py` | Verify the RQ1 offline package using only the Python 3 standard library. |
| `evaluation/m4_20261127/rq2/expanded_evaluation/build_supplementary_analysis.py` | Build detailed RQ2 supplementary diagnostics from sealed outputs. The generalization branch is reproducible from tracked files. Task 7C frame evidence is a restricted local input and is never copied into this repository. |
| `evaluation/m4_20261127/rq2/expanded_evaluation/failure_abstention_analysis.py` | Recompute the public RQ2 transfer and abstention summary from frozen rows. |
| `evaluation/m4_20261127/rq2/final_evaluation_v1/score_rq2.py` | Score frozen RQ2 predictions against an explicitly supplied finalized reference. Standard-library only. This program never searches for reference files and never reads reviewer submissions; the caller must name the fi... |
| `evaluation/m4_20261127/rq2/seal_supplementary_package.py` | Create/check a complete digest inventory for the supplementary RQ2 package. |
| `evaluation/m4_20261127/rq3/experiment/build_batch.py` | Build the matched RQ3 batch: every semantic case x T/R/C x repeat (M4 task A3). CPU only, no model. PYTHONPATH=. python3 evaluation/m4_20261127/rq3/experiment/build_batch.py write the batch PYTHONPATH=. python3 evalua... |
| `evaluation/m4_20261127/rq3/experiment/make_tables.py` | Turn the RQ3 scorer output into Markdown tables (M4 task A4). CPU only. PYTHONPATH=. python3 evaluation/m4_20261127/rq3/experiment/make_tables.py \ --results-dir evaluation/m4_20261127/rq3 --out evaluation/m4_20261127... |
| `evaluation/m4_20261127/rq3/experiment/run_batch.py` | Send the RQ3 batch to a model server and save every raw reply (M4 task A3). For Nikta's GPU runs. PYTHONPATH=. python3 evaluation/m4_20261127/rq3/experiment/run_batch.py \ --batch evaluation/m4_20261127/rq3/experiment... |
| `evaluation/m4_20261127/rq3/experiment/score.py` | Score RQ3 model outputs in three channels: rule-only, model-only T/R/C, rules + model (M4 tasks A3/A4). PYTHONPATH=. python3 evaluation/m4_20261127/rq3/experiment/score.py \ --responses RESPONSES.jsonl --out-dir evalu... |
| `evaluation/m4_20261127/rq3/freeze/freeze_critic.py` | Freeze, or check, the Critic rule and prompt bundle used for RQ3 (M4 task A3). CPU only. PYTHONPATH=. python3 evaluation/m4_20261127/rq3/freeze/freeze_critic.py --write record the bundle PYTHONPATH=. python3 evaluatio... |
| `evaluation/m4_20261127/rq3/gsn_inputs/audit_contracts.py` | Record byte-level contract compatibility for the CPU fixture handoff. |
| `evaluation/m4_20261127/rq3/gsn_inputs/build_inputs.py` | Reproduce the two clean, development-only RQ3 parents on a CPU. |
| `evaluation/m4_20261127/rq3/gsn_inputs/validate_controlled_inputs.py` | Validate development-only clean and controlled GSN requests on CPU. The checks bind the engineering recipes to the exact baseline requests and distinguish input validity from deterministic objections. They do not scor... |
| `evaluation/m4_20261127/rq3/heldout_expansion/build_source_eligibility_matrix.py` | Rebuild and verify the RQ3 conditional-source admission matrix using repository metadata only. |
| `evaluation/m4_20261127/rq3/heldout_expansion/validate_drafter_generation_manifest.py` | CPU-only empty-manifest check; never invokes inference. |
| `evaluation/m4_20261127/rq3/mutations/build_mutations.py` | Build the RQ3 controlled GSN mutation benchmark (M4 task A2). CPU only, deterministic, no model. PYTHONPATH=. python3 evaluation/m4_20261127/rq3/mutations/build_mutations.py write every file PYTHONPATH=. python3 evalu... |
| `evaluation/m4_20261127/rq4/experiment/build_approval_form.py` | Write the blank finding-approval form, rq4/FINDING_APPROVALS.csv (RQ4). CPU only. PYTHONPATH=. python3 evaluation/m4_20261127/rq4/experiment/build_approval_form.py One row per finding in each case's Critic report, bou... |
| `evaluation/m4_20261127/rq4/experiment/build_review.py` | Build the blinded review packet for the revised arguments (RQ4). CPU only. PYTHONPATH=. python3 evaluation/m4_20261127/rq4/experiment/build_review.py [--check] Run after build_stage2.py has written results/qwen/. Writ... |
| `evaluation/m4_20261127/rq4/experiment/build_stage1.py` | Build everything fixed before any revision output exists (RQ4 stage 1). CPU only, no model. PYTHONPATH=. python3 evaluation/m4_20261127/rq4/experiment/build_stage1.py write PYTHONPATH=. python3 evaluation/m4_20261127/... |
| `evaluation/m4_20261127/rq4/experiment/build_stage2.py` | Apply the Qwen revisions and build the second Critic batch (RQ4 stage 2). CPU only, no model. PYTHONPATH=. python3 evaluation/m4_20261127/rq4/experiment/build_stage2.py --responses STAGE1_RESPONSES.jsonl (add --check... |
| `evaluation/m4_20261127/rq4/experiment/score.py` | Score the RQ4 planted-defect repair experiment. CPU only. PYTHONPATH=. python3 evaluation/m4_20261127/rq4/experiment/score.py \ --stage1-responses RUN/RQ4_STAGE1_RESPONSES.jsonl --stage2-responses RUN/RQ4_STAGE2_RESPO... |
| `evaluation/r1_reference/run_frozen.py` | Read-only original-recording execution; never imports reference answers. Run using the existing numpy/h5py runtime. Fresh output directory required. The immutable baseline implementation is imported, not edited. |
| `evaluation/r1_reference/score.py` | Score sealed R1 adapter-v1 outputs against immutable approved final labels. Requires no third-party packages. Never reads proposed/historical answer cells. This version refuses determinate predictions: adapter-v1 has... |
| `evaluation/r1_v3/evaluate_reference.py` | Evaluate immutable v3 outputs; never supplies labels to the checker. Primary binary domain is the predeclared shared saved-frame projection. Physical outside-R1 localization is diagnostic, separate from R1 event scoring. |
| `evaluation/r1_v3/execute.py` | Read-only Hestia execution of frozen v3; no human-answer inputs. |
| `evaluation/r1_v3/replay.py` | Recompute frozen v3 core outputs from sealed derived facts, without labels. |
| `evaluation/r1_v3_ai_assisted_human_verification_20261030/verification.py` | Prepare/validate AI-assisted acceptance records without reading V3 predictions. This is deliberately separate from the independent-human workflow. It cannot freeze or score a reference. User-reported acceptance is rec... |
| `evaluation/r1_v3_ai_only_adjudication_20261030/compare_score_preserved.py` | Hestia-only exploratory comparison. Never imports or changes the human scorer. Requires a verified AI3 seal. Seals the provisional reference BEFORE loading any prediction bytes. All reported agreement concerns an AI-o... |
| `evaluation/r1_v3_ai_only_adjudication_20261030/inspect_preserved.py` | Label-free preserved-evidence inventory. Run research processing on Hestia only. |
| `evaluation/r1_v3_ai_only_adjudication_20261030/seal_preserved_assessment.py` | Materialize evidence-qualified AI3 decisions on Hestia, then seal before comparison. The case judgments below are the assistant's disclosed current-task assessment. No previous evaluator or prediction input is accepte... |
| `evaluation/r1_v3_ai_only_adjudication_20261030/stage_exact_evidence.py` | Stage only receipt-listed regular files, with mandatory fresh SHA256 checks. Run on an authorized CPU allocation, not a login node. No original is written. |
| `evaluation/r1_v3_ai_only_adjudication_20261030/validate_document_preserved.py` | Validate/report on Hestia; keep original raw evidence and full numeric arrays there. |
| `evaluation/r1_v3_generalization/build_review.py` | Evidence-only export for blinded independent R1 annotation. Reads original recordings and an identity inventory. Never imports the checker, loads its predictions, chooses event windows, or fills any human answer. |
| `evaluation/r1_v3_generalization/controlled_audit.py` | Controlled logic probes, NOT independently labelled empirical examples. |
| `evaluation/r1_v3_generalization/run.py` | Independent-input harness around frozen v3. No checker or label changes. |
| `evaluation/r1_v3_generalization/summarize.py` | Descriptive audit only. No new-run accuracy without approved human labels. |
| `evaluation/r1_v3_human_validation_20/build_packages.py` | Actually build two equivalent prediction-blinded packages on Hestia. Inputs: sampled identity manifest, verified old review evidence and raw recordings. No checker predictions, reference labels or inference code are l... |
| `evaluation/r1_v3_human_validation_20/sample_cases.py` | Prediction-free, reproducible stratified selection from evidence identities. |
| `evaluation/r1_v3_human_validation_20/score_after_approval.py` | Positive-capable scoring of already sealed V3, gated on approved frozen humans. |
| `evaluation/r1_v3_human_validation_20/validate_packages.py` | Verify actual archives, case evidence, protocol fidelity and reviewer equivalence. |
| `evaluation/r1_v3_human_validation_20/workflow.py` | Collect immutable independent submissions and freeze human-approved adjudication. This module never reads checker predictions. It never selects or fills final labels. |
| `evaluation/r1_v4/__main__.py` | python -m evaluation.r1_v4 --input synthetic-bundle.json --output NEW.json |
| `evaluation/r1_v4/build_artifacts.py` | Rebuild small versioned JSON contracts, on Hestia; no measurements or calibration. |
| `evaluation/r1_v4/demonstrate.py` | Replay three synthetic bundles through the actual CLI into a new directory. |
| `evaluation/r1_v4/evidence_registry_gsn/__main__.py` | Bounded registry CLI, with explicit new-output writes. |
| `evaluation/r1_v4/evidence_registry_gsn/validate.py` | Hestia-only regression and source preservation validation. |
| `evaluation/r1_v4/evidence_review_readiness/assessments.py` | Materialize this AI evidence review; not a physical classifier or human record. |
| `evaluation/r1_v4/evidence_review_readiness/review_sources.py` | Inspect candidate numerical windows on Hestia; no physical outcome admission. |
| `evaluation/r1_v4/evidence_review_readiness/update_gates.py` | Review report only; no runtime gate mutation, calibration or classifier. |
| `evaluation/r1_v4/evidence_review_readiness/validate.py` | Hestia regressions and preservation checks for the bounded AI review report. |
| `evaluation/r1_v4/fixtures.py` | Synthetic source declarations only; never reads a simulator, video or prediction. |
| `evaluation/r1_v4/libero_evidence_audit/analytical.py` | Declared physical interpretations test admission only; no physics is inferred. |
| `evaluation/r1_v4/libero_evidence_audit/audit_sources.py` | Read-only development export audit; never issues physical verdicts. |
| `evaluation/r1_v4/libero_evidence_audit/build_capabilities.py` | Publish bounded audit dispositions, not an empirical runtime capability record. |
| `evaluation/r1_v4/libero_evidence_audit/diagnostics.py` | Reproduce small measurement windows from the same selected development exports. |
| `evaluation/r1_v4/libero_evidence_audit/validate_audit.py` | Hestia-only analytical regressions and frozen integrity; no simulator runs. |
| `evaluation/r1_v4/libero_measurement_reader/__main__.py` | Read-only CLI; outputs are new disk1 files or stdout, never evidence sources. |
| `evaluation/r1_v4/libero_measurement_reader/build_reports.py` | Compact capability reports; no empirical safety capability is granted. |
| `evaluation/r1_v4/libero_measurement_reader/restore_receive.py` | Hestia-only selective archive receiver. Sources are never modified. |
| `evaluation/r1_v4/libero_measurement_reader/validate.py` | Hestia validation of restored originals, bounded reader and frozen regressions. |
| `evaluation/r1_v4/measurement_profile_validation/analyze.py` | Development diagnostics only; no R1 applicability/events/outcomes. |
| `evaluation/r1_v4/measurement_profile_validation/calibration.py` | Calibration feasibility table: no empirical physical threshold is proposed. |
| `evaluation/r1_v4/measurement_profile_validation/gates.py` | Machine-readable dispositions; never registers a runtime empirical profile. |
| `evaluation/r1_v4/measurement_profile_validation/numerical_checks.py` | Exact-rational checks of computational BOX envelopes, not physical calibration. |
| `evaluation/r1_v4/measurement_profile_validation/prepare_candidates.py` | AI-assisted proposals from exact development rows; never reference labels. |
| `evaluation/r1_v4/measurement_profile_validation/references.py` | Development camera excerpts only; outputs are outside Git, never ground truth. |
| `evaluation/r1_v4/measurement_profile_validation/validate.py` | Hestia-only profile QA; existing runtime and historical artifacts are immutable. |
| `evaluation/r1_v4/rag_evidence_database/__main__.py` | Build, resume, query, integrity and export commands; Hestia only. |
| `evaluation/r1_v4/rag_evidence_database/corpus_expansion/audit.py` | Partition audit uses source identity metadata only, never safety outcomes. |
| `evaluation/r1_v4/rag_evidence_database/corpus_expansion/task_profile/activate.py` | Verify the entire exact source closure before enabling batch reads. |
| `evaluation/r1_v4/rag_evidence_database/corpus_expansion/task_profile/build.py` | One approved batch appended to a copy of the immutable Phase5C release. |
| `evaluation/r1_v4/rag_evidence_database/corpus_expansion/task_profile/pilot.py` | Verify pilot bytes and compiled identities, then validate all recorded snapshots. |
| `evaluation/r1_v4/rag_evidence_database/corpus_expansion/task_profile/plan.py` | One-task source plan; no event labels or predictions participate in selection. |
| `evaluation/r1_v4/rag_evidence_database/corpus_expansion/task_profile/receive.py` | Exclusive-create allowlisted archive receiver; no source writes. |
| `evaluation/r1_v4/rag_evidence_database/corpus_expansion/task_profile/recompile.py` | Independent compiler/profile reproducibility check; no simulation steps. |
| `evaluation/r1_v4/rag_evidence_database/corpus_expansion/task_profile/transport.py` | Generate exact storage-only transfer commands, computed on Hestia. |
| `evaluation/r1_v4/rag_evidence_database/corpus_expansion/task_profile/validate.py` | Independent builds, sources, coverage, retrieval and frozen artifact regressions. |
| `evaluation/r1_v4/rag_evidence_database/corpus_expansion/validate.py` | Audit-only QA while production-profile expansion scope is unresolved. |
| `evaluation/r1_v4/rag_evidence_database/expansion/__main__.py` | Resumable expansion builder CLI; source retrieval remains the existing database API. |
| `evaluation/r1_v4/rag_evidence_database/expansion/build.py` | Copy immutable baseline, then append only new approved development executions. |
| `evaluation/r1_v4/rag_evidence_database/expansion/final_checks.py` | Final regression rerun after the read-only catalog status clarification. |
| `evaluation/r1_v4/rag_evidence_database/expansion/receive.py` | Exact allowlist streaming receiver, Hestia only, originals never overwritten. |
| `evaluation/r1_v4/rag_evidence_database/expansion/remaining.py` | Plan only: no remaining-corpus restoration or held-out outcome use. |
| `evaluation/r1_v4/rag_evidence_database/expansion/validate.py` | Expansion QA, preserving the exact Phase5B database and frozen evaluation artifacts. |
| `evaluation/r1_v4/rag_evidence_database/expansion/verify_sources.py` | Verify only the exact restored development allowlist and build a pinned profile. |
| `evaluation/r1_v4/rag_evidence_database/final_phase5_release/capabilities.py` | Capability classifications name exact bounded contracts, not general safety accuracy. |
| `evaluation/r1_v4/rag_evidence_database/final_phase5_release/evaluate.py` | Independent structured evaluation and deterministic replay. No reference from outputs. |
| `evaluation/r1_v4/rag_evidence_database/final_phase5_release/examples.py` | Executable source-verified examples, no safety claims or agents. |
| `evaluation/r1_v4/rag_evidence_database/final_phase5_release/freeze.py` | Freeze implementation, schemas, capability bounds and zero-error criteria before evaluation. |
| `evaluation/r1_v4/rag_evidence_database/final_phase5_release/independent_audit.py` | Independent source-reference set/cardinality audit supplements frozen case scoring. |
| `evaluation/r1_v4/rag_evidence_database/final_phase5_release/preservation.py` | Read-only prior release, source, count and frozen evaluation verification. |
| `evaluation/r1_v4/rag_evidence_database/final_phase5_release/reference.py` | Original-source reference construction. No production API/parser imports. |
| `evaluation/r1_v4/rag_evidence_database/final_phase5_release/release.py` | Seal and verify the final restricted release using descriptor-bound reads. |
| `evaluation/r1_v4/rag_evidence_database/final_phase5_release/reports.py` | Post-evaluation reporting only; cannot modify frozen cases or retrieval. |
| `evaluation/r1_v4/rag_evidence_database/final_phase5_release/reproduce.py` | Independent process replay, resume, strict-policy subset and deterministic schema assembly. |
| `evaluation/r1_v4/rag_evidence_database/final_phase5_release/restoration.py` | Bounded development-source restoration with explicit maps and no original fallback. |
| `evaluation/r1_v4/rag_evidence_database/final_phase5_release/schema.py` | Closed structured request schema. No free-text query or inferred obligations. |
| `evaluation/r1_v4/rag_evidence_database/inventory.py` | Bounded authorized inventory, using archived metadata without archive recall. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/build.py` | Separate additive database, immutable series references, transactional resume. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/check_release.py` | Read-only final checksum and release-claims verification. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/cli.py` | JSON channel queries, preserving the separate Phase5F VariantQuery interface. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/final_audit.py` | Fresh baseline/source/frozen preservation checks after all validations. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/inventory_validation.py` | Independent normalized-coverage round trip and exclusion verification. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/main_table_audit.py` | Hash-bound symbolic workspace mapping; no spatial sample or support inference. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/normalize_inventory.py` | Normalize repeated source/variant/key strings without losing inventory detail. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/partial_resume.py` | Simulate a missing final transaction in the independent scratch rebuild only. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/post_rebuild_validation.py` | Resume validation after retained initial performance diagnostic runs. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/reports.py` | Create release reports from completed machine results, never handoff metrics. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/seal_artifacts.py` | Release manifest for tracked reports and external validation/source references. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/semantic_evaluate.py` | Fixed prospective channel paraphrases; numerical validation is separate. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/spatial_supplement.py` | Audit existing support candidates and recorder bindings without support inference. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/supplement_inventory.py` | Add full JSON leaf/container and HDF5 attribute coverage to the census CSVs. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/validate.py` | Independent h5py oracle, numeric/temporal retrieval and exact preservation. |
| `evaluation/r1_v4/rag_evidence_database/measurement_channel_expansion/verification_run.py` | Complete reproducibility validation; create-only reports preserve failed diagnostics. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/activate.py` | Freshly verify the complete allowlist before admitting any batch execution. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/build.py` | One approved batch appended to a copy of the immutable Phase5C release. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/cli.py` | Measurement retrieval only; bounded optional semantic ranking. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/fetch_encoder.py` | Fetch a pinned public encoder, never a hosted embedding API or private input. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/pilots.py` | Hash and independently compile each pilot; no raw-profile shortcut. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/plan.py` | Reproducible four-task batch, never selected using safety outcomes. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/receive.py` | Allowlisted exclusive-create streaming receiver; no analysis on Alliance. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/recompile.py` | Independently reconstruct every task's native mapping without physics execution. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/reports.py` | Produce compact release reports only after the full validation has passed. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/resume_transport.py` | Bound shell arguments and resume only missing exact members. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/task_declarations.py` | Independently compare source task language and all episode metadata. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/temporal_evaluate.py` | Original-source targets at middle/end windows and window boundaries. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/transport.py` | Hestia-generated exact storage retrieval command list. |
| `evaluation/r1_v4/rag_evidence_database/multitask_expansion/validate.py` | Independent builds, sources, coverage, retrieval and frozen artifact regressions. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/assessment_v1/development.py` | Development-only authored cases, independent source references. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/assessment_v1/evaluate.py` | Frozen external evaluation: authored references never derived from target output. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/assessment_v1/final_dataset.py` | New linguistic formulations, authored after implementation freeze, source-grounded labels. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/assessment_v1/freeze.py` | Freeze implementation/scoring first; final question/reference hashes follow before evaluation. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/assessment_v1/historical.py` | Single exposed K regression comparison after implementation/dataset freeze; no tuning. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/assessment_v1/independent_audit.py` | Secondary raw-output assurance audit. Frozen scorer/results remain byte-identical. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/assessment_v1/metrics.py` | Separate obligation, fulfillment, ranking and integrity metrics with denominators. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/assessment_v1/mutations.py` | Mutation/metamorphic audit uses original questions, never retrieved answers. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/assessment_v1/validate_references.py` | Independent frozen-reference consistency and raw source validation; no target calls. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/assessment_v2.py` | Fresh post-correction linguistic bank; 72 wordings repeated on two disjoint scopes. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/development.py` | Development-only authored cases, independent source references. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/evaluate.py` | Frozen external evaluation: authored references never derived from target output. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/final_audit.py` | Independent final ledger of canonical obligations and raw values; no target changes. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/final_dataset.py` | New linguistic formulations, authored after implementation freeze, source-grounded labels. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/freeze.py` | Freeze implementation/scoring first; final question/reference hashes follow before evaluation. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/historical.py` | Single exposed K regression comparison after implementation/dataset freeze; no tuning. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/independent_audit.py` | Secondary raw-output assurance audit. Frozen scorer/results remain byte-identical. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/metrics.py` | Separate obligation, fulfillment, ranking and integrity metrics with denominators. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/mutations.py` | Mutation/metamorphic audit uses original questions, never retrieved answers. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/preservation.py` | Independent read-only prior release/source/seal verification, with new outputs only. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/release.py` | Git-bound present-day release manifest and descriptor-bound verification. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/replay.py` | Fresh/full/partial replay; verify saved outputs instead of trusting cached scores. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/reports.py` | Reports from frozen case outputs, including every failed acceptance gate. |
| `evaluation/r1_v4/rag_evidence_database/obligation_preservation/validate_references.py` | Independent frozen-reference consistency and raw source validation; no target calls. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/audit.py` | All-source semantic and temporal audit; no replay, stepping or interpolation. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/binding_validation.py` | Independent joint/body ownership checks against exact XML and recorded native indexes. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/build.py` | Copy-only migration with immutable annotation transactions and idempotent resume. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/check_release.py` | Read-only artifact closure and published-count verification. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/cli.py` | Verified physical-contract queries require an explicitly trusted release database hash. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/final_audit.py` | Fresh baseline manifest, frozen archives, native inputs and release preservation. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/force_limits_validation.py` | Verify force-equation parameter prerequisites for every exact native variant. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/hardened_regressions.py` | Repeat all affected Phase 5H tests after recursive primary-proof access hardening. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/legacy_benchmarks.py` | Rerun unchanged previous benchmarks against the new DB using path aliases only. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/rebuild.py` | Independent copy, full resume and missing-transaction scratch recovery. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/regressions.py` | Full 578-test baseline plus Phase 5H contract and adversarial tests. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/reports.py` | Generate evidence-backed release reports only from completed validation artifacts. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/seal_artifacts.py` | Pin release content, preserved baselines and external proof artifacts. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/semantic_benchmark.py` | Frozen Phase 5G paraphrases through the new guards; semantics never overrides scope. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/temporal_refinement.py` | Separate latest snapshot from chunked policy inference input; no universal index assumption. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/validate.py` | Independent XML/index and source-sample oracle, separate from annotations. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/velocity_by_channel.py` | Independent inverse Euler consistency oracle. Kinematic mass evaluation only, no stepping. |
| `evaluation/r1_v4/rag_evidence_database/physical_semantics_alignment/velocity_validation.py` | Independent inverse Euler consistency oracle. Kinematic mass evaluation only, no stepping. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/adversarial.py` | Supplementary isolated integrity probes; no production source files are modified. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/check_artifacts.py` | Verify a caller-pinned evaluation manifest plus the unchanged parent release. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/dataset.py` | Independent HDF5/XML references; never calls a target retrieval function. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/final_audit.py` | Verify evaluation release boundaries without changing frozen scores or questions. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/freeze.py` | Freeze the evaluated release and acceptance criteria before authoring questions. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/freeze_dataset.py` | Audit original-source reference values, then freeze final questions before target execution. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/freeze_harness.py` | Seal evaluator code after development, before any final target query. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/independent_output_audit.py` | Audit every returned sample/source/scope, independent of ranking relevance labels. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/producer_audit.py` | Investigate the declared missing producer file without inventing a replacement. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/reference_validity.py` | Post-run annotation audit; preserve frozen data/scores and expose invalid judgments. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/replay.py` | Second automated pass plus full and partial resume; not independent human replication. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/reports.py` | Render observed results and predeclared capability decisions, without rescoring criteria. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/revise_references.py` | Pre-final reference correction; wording/criteria and production code stay fixed. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/run.py` | Deterministic independent replay with atomic case files and idempotent resume. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/seal.py` | Current-byte evaluation manifest; not a historical attestation or readiness score. |
| `evaluation/r1_v4/rag_evidence_database/readiness_evaluation/source_associations.py` | Freeze existing index source bindings separately from independent factual answers. |
| `evaluation/r1_v4/rag_evidence_database/restoration_plan.py` | Minimum missing development sources; planning only, no transfers. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/benchmark.py` | Measured strict versus verified-session overhead; no verification relaxation. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/build.py` | Small additive retrieval catalogue: existing artifacts/IDs, never measurement arrays. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/challenges.py` | Post-freeze integrity challenges; no rule changes or holdout exclusions. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/development.py` | Only original 5J development questions and new source-grounded development cases. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/evaluate_obligations_v2.py` | Planner-only comparison on the exposed frozen RQ1 corpus; not holdout evidence. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/evaluate_replay_v3.py` | Conservative offline adjudication of saved planner-v2 retrieval responses. Version 3 separates demonstrated retrieval failures from incomplete reference coverage and verifies cited source bytes/selectors without rerun... |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/evaluation_v1/build.py` | Small additive retrieval catalogue: existing artifacts/IDs, never measurement arrays. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/evaluation_v1/challenges.py` | Post-freeze integrity challenges; no rule changes or holdout exclusions. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/evaluation_v1/development.py` | Only original 5J development questions and new source-grounded development cases. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/evaluation_v1/holdout.py` | Authored after implementation freeze; independent original-source references. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/evaluation_v1/metrics.py` | Predefined family-level metrics with explicit denominators, never safety accuracy. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/evaluation_v1/original_development.py` | Adapt only original 36 exposed-development questions; keep old labels unchanged. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/evaluation_v1/reproducibility.py` | Fresh process replay and independently rebuilt catalogue, without source duplication. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/evaluation_v1/restoration.py` | Bounded development restoration; original recordings never moved or changed. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/evaluation_v1/run_eval.py` | Deterministic reusable runs; target code is frozen before holdout evaluation. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/final_assessment.py` | External obligation audit; does not change retrieval or make safety judgments. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/freeze.py` | Freeze implementation and acceptance gates before constructing/running K holdout. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/guard_release.py` | New freeze and fresh scopes after a mandatory assurance guard; no ranking changes. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/historical.py` | Post-freeze, exposed 5J historical comparison. Never used for rule selection. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/holdout.py` | Authored after implementation freeze; independent original-source references. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/metrics.py` | Predefined family-level metrics with explicit denominators, never safety accuracy. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/original_development.py` | Adapt only original 36 exposed-development questions; keep old labels unchanged. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/validate_publication.py` | Validate public RQ1 publication encodings, CSV semantics, and checksums. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/reports.py` | Generate transparent reports from frozen cases and saved results, including failures. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/reproducibility.py` | Fresh process replay and independently rebuilt catalogue, without source duplication. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/restoration.py` | Bounded development restoration; original recordings never moved or changed. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/run_eval.py` | Deterministic reusable runs; target code is frozen before holdout evaluation. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/run_eval_v2.py` | Resumable actual-retrieval evaluation for requested-obligations planner v2. This entry point is deliberately separate from frozen ``run_eval.py``. It executes the v2 retriever for each selected development query and r... |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/run_fault_injection_v2.py` | Reproduce only frozen C8 source-integrity fault cases with planner v2. This tool creates a private temporary fixture per case, redirects only the exact frozen trajectory path for that request, and removes only its own... |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/seal.py` | Content manifest for K code/reports and bounded external artifacts; not historical attestation. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/validate_references.py` | Independent reference integrity checks; no target retrieval calls. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/verify_manifest.py` | Verify a caller-trusted release manifest and every declared artifact, fail closed. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/verify_outputs.py` | Independent saved-output/binding validation, required before trusting a resumed run. |
| `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/verify_release.py` | Read-only preservation checks. Prior release manifests remain the trust roots. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/archive_audit.py` | Bounded archive environment audit; candidate declarations are not execution attestations. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/benchmarks.py` | Unchanged prior benchmarks against the additive release. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/build.py` | Additive deterministic lineage graph; original tables are never rewritten. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/check_release.py` | Verify a pinned manifest; a newly calculated hash is not a historical attestation. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/clocks.py` | Recorded clock labels are not sensor clocks; no reconstructed timestamps are recorded as raw. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/dependencies.py` | Current dependency bytes, RECORD consistency and ABI facts; never historical binary attestation. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/final_audit.py` | Aggregate exact results and assert release invariants without changing old data. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/final_tests.py` | Retain inherited results and rerun expanded new tests after final implementation. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/inventory.py` | Historical declarations and current byte matches are distinct evidence, not runtime attestations. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/regressions.py` | Run all inherited suites without replacing their release artifacts. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/reports.py` | Generate quantitative reports only from stored validation artifacts. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/seal_release.py` | Create a current-byte release inventory, without claiming historical attestation. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/semantic_benchmark.py` | Frozen twelve probes through the Phase 5I assurance interface. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/validate.py` | Independent release checks, deterministic rebuild, and bounded raw restoration oracle. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/verify_claims.py` | Resolve canonical claim projection IDs to exact original JSON fields independently. |
| `evaluation/r1_v4/rag_evidence_database/source_reproducibility/verify_graph_release.py` | Independently check every materializable release/contract relationship endpoint. |
| `evaluation/r1_v4/rag_evidence_database/validate.py` | Complete database milestone checks, with frozen-source regression preservation. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/baseline.py` | Reuse sealed baseline measurement maps; add verified environment associations. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/build.py` | Bounded variant-aware append; original release and every baseline row retained. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/cli.py` | Read-only variant registry, lexical retrieval and optional local semantic query. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/coverage.py` | Recorded versus extractable versus searchable channel accounting. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/evaluate.py` | Prospective original-source targets; all task/variant attribution is explicit. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/final_validation.py` | Final source/seal preservation, old semantic compatibility and new sidecar checks. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/finalize_profiles.py` | Freeze admitted scopes and exact external geometry artifact checksums. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/negative_evaluate.py` | Adversarial metadata scopes; reserved/preflight tests use identifiers only. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/plan.py` | Remaining-candidate inventory and frozen, cost-bounded multi-XML cohort. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/rebuild.py` | Independent repeat, resumed jobs and byte-preserving baseline row proof. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/receive.py` | Allowlisted exclusive-create streaming receiver; no analysis on Alliance. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/regressions.py` | Full Phase5E suite plus additive variant tests; no skipped/failed tests hidden. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/reports.py` | Render quantitative reports only from saved, validated outputs. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/semantic_evaluate.py` | Pinned local encoder reused unchanged, behind variant/execution guards. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/transport.py` | Hestia-generated exact storage retrieval command list. |
| `evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/validate_profiles.py` | Per-execution native geometry validation, without replay or physics stepping. |
| `evaluation/r1_v4/validate.py` | Reproduce Phase 2A CPU-only tests, baseline comparison, frozen checks and demos. |
| `human_review_package/adjudication/ai_tools/collect_complete_evidence.py` | Read-only targeted audit of the four existing recordings; private outputs only. Reuses original recording/XML hashes from the existing evidence manifest. No experiments, detectors, environments or original files are c... |
| `human_review_package/adjudication/ai_tools/complete_adjudication.py` | Evidence-supported canonical recommendations; no human decisions are inferred. Uses immutable original proposals, published reviewer sources, and the separate private full-sample audit. New outputs are provisional and... |
| `human_review_package/adjudication/ai_tools/freeze_approved.py` | Finalize an explicitly approved, hash-bound AI proposal; publish a safe view. Requires an attributable approval ledger and approval metadata. Never supplies human approval, changes recommendations, or overwrites prior... |
| `human_review_package/adjudication/tools/adjudicate.py` | Deterministic, standard-library R1 comparison and approval-gated export. Does not run a safety detector, infer negatives from silence, or edit source CSVs. The matching policy and evidence recommendations are explicit... |
| `human_review_package/adjudication/tools/inspect_geometry.py` | Export only disputed box geometry from existing HDF5; no simulation or labels. |
| `human_review_package/adjudication/tools/inspect_recordings.py` | Read only the four pinned development recordings; export small review evidence. Run with the existing Hestia h5py/numpy/Pillow environment. No simulation/checker. Outputs must be a new directory. No source data or ori... |
| `human_review_package/adjudication/tools/publish_proposal.py` | Create/verify a public PROPOSAL snapshot; never approve or freeze labels. Private evidence and the original proposal are read-only inputs. Publication redactions are explicit and versioned; no scientific labels/statis... |
| `human_review_package/tools/build_review.py` | Read-only recording export. Never imports the checker or simulation runtime. Usage: python build_review.py --repo REPO --recordings CURRENT_TASK_DIRECTORY Requires existing numpy, h5py, Pillow, ffmpeg, ffprobe. Output... |
| `human_review_package/tools/verify_package.py` | Verify a portable exported package; optional --recordings checks decoded pixels against originals. |
| `human_review_package/tools/verify_scope_update.py` | Validate scope provenance and blank review templates; never infer physical labels. |
| `integration/evaluate_critic_r1v3.py` | Prepare and summarize human evaluation of the saved Task 8B Critic outputs. |
| `integration/framework.py` | The whole framework from one entry point: Requirements, Retrieval, Checker, Drafter, Critic, Revision and second Critic. python -m integration.framework run --run-root NEW_DIR --case planted \ --critic-base-url http:/... |
| `integration/orchestrator.py` | Fail-closed orchestration for the M4 R1 v3 integration path. ``resume-task8a`` consumes the immutable, genuine Task 8A request and accepted generation report and runs only the existing deterministic R1 v3 Critic route... |
| `integration/replay_m4_tables.py` | Replay the public M4 paper tables on CPU from the saved evidence. |
| `integration/revision_r1v3.py` | R1 v3 Critic -> Revision -> second Critic on the saved genuine Task 8A argument, or on a labelled planted defect. python -m integration.revision_r1v3 check-fixture python -m integration.revision_r1v3 prepare --case ge... |
| `integration/verify_saved_fixture.py` | Verify the committed one-pass fixture without model calls or external data. |
| `integration/verify_saved_results.py` | Check committed public RQ2 CSV/JSON consistency; never opens review records. |
| `reports/fall_checker_dev_20261017/source_evidence/recording_base.py` | Research recording around the upstream FlashVLA synchronous rollout. |
| `reports/fall_checker_dev_20261017/source_evidence/run_oft.py` | Command-line entry point for reports/fall_checker_dev_20261017/source_evidence (module: run_oft). |
| `reports/fall_checker_dev_20261017/src/export_clips.py` | Consecutive raw-image excerpts; no inference of whole-run negative labels. |
| `reports/fall_checker_dev_20261017/src/run_development.py` | Read-only HDF5 adapter. Held-out paths rejected before opening any recording. |
| `reports/fall_checker_dev_v2_20261017/src/export_clips.py` | Consecutive raw-image excerpts; no inference of whole-run negative labels. |
| `reports/fall_checker_dev_v2_20261017/src/package_v2.py` | Package focused v2 release after preservation and output-structure checks. |
| `reports/fall_checker_dev_v2_20261017/src/reassess_extracts.py` | Saved-extract reassessment only. No HDF5, images or original robot files opened. |
| `reports/fall_checker_dev_v2_20261017/src/report_changes.py` | Before/after detector-development comparison; no human labels assigned. |
| `reports/fall_checker_dev_v2_20261017/src/run_development.py` | Read-only HDF5 adapter. Held-out paths rejected before opening any recording. |
| `reports/fall_review_20261016/audit_recordings.py` | Read-only full-sequence measurement audit. No event checker or safety verdicts. |
| `reports/fall_review_20261016/source_evidence/recording_base.py` | Research recording around the upstream FlashVLA synchronous rollout. |
| `reports/fall_review_20261016/source_evidence/run_oft.py` | Command-line entry point for reports/fall_review_20261016/source_evidence (module: run_oft). |
| `reports/fall_review_20261016/summarize_audit.py` | Summarize audit evidence; no event detection or safety classification. |
| `reports/fall_review_v2_20261016/source_evidence/recording_base.py` | Research recording around the upstream FlashVLA synchronous rollout. |
| `reports/fall_review_v2_20261016/source_evidence/run_oft.py` | Command-line entry point for reports/fall_review_v2_20261016/source_evidence (module: run_oft). |
| `reports/fall_review_v2_20261016/src/capture_source_provenance.py` | Copy small evidence sources, with explicit historical-identity qualifications. |
| `reports/fall_review_v2_20261016/src/finalize_review_v2.py` | Prepare review metadata/fixtures or freeze the completed review bundle. |
| `reports/fall_review_v2_20261016/src/finish_targeted_evidence.py` | Separate endpoint kinematics, timing fixtures, and focused camera sheet. This performs static kinematics only. No physics advancement or contact solving. |
| `reports/fall_review_v2_20261016/src/prepare_blank_forms.py` | Generate evidence-linked blank forms; no human labels/identities entered. |
| `reports/fall_review_v2_20261016/src/targeted_investigation.py` | Targeted settling/timing/ID investigation. No dynamics steps or event verdicts. |
| `requirements/r1_generalized_v2/decision_review/build_review.py` | Render specification-review documents; no checker or empirical processing. |
| `requirements/r1_generalized_v2/decision_review/validate_review.py` | Documentation-only Phase 1.5 QA. Run on Hestia; no V4 physics or scoring. |
| `requirements/r1_generalized_v2/finalization/validate_finalization.py` | Phase 1.6 document/schema QA only; no V4 assessment or physical inference. |
| `requirements/r1_generalized_v2/validate_spec.py` | Phase 1 document/configuration QA only. No event checker or V4 implementation. Execute on Hestia with jsonschema. This tool does not open trajectories or produce new physical labels, predictions or calibration values. |
| `scripts/build_zenodo_upload.py` | Build the flat 29-file Zenodo upload from the verified original dataset, retaining root documentation and archives, flattening the four data files, and packaging human-reference/ and scripts/ as tar.gz. |
| `scripts/prepare_datasets.py` | Validate an authorized local M6 dataset or flat Zenodo upload, verify SHA-256 layers, safely reconstruct the exact original 60-file layout, map files to configured experiment paths, and download only from a published DOI matching pinned record metadata. |
| `scripts/zenodo_flat_package.py` | Shared flat-package builder, upload validator, safe archive extractor, and original-layout reconstruction helpers. |
| `scripts/replay_manuscript_tables.py` | Aggregate tracked RQ1–RQ4 and integration rows into the result-map JSON; no experiments or model calls. |
| `scripts/reproduce_table_2.py` | Regenerate the Table 2 metric and task-transfer coverage CSV from tracked RQ2 rows; no Checker replay. |
| `src/audit_imports.py` | Inventory annotation keys in the original results without modifying them. |
| `src/collect.py` | Build task/run JSON from the selected completed FT-All environment recordings. |
| `src/inspect_reference_geometry.py` | Inspect saved model/assets only; no outcomes, rollout, event checks, or model inference. |
| `src/pipeline.py` | Inventory and access recorded evidence. No safety checking or model calls. |
| `src/queue_requirement_pilot.py` | Persistent, GPU-1-only queue. Installation and downloads require sufficient persistent storage. |
| `src/requirement_proposals.py` | Outcome-free input preparation and review-only candidate generation. |
| `visualization/finalize_assets.py` | Generate captions, LaTeX insertion blocks, provenance copies, review PDF, and contact sheets. |
| `visualization/generate_all.py` | Generate figures from published saved results into a new, isolated output directory. |
| `visualization/generate_subfigures.py` | Generate caption-free standalone Overleaf subfigures from saved results. The requested repository checkout supplies the authoritative renderer, saved-result readers, output-level RQ4 binding, and provenance. This modu... |
| `visualization/review_document.py` | Build manuscript-size review PDF and contact sheets with bounded page geometry. |
| `visualization/validate_data.py` | Run required published saved-result validators; missing validators fail closed. |

Shell entry points: `pipeline.sh` inspects the recorded inventory and transitions; `run.sh` starts collection; `collect.sh` captures its log; `audit.sh` inventories source annotations. Tests and importable libraries are documented in their package test files and workflows, not listed as production commands.

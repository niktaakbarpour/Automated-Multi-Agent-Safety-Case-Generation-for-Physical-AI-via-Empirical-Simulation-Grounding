# Integrated Safety-Case Evidence-Grounding Robustness Evaluation

**Protocol:** `integrated-evidence-grounding-robustness/1.0.0`  
**Status:** frozen before the scored execution; full machine-readable case list and source hashes are in `PROTOCOL.json` and `MUTATION_MANIFEST.json`.

## Objective

Test whether unchanged deterministic validators detect controlled evidence-grounding, provenance, scope and argument-contract defects in the genuine Task 8A R1 v3 GSN argument, while accepting the unmodified argument and contract-permitted statement-only transformations.

## Parent and unit

The immutable parent is the genuine Task 8A request, accepted argument and generation report, bound to execution `libero_long_openvla_oft_task00_seed1000_trial000_cfafd9ddc3db`, generation run `c16c005e-be00-4d1f-9b20-74d10462511b`, five protected objects and frames 10–257. The generation report's embedded argument exactly matches the standalone argument. The original request hash and all Task 8A artifact checksums were verified before freezing. The parent has 135 context-only records, zero graph-eligible records and no admitted Checker assessments.

The independent unit is the single parent execution. Five graph-level variants per applicable family are correlated coverage probes on that execution, not independent samples. Request-level gap-removal and Checker-admission probes occur once. The total is 52 mutation cases in 12 families and six controls.

## Mutations and controls

Families M01–M12 cover (1) unsupported definite safety language, (2) a fabricated evidence ID, (3) promoting a genuine context-only record into a Solution citation, (4) execution identity, (5) protected-object identity, (6) temporal scope, (7) removal of a required evidence-gap row, (8) a fabricated Checker admission contract, (9) requirement version, (10) a broken GSN support edge, (11) reasoning provenance binding, and (12) a cross-object evidence citation. Each target field, expected outcome, expected first stage and expected diagnostic signal is fixed per case in `PROTOCOL.json`.

Controls are the unmodified parent and one meaning-preserving strategy paraphrase per protected object. Statement-only variants use the existing R1 v3 `argument-derivation` contract over the frozen accepted argument. No source record, observation, human judgment, Checker result or admission is created.

## Execution and scoring

The runner applies mutations to in-memory deep copies and executes the existing deterministic path. Request mutations go through `validate_request`. Argument mutations go through `validate_request` and `validate_argument`; variants that pass host validation continue through the supported `integration.handoff.build_critic_request` and `critic.r1v3.review` route with `NullLLM`. Statement-only test variants use the existing derivation input to preserve the original generation report and its completion trace. The scorer records the first rejecting/detecting stage and exact diagnostics. No model inference is called.

A mutation is detected only if its predeclared diagnostic signal appears; a rejection for an unrelated diagnostic is separately marked and does not count as detection. A control is accepted only if the CPU Critic completes without a finding. False rejection is rejected controls divided by six. Rates are exact case-coverage descriptions, with family counts and the single independent execution cluster shown. No confidence intervals or population-level estimates are produced.

## Stages and categories

Stages are Drafter request validation, Drafter argument validation, integrated handoff, Critic input validation and deterministic Critic rules. Rejection categories distinguish schema-level, semantic-contract, provenance, evidence-admission and unexpected/undetected outcomes. Model-backed Critic performance is outside scope.

## Known limits

One execution and one recurring graph template do not support generalization claims. The suite tests deterministic contract behavior, not truth of free-form reasoning or physical safety. Most mutations are deliberately direct and should be caught by existing guards. A lexical absolute-safety control reaches the Critic rules, but other prose and nuanced semantic claims may require human review or model review. Evidence provenance checks establish consistency with the request/manifest fields; this suite does not re-open the external trajectory or authenticate physical measurements.

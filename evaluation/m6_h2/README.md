# M6 H2 retrospective evidence replay

The public Task 7C scoring table identifies seven candidates among 18 executed
cases. Two other positive Checker predictions disagree with the reference.
Public aliases cannot establish a recording, measurement or witness binding.

The M4 RQ3 assessment route handles synthetic fixtures. The separate R1 v3
prospective policy requires independent evidence review. This M6 module
defines a proposed retrospective model comparison on exposed development
cases. It does not modify either policy or issue prospective assessments.
Confirm this study design with the coordinator before inference.

For the controlled comparison use the [retrospective commands](HESTIA.md#task-7c-retrospective-comparison).
T uses fixed argument templates. R adds derived frame observations. C also
exposes the sealed prediction as non-citable diagnostic context. Compare
target objections and control objections by execution. This design measures
sensitivity to prediction context. The effect of independently admitted
verdicts remains an open question.

## Inputs and use

From the repository root, run the following on the machine holding the original
Task 7C scoring directory. Set TASK7C_SOURCE to that private directory outside
the repository. No GPU or model credentials are needed for replay.

    python3 -m evaluation.m6_h2.admission --source "${TASK7C_SOURCE:?set TASK7C_SOURCE}"

The directory must contain the original bytes of COHORT_PREDICTIONS.csv,
PER_CASE_RESULTS.csv, PREDICTION_EVIDENCE.json.gz and PREDICTION_SEAL.json.
The digest pins come from the M4 RQ2 supplementary provenance. The pin on
PER_CASE_RESULTS.csv authenticates the original join of predictions to
references. No separate reviewer returns or manual case mapping are needed.
Regenerated recordings require a separately reviewed manifest.

Exit 2 indicates missing or invalid inputs. Without --source the command lists
requirements only. Exit 0 requires seven distinct source groups and recording
digests, full saved frame sequences and matching in-scope R1 fall intervals.
This replays derived facts. It does not reconstruct raw simulation trajectories.

## Downstream boundary

Keep replay(source) private. It returns a recording-indexed dictionary with
restricted identifiers. Use the original blinded case ID as the replay execution
ID, matching the Task 8C wrapper. Supply retrospective_witness(source, scope) with the
independently bound execution_id, recording_sha256, object_id, requirement_id,
requirement_version and monitored_interval from the generation input. The
returned row reports the first in-scope witness for private inspection only.
It is not admitted or sent to any model.
Do not include the scoring table, human labels or selection criteria in prompts.
T and R must omit the row. No prospective or production consumer should use it.

The independent admission route requires independently admitted assessments. Task 8C records
are marked development-only and cannot meet that requirement. A separate
retrospective protocol needs agreement before any model comparison on them.
Preselecting true positives limits inference to this subset. It cannot estimate
how the Critic responds to incorrect Checker verdicts.

## Seven neutral GSN request templates

From the checkout root with the Drafter and Checker dependencies installed:

    python3 -m evaluation.m6_h2.prepare_requests --output ~/M6-H2-templates

Choose a new directory outside Git. The seven slots are interchangeable.
Their synthetic IDs and hashes do not identify public aliases or recordings.
The builder validates the native R1 v3 request and inspects the model payload.
It retains all five protected objects and saved frames 10 through 257.
No retrieval is performed. All five outcomes remain insufficient_information.

To bind scopes locally after receiving the four original files:

    python3 -m evaluation.m6_h2.prepare_requests --source "${TASK7C_SOURCE:?}" --output ~/M6-H2-private

Keep this second directory private. Slots are assigned by recording digest,
never public row order. Only the execution ID and recording digest change.
Neither mode includes the witness, human labels or selection criteria.
Both produce test fixtures with placeholder provenance. Do not submit these
to a GPU runner or change the fixture flag. For empirical generation, obtain
the matching source packages or agree on a separate evidence-free baseline
with the coordinator. Replay alone does not supply retrieval provenance.

## Matched GSN plans for local preparation

    python3 -m evaluation.m6_h2.prepare_pairs --requests ~/M6-H2-templates --output ~/M6-H2-pairs

Each unchanged Task 2 fixture produces a control and a proposed M1-style
no-fall mutation. Only the statement at cream_cheese_1:G1 changes.
The control leaves the question open given the draft's evidence. The
mutation claims no fall across saved frames 10 to 257. The structured
outcome remains unresolved in both. This tests a prose change, not an
altered Checker result. No physical event has been verified by this step.

The plans directory contains only constructed plans. Keep private_key.json
out of prompts. It binds each plan to its request digest and role.
The seven slots repeat two distinct texts. They are for checking the
workflow only. Do not use them as independent observations, accepted
Drafter generations or GPU inputs. Rebuild from the actual accepted
arguments once available and check the target root on each one.

For scoring, distinguish objections to the planted claim from comments
about missing evidence. An unresolved control can still receive a rule
finding when supplied with a new fall witness. Count model findings
separately from deterministic findings.

## Offline T, R and C previews

    python3 -m evaluation.m6_h2.prepare_conditions --requests ~/M6-H2-templates --pairs ~/M6-H2-pairs --output ~/M6-H2-preview

The 14 plans yield 42 previews before repetitions. The builder checks the
private index against the original fixtures and regenerates each expected
plan before using it. The system prompt is the existing R1 v3 Critic prompt.
Only system.txt and the user string inside each row represent prompt text.
Keep the envelope, hashes, filenames, condition and answer key private.

* T shows the argument, requirement and scope without evidence or assessments.
* R adds retrieval gaps only. No retrieval has run on these fixtures.
* C adds Checker gaps and unavailable status only. No verdict is admitted.

These previews cannot measure H2. A real run needs accepted parent arguments,
matched retrieval records and a reviewed admission protocol. The retrospective
Task 7C replay row alone cannot satisfy the independent admission requirement
in the v3 prompt. Do not route these previews to the M4 runner.

See [HESTIA.md](HESTIA.md) for Task 5 rehearsal, preflight and scoring.

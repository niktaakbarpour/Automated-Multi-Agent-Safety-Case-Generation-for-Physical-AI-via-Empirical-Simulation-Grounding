# Task 9 Critic evaluation

Use this CPU procedure after receiving the saved Task 8B directory from
Hestia. The [GPU runbook](GPU_RUN_INSTRUCTIONS.md) covers model execution and
the manual approval gate. Keep the first reports, completed approval files,
manifests, revised arguments, and separate second-Critic outputs together.
Keep failed attempts in their original directories.

## Prepare the review

From the repository root, use the Python 3.12 client environment listed in the
GPU runbook. Set `RUNS` to the copied run directory, `EXECUTION_COMMIT` to the
full commit actually used on Hestia, and `EVALUATION` to a directory outside
`RUNS`. The repository needs that execution commit in its Git history.

```bash
python -m integration.evaluate_critic_r1v3 prepare \
  --run-root "$RUNS" --execution-commit "$EXECUTION_COMMIT" \
  --out-dir "$EVALUATION"
```

The script checks the recorded commit and tree, replays each Revision
manifest, and rechecks completed first and second Critic reports on CPU.
It requires each Revision run to use the same first report and approvals as
the initial case directory. The second Critic must match the revised
argument and the first Critic's model settings. The review packet lists files
and stage statuses, completed reports, relevant graph statements and the
evidence context, including the Critic's unresolved concerns. It checks the
pinned model and decoding settings, planned seeds, and the shared local
endpoint for each case. It tracks missing seeds, failures, and skipped
stages. The deterministic template baseline and its checked-in approval
are verified separately.

The genuine Task 8A case and the single planted defect stay separate. The
three seeds are repeat attempts on one planted defect. Keep retries in their
own directories. The packet has one first report per case and one second
report per successful second Critic call on an accepted revision. The completed RQ4 effectiveness
experiment uses its own inputs and scoring. Alex's
[RQ4 scorer](../../rq4/experiment/score.py) compares findings by object, node
and category. The Task 8B comparison uses that same identity through the
existing `followup` validator and retains the Revision status, actual model
inference status and scope checks for each attempt.

## Record human judgments

Use an individual copy of `REVIEW_FORM.blank.json`. Give the original
`REVIEW_PACKET.json` to each reviewer. Have reviewers complete their copies
separately before discussing differences. Use the packet's report and
finding IDs to match judgments to the correct stage. Keep individual
judgments and any reconciled copy.

Every completed report has a row, including reports with zero findings.
Read the complete graph, requirement, scope and evidence context. Use the
original Critic request and the revised argument if more detail is needed.
The plant is identified in the packet. This procedure is for the Task 8B
integration demonstration.

| Field | What to check |
|---|---|
| `finding_valid` | The stated objection follows from the graph and evidence available to the Critic. |
| `evidence_correct` | Cited evidence refers to the right execution, object and interval and supports the objection. Use `not_applicable` when the objection needs no citation. |
| `target_correct` | The finding names the right object and GSN node, or correctly addresses the execution conclusion. |
| `scope_correct` | The finding respects the requirement, execution, protected objects and frame window. |
| `unsupported_objection` | The objection relies on a claim, citation or inference the available evidence cannot support. |
| `actionable` | An in-scope correction can be made to the flagged statement using the permitted evidence. Record the judgment independently of any earlier Revision approval. |
| `missed_defects` | Count distinct defects the completed report missed. Use `0` only after checking the full graph. Use `"uncertain"` when a reliable count is unavailable. In the notes, give the object, node, problem and basis for any missed defect you identify. |
| `appropriate_abstention` | Judge whether leaving a concern unresolved was appropriate given the available evidence. Use `not_applicable` when there is no abstention to judge. |

Use `"yes"`, `"no"`, `"uncertain"`, or `"not_applicable"` for the categorical
fields. Leave unanswered values as `null`. Explain negative judgments and
uncertainty in the notes. An unsupported objection marked `"yes"` needs a
note too. Keep the IDs and hashes supplied by the script. Failed and missing
reports stay visible in the receipt and have no human score.

## Summarize after review

```bash
python -m integration.evaluate_critic_r1v3 summarize \
  --run-root "$RUNS" --execution-commit "$EXECUTION_COMMIT" \
  --review "$EVALUATION/REVIEW_FORM.completed.json" \
  --out "$EVALUATION/REVIEW_SUMMARY.json"
```

The command reloads the exact saved run and checks the form's packet and
report hashes. It preserves individual judgments and notes alongside their
object, GSN node and category. It counts judgments and unanswered fields per report. Compare
the first and second passes with the corresponding Revision manifest and
follow-up. Record whether the original defect persists, whether a new problem
appeared, and what remained unresolved. Report counts separately for the
genuine case and each planted attempt. Share the packet, completed form and
summary through the team's agreed channel. Human interpretation determines
whether an edit or a Critic decision is correct. The integration run leaves
the physical outcomes unresolved.

Run the CPU regression for this procedure with
`python -m unittest integration.tests.test_evaluate_critic_r1v3`.

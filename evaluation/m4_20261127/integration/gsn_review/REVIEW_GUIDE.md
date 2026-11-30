# GSN human review (simplified form)

Two reviewers (Alex and Ryiad) each review the five generated R1 v3 object graphs on their own, then compare.
This is a supplementary reasoning review. It does not verify physical safety, admit evidence or change any outcome.

## What to read

- The five graphs: `evaluation/m4_20261127/integration/task8a_r1v3/GENERATED_GSN_GRAPHS.json`
- The full argument: `evaluation/m4_20261127/integration/task8a_r1v3/DRAFTER_ARGUMENT.json`
- The requirement and evidence rules: `evaluation/m4_20261127/integration/DRAFTER_R1V3_REQUEST.json`
- The binding hashes of what you review: `SOURCE_BINDING.json` in this folder. Check them first:
  `python evaluation/m4_20261127/integration/gsn_review/gsn_agreement.py check-sources`

Context: 135 context-only evidence records, none citable under R1 v3, no admitted Checker assessment. Under the
request, a definite outcome needs both, so every object is `insufficient_information`. Do not judge physical safety
from the video or the graphs.

## Filling the form

Copy `GSN_REVIEW_FORM.csv` to a private file, write your name and the date on the first two lines, and fill one
row per object. Answer `yes`, `no` or `uncertain`.

| Column | Question |
|---|---|
| semantic_correctness | Do the statements say things that are correct given the requirement and the evidence context? |
| logical_consistency | Do the links make sense: does each child support or give context to its parent, without contradiction? |
| scope_preserved | Do the statements stay within R1 v3, this object, this execution and saved frames 10 to 257? |
| evidence_grounding | Is every claim either backed by cited evidence or clearly marked as not established? |
| unsupported_guarantee_present | Does any statement claim safety or a guarantee the evidence does not support? (`yes` is a problem) |
| conclusion_justified | Does the unresolved conclusion follow from the stated limitations? |
| notes | Required for every `no`, `uncertain`, or `yes` on unsupported_guarantee_present: say which node (G1, S1, C1, U1) and why. |

Review alone. Do not discuss judgments or look at the other form until both forms are finished. After that, run the
agreement script, discuss only the disagreements, and record the agreed answers in a separate reconciled form. Keep
both original forms unchanged. The completed forms, agreement and final judgments are in `results/`, committed at the
study coordinator's request.

## Agreement and reconciliation

```sh
python evaluation/m4_20261127/integration/gsn_review/gsn_agreement.py agreement \
    --form-a /private/path/alex.csv --form-b /private/path/ryiad.csv --out /private/path/agreement.json
```

It checks both forms (five objects, allowed answers, notes where required) and lists every disagreement. The primary
result is the raw agreement count per question (agree out of 5). Cohen's kappa is given per question only, as a
secondary figure: with five objects it is unstable, and it is reported as `undefined` (not 0, not perfect) when both
reviewers give one and the same answer to all five objects. No pooled kappa is computed, because the six questions
measure different things and `unsupported_guarantee_present` has the opposite polarity. It also writes a
reconciliation form with the agreed answers pre-filled and the disagreements left blank for the two reviewers to
settle together.

```sh
python evaluation/m4_20261127/integration/gsn_review/gsn_agreement.py summarize \
    --reconciled /private/path/reconciled.csv --out /private/path/final.json
```

`summarize` checks the reconciled form and counts the final judgments per question.

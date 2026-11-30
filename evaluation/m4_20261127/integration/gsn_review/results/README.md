# GSN human review: results

Supplementary reasoning review of the five generated R1 v3 GSN graphs (genuine Task 8A argument, run
`c16c005e-be00-4d1f-9b20-74d10462511b`), by two reviewers from the project team, Alex Hashemi and Mhd Ryiad
Almohamad Alelaioy, each reviewing independently before comparing. Committed at the study coordinator's request.

| File | Content |
|---|---|
| `GSN_REVIEW_Alex_Hashemi.csv` | Completed form, reviewer 1 |
| `GSN_REVIEW_Ryiad_Alelaioy.csv` | Completed form, reviewer 2 |
| `AGREEMENT.json` | Agreement computed by `../gsn_agreement.py agreement` from the two forms |
| `GSN_REVIEW_RECONCILED.csv` | Reconciled judgments (no disagreements, so identical to both forms) |
| `FINAL_JUDGMENTS.json` | Counts per question from `../gsn_agreement.py summarize` |

## Results

- Raw agreement: 5/5 for each of the six questions, 30/30 judgments overall. No disagreements to reconcile.
- Cohen's kappa: undefined for every question, because both reviewers gave one and the same answer to all five
  objects. Raw agreement is the primary measure; undefined is not 0 and not perfect agreement.
- Final judgments for all five graphs: semantically correct, logically consistent, scope preserved, evidence
  grounding adequate, no unsupported guarantee, and the `insufficient_information` conclusion justified.

## Limitations

Two reviewers from the project team (not independent of the work); five graphs built from the same statement
template, so the five objects are not independent items; a reasoning review only. It does not verify physical safety,
admit evidence or change any outcome.

## Reproduce

From the repository root:

```sh
python evaluation/m4_20261127/integration/gsn_review/gsn_agreement.py check-sources
python evaluation/m4_20261127/integration/gsn_review/gsn_agreement.py agreement \
    --form-a evaluation/m4_20261127/integration/gsn_review/results/GSN_REVIEW_Alex_Hashemi.csv \
    --form-b evaluation/m4_20261127/integration/gsn_review/results/GSN_REVIEW_Ryiad_Alelaioy.csv \
    --out /tmp/gsn-check/AGREEMENT.json
```

`test_gsn_agreement.py` also recomputes the agreement and final counts from the committed forms and checks them
against `AGREEMENT.json` and `FINAL_JUDGMENTS.json`.

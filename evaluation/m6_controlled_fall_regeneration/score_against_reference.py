"""Score Checker predictions against the approved controlled-fall reference.

CPU only. Run after run_frozen_checker.py. The reference join is a
confidential CSV kept on Hestia with one row per recording:

    seed,condition,reference_label[,case_id]

where condition is matched_sham or pulse_candidate and reference_label is
violation_observed or no_violation_observed_within_validated_coverage. Its
contents are not copied to the output; only aggregate counts are written.
Recordings without an executed prediction are counted in execution coverage
and excluded from the binary confusion matrix, as in Task 7C.

    python3 score_against_reference.py --predictions DIR/PREDICTIONS.json \
        --reference-join JOIN.csv --output NEW_DIR
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from common import new_output_dir, sha256_file, wilson_interval, write_new_json, write_sha256sums

POSITIVE_LABEL = "violation_observed"
NEGATIVE_LABEL = "no_violation_observed_within_validated_coverage"


def load_reference(path):
    with Path(path).open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    reference = {}
    for r in rows:
        label = r["reference_label"].strip()
        if label not in (POSITIVE_LABEL, NEGATIVE_LABEL):
            raise ValueError(f"unexpected reference label {label!r}")
        key = (int(r["seed"]), r["condition"].strip())
        if key in reference:
            raise ValueError(f"duplicate reference row for {key}")
        reference[key] = label
    if len(reference) != 20:
        raise ValueError(f"expected 20 reference rows, got {len(reference)}")
    return reference


def metric(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "value": numerator / denominator if denominator else None,
            "wilson_95": wilson_interval(numerator, denominator)}


def score(predictions, reference, which):
    rows = [p for p in predictions if p["set"] == which]
    tp = fp = tn = fn = 0
    unresolved = not_executed = 0
    for p in rows:
        truth = reference[(p["seed"], p["condition"])]
        if p["status"] != "EXECUTED":
            not_executed += 1
            continue
        if p["binary_prediction"] == "unresolved":
            unresolved += 1
            continue
        positive = p["binary_prediction"] == "positive"
        if truth == POSITIVE_LABEL:
            tp, fn = tp + positive, fn + (not positive)
        else:
            fp, tn = fp + positive, tn + (not positive)
    scored = tp + fp + tn + fn
    f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None
    return {"set": which, "recordings": len(rows), "executed": len(rows) - not_executed,
            "not_executed": not_executed, "executed_unresolved": unresolved, "scored": scored,
            "confusion": {"TP": tp, "FP": fp, "TN": tn, "FN": fn},
            "precision": metric(tp, tp + fp), "recall": metric(tp, tp + fn),
            "specificity": metric(tn, tn + fp), "accuracy": metric(tp + tn, scored),
            "f1": f1, "execution_coverage": metric(len(rows) - not_executed, len(rows)),
            "decision_coverage_among_executed": metric(scored, len(rows) - not_executed)}


def markdown(results):
    def fmt(m):
        if m["value"] is None:
            return f"{m['numerator']}/{m['denominator']} (n/a)"
        lo, hi = m["wilson_95"]
        return f"{m['numerator']}/{m['denominator']} = {100*m['value']:.1f}% [{100*lo:.0f}, {100*hi:.0f}]"
    lines = ["# Controlled-fall Checker scores", "",
             "Brackets are 95% Wilson intervals; recordings and conditions are clustered in matched groups, "
             "so the intervals understate uncertainty.", "",
             "| Measure | " + " | ".join(r["set"] for r in results) + " |",
             "|---|" + "---|" * len(results)]
    for key in ("execution_coverage", "decision_coverage_among_executed", "precision", "recall",
                "specificity", "accuracy"):
        lines.append(f"| {key} | " + " | ".join(fmt(r[key]) for r in results) + " |")
    lines.append("| F1 | " + " | ".join(f"{100*r['f1']:.1f}%" if r["f1"] is not None else "n/a"
                                          for r in results) + " |")
    lines.append("| TP/FP/TN/FN | " + " | ".join("{TP}/{FP}/{TN}/{FN}".format(**r["confusion"])
                                                 for r in results) + " |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--reference-join", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    predictions = json.loads(args.predictions.read_text())["predictions"]
    reference = load_reference(args.reference_join)
    sets = sorted({p["set"] for p in predictions})
    results = [score(predictions, reference, s) for s in sets]
    out = new_output_dir(args.output)
    write_new_json(out / "SCORES.json", {
        "schema_version": "m6-controlled-fall-scores-1.0",
        "predictions_sha256": sha256_file(args.predictions),
        "reference_join_sha256": sha256_file(args.reference_join),
        "reference_rows_copied": False, "results": results})
    (out / "SCORES.md").write_text(markdown(results))
    write_sha256sums(out)
    print(markdown(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())

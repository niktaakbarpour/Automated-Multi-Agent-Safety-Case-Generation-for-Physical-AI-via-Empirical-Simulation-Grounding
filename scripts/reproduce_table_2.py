"""Render manuscript Table 2 from the tracked, public RQ2 scoring rows."""

import csv
import sys

from integration.verify_saved_results import RQ2, retrospective, rows, truth


def main():
    retrospective_result = retrospective()
    metrics = retrospective_result["metrics"]
    output = csv.writer(sys.stdout, lineterminator="\n")
    output.writerow(("Controlled-fall evaluation", "Result"))
    output.writerow(("Executed cases", f"{retrospective_result['scored']}/{retrospective_result['cases']}"))
    for label, metric in (("Precision", "precision"), ("Recall", "recall_sensitivity"),
                          ("F1-score", "f1"), ("Accuracy", "accuracy")):
        value = metrics[metric]
        percent = 100 * value["numerator"] / value["denominator"]
        output.writerow((f"{label} (%)", f"{percent:.1f}"))

    applicable = [
        row for row in rows(RQ2 / "expanded_evaluation/CHECKER_CASE_RESULTS.csv")
        if row["population"] == "same_scene_generalization_60" and row["applicability"] == "applies"
    ]
    output.writerow(("Task-transfer evaluation", "Coverage"))
    for label, subset in (
        ("Same task", [row for row in applicable if row["benchmark_task_id"] == "0"]),
        ("Changed task", [row for row in applicable if row["benchmark_task_id"] != "0"]),
        ("Overall", applicable),
    ):
        count = sum(not truth(row["abstention"]) for row in subset)
        total = len(subset)
        percent = f"{100 * count / total:.1f}".removesuffix(".0")
        output.writerow((label, f"{count}/{total} ({percent}%)"))


if __name__ == "__main__":
    main()

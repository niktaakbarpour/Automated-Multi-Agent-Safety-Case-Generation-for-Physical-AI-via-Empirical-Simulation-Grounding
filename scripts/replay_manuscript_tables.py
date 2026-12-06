"""Aggregate tracked rows for the manuscript appendix without running experiments."""

from collections import Counter
import json
from pathlib import Path
from statistics import mean

from evaluation.r1_v4.rag_evidence_database.readiness_evaluation.metrics import summary
from evaluation.r1_v4.rag_evidence_database.retrieval_remediation.config import CHANNELS
from integration.verify_saved_results import RQ2, retrospective, rows, truth

ROOT = Path(__file__).resolve().parents[1]
M4 = RQ2.parent
RAG = ROOT / "evaluation/r1_v4/rag_evidence_database"


def json_lines(path):
    with path.open(encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def retrieval():
    historical = RAG / "readiness_evaluation"
    cases = {row["id"]: row for row in json_lines(historical / "EVALUATION_DATASET.jsonl")}
    final = [row for row in json_lines(historical / "RETRIEVAL_RESULTS.jsonl") if row["split"] == "final"]
    relevance = {}
    for mode in sorted({row["mode"] for row in final}):
        group = [row for row in final if row["mode"] == mode]
        result = summary(group, cases)
        complete = [row["assessment"]["complete_required_evidence"] for row in group if row["category"] == "C4"]
        relevance[mode] = {
            **{key: result[key] for key in ("relevance_denominator", "precision_at_1", "recall_at_20", "MRR",
                                            "required_abstentions", "correct_abstentions", "incorrect_abstentions")},
            "all_sources_retrieved": [sum(complete), len(complete)],
        }

    typed = [row["metrics"] for row in json_lines(
        RAG / "final_phase5_release/FINAL_EVALUATION_RESULTS.jsonl")]
    expected = [row for row in typed if row["expected_complete"]]
    structured = {
        "correct_status": [sum(row["status_correct"] for row in typed), len(typed)],
        "obligations": [sum(row[key] for row in expected) for key in ("mandatory_available", "mandatory_obligations")],
        "critical_rejections": [sum(row[key] for row in typed) for key in ("critical_rejected", "critical")],
        "false_complete": sum(row["false_complete"] for row in typed),
        "false_assurance": sum(row["false_assurance"] for row in typed),
        "errors": sum(len(row["errors"]) for row in typed),
    }

    holdout = RAG / "retrieval_remediation"
    cases = {row["id"]: row for row in json_lines(holdout / "FROZEN_HOLDOUT_DATASET.jsonl")}
    results = json_lines(holdout / "HOLDOUT_RETRIEVAL_RESULTS.jsonl")
    family = {}
    for mode in sorted({row["mode"] for row in results}):
        full = [row for row in results if row["mode"] == mode]
        common = [row for row in full if cases[row["case_id"]]["ranking_eligible"]
                  and set(cases[row["case_id"]]["expected_families"]) <= set(CHANNELS)]
        family[mode] = {}
        for name, group in (("full", full), ("common", common)):
            eligible = [row["metrics"] for row in group if row["metrics"]["eligible"]]
            multi = [row for row in group if cases[row["case_id"]]["multisource_eligible"]]
            family[mode][name] = {
                "n": len(eligible),
                **{key: mean(row[key] for row in eligible) for key in ("precision_at_1", "recall_at_5",
                                                                        "recall_at_20", "MRR")},
                "complete": [sum(row["metrics"]["complete_required_set"] for row in multi), len(multi)],
            }
    return {"T7": relevance, "T8": structured, "T9": family}


def checker():
    historical = json.loads((ROOT / "evaluation/r1_v3/results.json").read_text(encoding="utf-8"))
    counts = historical["counts"]
    calibration = rows(RQ2 / "R1_RESULTS.csv")
    expanded = rows(RQ2 / "expanded_evaluation/CHECKER_CASE_RESULTS.csv")
    transfer = [row for row in expanded if row["population"] == "same_scene_generalization_60"]
    same = [row for row in transfer if row["benchmark_task_id"] == "0"]
    changed = [row for row in transfer if row["benchmark_task_id"] != "0"]
    controlled = rows(RQ2 / "task7c_retrospective/SCORING_INPUTS_PUBLIC.csv")
    scored = retrospective()
    confusion = scored["confusion"]
    groups = len({row["matched_group"] for row in controlled})

    def coverage(group):
        applicable = [row for row in group if row["applicability"] == "applies"]
        abstained = sum(truth(row["abstention"]) for row in applicable)
        return {"runs": len({row["canonical_execution_id"] for row in group}), "units": len(group), "applicable": len(applicable), "not_applicable": len(group) - len(applicable),
                "determinate": len(applicable) - abstained, "abstained": abstained}

    return {
        "T11": {"development_runs": len({row["run_id"] for row in historical["cases"]}),
                "development_units": historical["total_units"], "calibration_units": len(calibration),
                "calibration_sources": len({row["canonical_source_id"] for row in calibration}),
                "same_task": coverage(same), "changed_task": coverage(changed),
                "controlled_reference": len(controlled), "retrospective_executed": scored["scored"]},
        "T13": {"groups": groups, "reference": Counter(row["reference_classification"] for row in controlled),
                "status": Counter(row["execution_status"] for row in controlled)},
        "T14": {**scored, "matched_groups": groups,
                "specificity_percent": 100 * confusion["TN"] / (confusion["TN"] + confusion["FP"]),
                "execution_coverage_percent": 100 * scored["scored"] / scored["cases"]},
        "T15": {"development": {"runs": len({row["run_id"] for row in historical["cases"]}),
                                 "units": historical["total_units"], "applicable": counts["applicable_reference"],
                                 "not_applicable": counts["non_applicable_reference"],
                                 "determinate": counts["outcome_determinate_applicable"],
                                 "abstained": counts["eligible_abstentions"]},
                "same_task": coverage(same), "changed_task": coverage(changed), "combined": coverage(transfer)},
    }


def supplementary():
    tables = M4 / "final_publication_20261202/tables"
    metrics = ("TP", "FP", "FN")
    rules = rows(tables / "E3_V2_RULE_CASE_RESULTS.csv")
    slots = [json.loads(row["all_corrected_metrics"]) for row in rows(tables / "E3_V2_RESPONSE_SLOTS.csv")]
    methods = {"rules_case": rules, **{name: [slot[name] for slot in slots]
               for name in ("deterministic_rules", "accepted_model_findings", "combined_accepted")}}
    result = {}
    for name, group in methods.items():
        tp, fp, fn = (sum(int(row[key]) for row in group) for key in metrics)
        result[name] = dict(TP=tp, FP=fp, FN=fn, precision=tp / (tp + fp), recall=tp / (tp + fn),
                            F1=2 * tp / (2 * tp + fp + fn))
    return result


def integration_objects():
    integration = M4 / "integration"
    package = json.loads((integration / "ORIGINAL_EXECUTION_EVIDENCE_PACKAGE.json").read_text(encoding="utf-8"))
    argument = json.loads((integration / "task8a_r1v3/DRAFTER_ARGUMENT.json").read_text(encoding="utf-8"))
    historical = json.loads((ROOT / "evaluation/r1_v3/results.json").read_text(encoding="utf-8"))
    execution = package["execution"]
    bundle = argument["argument_bundle"]
    assert bundle["execution_id"] == execution["execution_id"]
    interval = execution["monitoring_interval_saved_frames_inclusive"]
    cases = [row for row in historical["cases"] if row["run_id"] == execution["execution_id"]]
    reference = {row["canonical_object_id"]: row["reference_requirement"] for row in cases}
    checker = {row["object_id"]: row["classification"]
               for row in package["checker_assessment"]["object_assessments"]}
    outcome = bundle["execution_conclusion"]["object_outcomes"]
    assert set(execution["protected_objects"]) == set(reference) == set(checker) == set(outcome)
    assert all([int(row["review_start_frame"]), int(row["review_end_frame"])] == interval
               for row in reference.values())
    return {"frames": interval, "objects": [
        {"object": obj, "human": reference[obj]["interpretation"], "checker": checker[obj], "gsn": outcome[obj]}
        for obj in execution["protected_objects"]
    ]}


def main():
    data = {**retrieval(), **checker(), "T19": supplementary(), "T22": integration_objects()}
    print(json.dumps(data, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Rebuild the E4 source-indexed transfer-gate audit from frozen public artifacts.

This script reads frozen checker predictions, the source eligibility inventory,
the frozen exclusions, the prediction seal, and the R1 configuration. It never
reads reviewer packages, reference labels, or adjudication files.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
PREDICTIONS = ROOT / "evaluation/r1_v3_generalization/execution/predictions.json"
SEAL = ROOT / "evaluation/r1_v3_generalization/execution/PREDICTION_SEAL.json"
INVENTORY = ROOT / "evaluation/m4_20261127/rq2/expanded_evaluation/SOURCE_ELIGIBILITY_INVENTORY.csv"
EXCLUSIONS = ROOT / "evaluation/m4_20261127/rq2/expanded_evaluation/EXCLUSIONS.csv"
CONFIG = ROOT / "evaluation/r1_v3/config.json"
OUTPUT_CSV = OUT / "CASE_FAILURE_GATES.csv"
OUTPUT_REPORT = OUT / "VERIFICATION_REPORT.md"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def compact(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def main() -> None:
    expected_prediction_hash = json.loads(SEAL.read_text())["files"]["predictions.json"]
    actual_prediction_hash = sha256(PREDICTIONS)
    if actual_prediction_hash != expected_prediction_hash:
        raise SystemExit("frozen prediction hash does not match PREDICTION_SEAL.json")

    predictions = json.loads(PREDICTIONS.read_text())
    inventory_rows = read_csv(INVENTORY)
    exclusion_rows = read_csv(EXCLUSIONS)
    config = json.loads(CONFIG.read_text())

    cross_inventory = {
        r["canonical_execution_id"]: r
        for r in inventory_rows
        if r["source_partition"] == "cross_task_same_scene"
    }
    cross_predictions = [
        r for r in predictions if r.get("partition") == "cross_task_same_scene"
    ]
    pred_ids = {r.get("run_id") for r in cross_predictions}
    if pred_ids != set(cross_inventory):
        raise SystemExit("prediction/source inventory execution identities do not match")
    if len(cross_predictions) != 250 or len(cross_inventory) != 50:
        raise SystemExit("unexpected frozen cross-task cohort size")
    if config.get("requirement_version") != "r1-initial-table-support-v3-20261024":
        raise SystemExit("unexpected frozen R1 requirement version")

    fields = [
        "unit_level", "cohort", "canonical_execution_id", "source_group_id",
        "task_id", "benchmark_task_id", "scene_id_xml_sha256", "object_id",
        "requirement_id", "requirement_version", "source_partition",
        "evidence_path", "evidence_sha256", "evidence_integrity_status",
        "inventory_eligible", "checker_compatible", "decision_eligible",
        "applicability", "checker_decision", "abstention", "failure_stage_observed",
        "observed_code", "observed_reason", "evidence_sufficiency_observed",
        "requested_frame_start", "requested_frame_end", "applicable_observation_intervals",
        "evidence_namespace_observed", "initial_support_class_observed",
        "initial_support_chain_observed", "event_trace_summary", "failure_category_observed",
        "causal_hypothesis_not_verified", "mapping_gate_reason",
        "stage_count", "stage_denominator", "stage_percentage", "percentage_denominator_basis",
    ]
    output_rows: list[dict[str, str]] = []
    counts = Counter()
    source_groups = set()
    tasks = set()
    scenes = set()
    per_exec_objects: dict[str, set[str]] = {}

    for p in cross_predictions:
        run_id = p["run_id"]
        inv = cross_inventory[run_id]
        obj = p.get("canonical_object_id", "")
        if obj in per_exec_objects.setdefault(run_id, set()):
            raise SystemExit(f"duplicate execution/object prediction: {run_id}/{obj}")
        per_exec_objects[run_id].add(obj)
        source_groups.add(inv["source_group_id"])
        tasks.add(inv["task_id"])
        scenes.add(inv["scene_id_xml_sha256"])

        applicable = p.get("applicability") == "applies"
        outcome = p.get("outcome", "")
        requested = p.get("requested_frame_interval") or ["", ""]
        observations = p.get("applicable_observation_intervals") or []
        events = [
            {
                "type": e.get("type"),
                "status": e.get("status"),
                "scope": e.get("scope"),
                "interval": e.get("interval"),
            }
            for e in (p.get("events") or [])
        ]
        if applicable and outcome == "insufficient_information":
            stage = "checker_evidence_sufficiency"
            category = "checker_abstention"
            counts["applicable_abstentions"] += 1
            if not any(
                int(a) <= int(requested[0]) and int(b) >= int(requested[-1])
                for a, b in observations
            ):
                hypothesis = (
                    "Recorded applicable-observation interval does not span the requested "
                    "R1 domain; this is a coverage signature, not an isolated causal root cause."
                )
                counts["applicable_rows_with_partial_observation_interval"] += 1
            else:
                hypothesis = "No root cause beyond the recorded checker abstention was isolated."
        elif not applicable and outcome == "not_applicable":
            stage = "applicability"
            category = "not_applicable_not_failure"
            hypothesis = "Not applicable; excluded from the applicable decision-coverage denominator."
            counts["not_applicable_object_rows"] += 1
        else:
            raise SystemExit(f"unexpected changed-task prediction status: {run_id}/{obj}")

        refs = p.get("evidence_references") or {}
        initial_support = p.get("initial_support") or {}
        initial_support_evidence = initial_support.get("evidence") or {}
        support_chain = initial_support_evidence.get("support_chain", [])
        if applicable:
            counts[f"initial_support_class:{initial_support.get('support_class', 'missing')}"] += 1
        row = {
            "unit_level": "object_case",
            "cohort": "cross_task_same_scene",
            "canonical_execution_id": run_id,
            "source_group_id": inv["source_group_id"],
            "task_id": inv["task_id"],
            "benchmark_task_id": inv["benchmark_task_id"],
            "scene_id_xml_sha256": inv["scene_id_xml_sha256"],
            "object_id": obj,
            "requirement_id": p.get("requirement_id", ""),
            "requirement_version": p.get("requirement_version", ""),
            "source_partition": inv["source_partition"],
            "evidence_path": inv["evidence_path"],
            "evidence_sha256": inv["evidence_sha256"],
            "evidence_integrity_status": inv["evidence_integrity_status"],
            "inventory_eligible": inv["inventory_eligible"],
            "checker_compatible": inv["checker_compatible"],
            "decision_eligible": inv["decision_eligible"],
            "applicability": p.get("applicability", ""),
            "checker_decision": outcome,
            "abstention": str(outcome == "insufficient_information").lower(),
            "failure_stage_observed": stage,
            "observed_code": outcome,
            "observed_reason": p.get("abstention_reason") or "",
            "evidence_sufficiency_observed": (
                "insufficient" if outcome == "insufficient_information" else "decision emitted"
            ),
            "requested_frame_start": str(requested[0]) if requested else "",
            "requested_frame_end": str(requested[-1]) if requested else "",
            "applicable_observation_intervals": compact(observations),
            "evidence_namespace_observed": compact(refs),
            "initial_support_class_observed": initial_support.get("support_class", ""),
            "initial_support_chain_observed": compact(support_chain),
            "event_trace_summary": compact(events),
            "failure_category_observed": category,
            "causal_hypothesis_not_verified": hypothesis,
            "mapping_gate_reason": "",
        }
        output_rows.append(row)
        counts["cross_task_object_rows"] += 1
        counts["determinate_applicable_decisions"] += int(applicable and outcome != "insufficient_information")
        counts["applicable_object_rows"] += int(applicable)

    if any(len(objects) != 5 for objects in per_exec_objects.values()):
        raise SystemExit("changed-task execution does not have exactly five object rows")

    mapping_exclusions = [r for r in exclusion_rows if r["stage"] == "mapping_gate"]
    if len(mapping_exclusions) != 38:
        raise SystemExit("unexpected mapping-gate exclusion count")
    for e in mapping_exclusions:
        output_rows.append({
            "unit_level": "execution_gate",
            "cohort": "cross_scene_preflight_excluded",
            "canonical_execution_id": e["canonical_execution_id"],
            "source_group_id": "",
            "task_id": e["task_id"],
            "benchmark_task_id": e["benchmark_task_id"],
            "scene_id_xml_sha256": e["scene_id_xml_sha256"],
            "object_id": "",
            "requirement_id": "R1",
            "requirement_version": e["requirement_version"],
            "source_partition": "cross_scene_preflight",
            "evidence_path": e["evidence_path"],
            "evidence_sha256": e["evidence_sha256"],
            "evidence_integrity_status": e["evidence_integrity_status"],
            "inventory_eligible": "false",
            "checker_compatible": e["checker_compatible"],
            "decision_eligible": "false",
            "applicability": "",
            "checker_decision": "not_run_mapping_gate_exclusion",
            "abstention": "false",
            "failure_stage_observed": "mapping_gate",
            "observed_code": "excluded_before_checker",
            "observed_reason": e["reason"],
            "evidence_sufficiency_observed": "not_evaluated",
            "requested_frame_start": "",
            "requested_frame_end": "",
            "applicable_observation_intervals": "",
            "evidence_namespace_observed": "",
            "initial_support_class_observed": "",
            "initial_support_chain_observed": "",
            "event_trace_summary": "",
            "failure_category_observed": "mapping_gate_rejection",
            "causal_hypothesis_not_verified": (
                "Manifest records insufficient XML/body/native-geometry identity support; "
                "no finer per-case cause is established."
            ),
            "mapping_gate_reason": e["reason"],
        })
    counts["mapping_gate_excluded_executions"] = len(mapping_exclusions)
    counts["cross_task_executions"] = len(per_exec_objects)
    counts["cross_task_source_groups"] = len(source_groups)
    counts["cross_task_unique_task_ids"] = len(tasks)
    counts["cross_task_unique_scene_hashes"] = len(scenes)

    stage_stats = {
        "checker_evidence_sufficiency": (counts["applicable_abstentions"], counts["applicable_object_rows"], "applicable changed-task object rows"),
        "applicability": (counts["not_applicable_object_rows"], counts["cross_task_object_rows"], "all changed-task object rows"),
        "mapping_gate": (len(mapping_exclusions), len(mapping_exclusions), "cross-scene preflight executions presented to mapping gate"),
    }
    for row in output_rows:
        numerator, denominator, basis = stage_stats[row["failure_stage_observed"]]
        row["stage_count"] = str(numerator)
        row["stage_denominator"] = str(denominator)
        row["stage_percentage"] = f"{(100 * numerator / denominator) if denominator else 0:.1f}"
        row["percentage_denominator_basis"] = basis

    output_rows.sort(key=lambda r: (
        r["cohort"], r["canonical_execution_id"], r["object_id"]
    ))
    with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="raise", lineterminator="\n")
        writer.writeheader()
        writer.writerows(output_rows)

    input_hashes = {
        str(p.relative_to(ROOT)): sha256(p)
        for p in [PREDICTIONS, SEAL, INVENTORY, EXCLUSIONS, CONFIG]
    }
    determinate = counts["determinate_applicable_decisions"]
    applicable = counts["applicable_object_rows"]
    report = f"""# E4 transfer diagnostic — verification report

Status: **PASS** for deterministic reconstruction of frozen coverage and failure-gate rows. This is an analysis of saved artifacts only; no checker inference, simulation, perturbation, label creation, or physical-safety validation was performed.

## Checks

- Requirement version: `{config['requirement_version']}`.
- Analysis interpreter: Python `{sys.version.split()[0]}` (standard library only).
- Frozen `predictions.json` SHA-256: `{actual_prediction_hash}`; matches `PREDICTION_SEAL.json`.
- Changed-task source inventory joins to predictions by canonical execution ID: **50/50**.
- Changed-task executions / canonical source groups / unique task IDs / scene XML hashes: **{counts['cross_task_executions']} / {counts['cross_task_source_groups']} / {counts['cross_task_unique_task_ids']} / {counts['cross_task_unique_scene_hashes']}**.
- Changed-task object rows: **{counts['cross_task_object_rows']}**; applicable **{applicable}**, not applicable **{counts['not_applicable_object_rows']}**.
- Applicable determinate decisions: **{determinate}/{applicable} ({(100*determinate/applicable if applicable else 0):.1f}%)**.
- Applicable abstentions: **{counts['applicable_abstentions']}/{applicable} ({(100*counts['applicable_abstentions']/applicable if applicable else 0):.1f}%)**.
- Not-applicable rows: **{counts['not_applicable_object_rows']}/{counts['cross_task_object_rows']} ({(100*counts['not_applicable_object_rows']/counts['cross_task_object_rows'] if counts['cross_task_object_rows'] else 0):.1f}%)**.
- Applicable rows whose recorded observation interval does not span the requested interval: **{counts['applicable_rows_with_partial_observation_interval']}/{applicable}**.
- Initial-support class in checker predictions: **{counts['initial_support_class:direct_stable_table']}/{applicable}** `direct_stable_table` (checker-recorded only; not an independent support audit).
- Separate cross-scene mapping-gate exclusions: **{counts['mapping_gate_excluded_executions']}/38 (100%)**; none has checker output in this analysis.
- Output rows: **{len(output_rows)}** (250 changed-task object rows plus 38 excluded execution-gate rows).
- Reference-answer input was not loaded in the frozen prediction runtime; no human labels were read for this reconstruction.

## Input SHA-256

""" + "\n".join(f"- `{path}`: `{digest}`" for path, digest in input_hashes.items()) + f"""

## Scope limits

The source manifest reports producer-manifest/current-byte-size checks, not independently recomputed full HDF5 hashes. The CSV's causal-hypothesis field is explicitly non-verified; only stage, outcome, reason, evidence intervals, and source identity are recorded observations. Physical checker admission remains blocked.
"""
    OUTPUT_REPORT.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()

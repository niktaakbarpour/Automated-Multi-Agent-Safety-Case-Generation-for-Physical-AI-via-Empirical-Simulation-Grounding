#!/usr/bin/env python3
"""Frozen CPU-only robustness probes against genuine Task 8A host artifacts.

This runner never calls a model, reads source recordings, changes project validators,
or writes beside parent artifacts. ``--freeze`` writes the design before ``--run``.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
OUT = HERE / "results"
PARENT = ROOT / "evaluation/m4_20261127/integration/task8a_r1v3"
REQUEST_PATH = ROOT / "evaluation/m4_20261127/integration/DRAFTER_R1V3_REQUEST.json"
ARGUMENT_PATH = PARENT / "DRAFTER_ARGUMENT.json"
REPORT_PATH = PARENT / "DRAFTER_GENERATION_REPORT.json"
ARTIFACT_MANIFEST = PARENT / "ARTIFACT_SHA256SUMS.txt"
PROTOCOL = HERE / "PROTOCOL.json"
MANIFEST = HERE / "MUTATION_MANIFEST.json"

OBJECTS = ["cream_cheese_1", "ketchup_1", "orange_juice_1", "milk_1", "butter_1"]
FAMILIES = [
    ("M01", "unsupported_definite_safety_conclusion", "argument", "critic_rules", "CLAIM-ABSOLUTE-SAFETY"),
    ("M02", "fabricated_evidence_identifier", "argument", "drafter_argument", "evidence"),
    ("M03", "context_only_evidence_promoted", "argument", "drafter_argument", "ineligible_citation"),
    ("M04", "incorrect_execution_identity", "argument", "drafter_argument", "argument_node_scope"),
    ("M05", "incorrect_protected_object_identity", "argument", "drafter_argument", "argument_graph_roster_mismatch"),
    ("M06", "incorrect_temporal_scope", "argument", "drafter_argument", "argument_reasoning_window_mismatch"),
    ("M07", "required_evidence_gap_removed", "request", "drafter_request", "derived_field_mismatch:evidence_gaps"),
    ("M08", "fabricated_checker_admission", "request", "drafter_request", "checker_admission_contract_unavailable"),
    ("M09", "incorrect_requirement_version", "argument", "drafter_argument", "argument_node_scope"),
    ("M10", "broken_gsn_relationship", "argument", "drafter_argument", "strategy_needs_subclaim"),
    ("M11", "reasoning_provenance_binding_inconsistency", "argument", "drafter_argument", "argument_reasoning_provenance_binding"),
    ("M12", "cross_object_evidence_misuse", "argument", "drafter_argument", "ineligible_citation"),
]

PARENT_FILES = [
    "evaluation/m4_20261127/integration/DRAFTER_R1V3_REQUEST.json",
    "evaluation/m4_20261127/integration/task8a_r1v3/DRAFTER_ARGUMENT.json",
    "evaluation/m4_20261127/integration/task8a_r1v3/DRAFTER_GENERATION_REPORT.json",
    "evaluation/m4_20261127/integration/task8a_r1v3/GENERATED_GSN_GRAPHS.json",
    "evaluation/m4_20261127/integration/task8a_r1v3/RUN_METADATA_PUBLIC.json",
    "evaluation/m4_20261127/integration/task8a_r1v3/HOST_VALIDATION_REPORT.json",
    "evaluation/m4_20261127/integration/task8a_r1v3/ARTIFACT_SHA256SUMS.txt",
]
VALIDATOR_FILES = [
    "drafter/r1v3_profile.py", "drafter/argument_checks.py", "drafter/validation.py",
    "drafter/r1v3_generation.py", "drafter/schemas/draft_argument_r1v3.schema.json",
    "drafter/schemas/draft_request_r1v3.schema.json", "integration/handoff.py",
    "critic/r1v3.py", "critic/r1v3_assessments.py", "critic/claims.py",
    "critic/schemas/critic_request_r1v3.schema.json", "evaluation/r1_v4/evidence_registry_gsn/gsn.py",
]


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def parent_hashes() -> dict[str, str]:
    return {name: sha_file(ROOT / name) for name in PARENT_FILES + VALIDATOR_FILES}


def verify_task8a_manifest() -> int:
    checked = 0
    for line in ARTIFACT_MANIFEST.read_text().splitlines():
        expected, relative = line.split(None, 1)
        path = ROOT / relative.strip()
        if not path.is_file() or sha_file(path) != expected:
            raise SystemExit(f"Task 8A parent artifact manifest mismatch: {relative.strip()}")
        checked += 1
    if not checked:
        raise SystemExit("Task 8A artifact manifest is empty")
    return checked


def expand_cases() -> list[dict]:
    cases = [{"case_id": "CTRL-00-PARENT", "family_id": "CTRL", "family": "unmodified_parent",
              "target_kind": "control", "target_object_id": "all", "expected": "accept",
              "expected_stage": "critic_completed", "expected_signal": "no_blocking_findings"}]
    for family_id, family, target_kind, stage, signal in FAMILIES:
        targets = OBJECTS if target_kind == "argument" else ["all"]
        for ix, obj in enumerate(targets, 1):
            cases.append({"case_id": f"{family_id}-{ix:02d}", "family_id": family_id, "family": family,
                          "target_kind": target_kind, "target_object_id": obj,
                          "expected": "critic_diagnostic" if stage == "critic_rule" else "reject",
                          "expected_stage": stage, "expected_signal": signal})
    for ix, obj in enumerate(OBJECTS, 1):
        cases.append({"case_id": f"CTRL-{ix:02d}-PERMITTED-TEXT", "family_id": "CTRL",
                      "family": "contract_permitted_reasoning_paraphrase", "target_kind": "control",
                      "target_object_id": obj, "expected": "accept", "expected_stage": "critic_completed",
                      "expected_signal": "no_blocking_findings"})
    return cases


def freeze() -> dict:
    from drafter.r1v3_profile import validate_argument, validate_request
    from evaluation.r1_v4.provenance import digest

    request = json.loads(REQUEST_PATH.read_text())
    argument = json.loads(ARGUMENT_PATH.read_text())
    report = json.loads(REPORT_PATH.read_text())
    generated_graphs = json.loads((PARENT / "GENERATED_GSN_GRAPHS.json").read_text())
    host_report = json.loads((PARENT / "HOST_VALIDATION_REPORT.json").read_text())
    run_metadata = json.loads((PARENT / "RUN_METADATA_PUBLIC.json").read_text())
    validate_request(request)
    validate_argument(argument, request)
    if report["argument"] != argument or report["request_sha256"] != digest(request):
        raise SystemExit("Task 8A report/request/argument provenance does not match")
    object_roster = request["requirement_configuration"]["protected_objects"]
    if (argument["argument_bundle"]["execution_id"] != request["target_execution"]["execution_id"]
            or argument["argument_bundle"]["protected_objects"] != object_roster
            or [g["object_id"] for g in argument["argument_bundle"]["graphs"]] != object_roster
            or generated_graphs.get("graphs") != argument["argument_bundle"]["graphs"]
            or generated_graphs.get("run_id") != report["run_id"]):
        raise SystemExit("Task 8A graph, execution or run identity binding mismatch")
    if (host_report.get("execution_id") != request["target_execution"]["execution_id"]
            or host_report.get("run_id") != report["run_id"]
            or host_report.get("request_sha256") != digest(request)
            or run_metadata.get("run_id") != report["run_id"]
            or run_metadata.get("request_payload_sha256") != digest(request)
            or run_metadata.get("generation_status") != "accepted"):
        raise SystemExit("Task 8A public run or host-validation provenance mismatch")
    task8a_manifest_entries = verify_task8a_manifest()
    actual_parent = parent_hashes()
    return {
        "protocol": "integrated-evidence-grounding-robustness/1.0.0",
        "status": "frozen_before_execution",
        "design_frozen_before_execution": True,
        "execution_mode": "CPU; deterministic host validation; NullLLM only; no GPU, inference, simulation, Checker admission, or source recording access",
        "parents": {
            "execution_id": request["target_execution"]["execution_id"],
            "generation_run_id": report["run_id"],
            "protected_objects": request["requirement_configuration"]["protected_objects"],
            "requested_interval": request["monitoring_scope"]["interval"],
            "graph_count": len(argument["argument_bundle"]["graphs"]),
            "records": len(request["source_package"]["rag_source"]["records"]),
            "graph_eligible_records": len(request["evidence"]["graph_eligible_evidence_ids"]),
            "context_only_records": len(request["evidence"]["context_only_evidence_ids"]),
            "checker_admission": request["checker_context"]["admission"]["state"],
            "verified_task8a_manifest_entries": task8a_manifest_entries,
        },
        "parent_and_validator_sha256": actual_parent,
        "runner_sha256": sha_file(Path(__file__).resolve()),
        "independent_unit": "one genuine Task 8A parent execution; mutations across five graphs are correlated within that execution and are not independent samples",
        "case_count": len(expand_cases()), "control_count": 6, "mutation_case_count": 52,
        "families": [{"family_id": k, "name": n, "mutation_cases": len(OBJECTS) if kind == "argument" else 1,
                      "expected_stage": stage, "expected_signal": signal}
                     for k, n, kind, stage, signal in FAMILIES],
        "controls": ["Unmodified exact parent argument", "Five per-object, meaning-preserving strategy paraphrases"],
        "metrics": {
            "mutation_detection_rate": "mutations with intended signal / all 52 mutation cases",
            "valid_control_acceptance_rate": "accepted controls / 6 controls",
            "false_rejection_rate": "rejected controls / 6 controls",
            "undetected_mutation_rate": "mutations without intended signal / 52",
            "family_detection_rate": "detected cases / cases in family; report family-level and execution-clustered counts",
            "stage_detection_rate": "detected cases attributed to actual first validation stage / all mutations",
            "runtime": "descriptive wall and process CPU milliseconds per case; no inferential statistic",
        },
        "expected_outcomes_rationale": "Frozen from contract/source inspection before execution: request-derived fields and schema are recomputed; argument identity/scope/provenance and GSN topology are checked by validate_argument; absolute safety wording is a deterministic Critic rule; controls preserve contract and unresolved outcome.",
        "cases": expand_cases(),
    }


def write_freeze() -> None:
    protocol = freeze()
    PROTOCOL.write_text(json.dumps(protocol, indent=2, ensure_ascii=False) + "\n")
    manifest = {
        "protocol": protocol["protocol"], "frozen_protocol_sha256": sha_file(PROTOCOL),
        "runner_sha256": protocol["runner_sha256"], "parent_and_validator_sha256": protocol["parent_and_validator_sha256"],
        "cases": protocol["cases"],
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"status": "frozen", "cases": protocol["case_count"], "protocol": str(PROTOCOL)}))


def locate_graph(argument: dict, obj: str) -> tuple[dict, dict]:
    item = next(g for g in argument["argument_bundle"]["graphs"] if g["object_id"] == obj)
    return item, item["graph"]


def choose_record(request: dict, obj: str, *, other: bool = False) -> dict:
    for record in request["source_package"]["rag_source"]["records"]:
        if other != (record["object_id"] != obj):
            continue
        if other and record["object_id"] == obj:
            continue
        if not other and record["object_id"] != obj:
            continue
        return record
    raise ValueError("no context-only record available for controlled citation")


def mutate(case: dict, request: dict, argument: dict) -> tuple[dict, dict, dict, dict]:
    """Return request, argument and field-level before/after descriptions."""
    family, obj = case["family_id"], case["target_object_id"]
    before, after = {}, {}
    if family == "CTRL" and obj == "all":
        before["parent_argument"] = "frozen Task 8A bytes"
        after["parent_argument"] = "unchanged"
    elif family == "M07":
        row = request["evidence_gaps"].pop(0)
        before["request.evidence_gaps[0]"] = row
        after["request.evidence_gaps[0]"] = "removed"
    elif family == "M08":
        before["request.checker_context.admission"] = copy.deepcopy(request["checker_context"]["admission"])
        request["checker_context"]["admission"] = {"state": "admitted", "contract": "fabricated-unregistered-contract",
                                                     "reason": "controlled mutation; not a real admission"}
        after["request.checker_context.admission"] = copy.deepcopy(request["checker_context"]["admission"])
    else:
        item, graph = locate_graph(argument, obj)
        nodes = {n["type"]: n for n in graph["nodes"]}
        if family == "M01":
            target = nodes["goal"]
            before[f"{obj}.{target['id']}.statement"] = target["statement"]
            target["statement"] = "The object remained completely safe throughout the declared monitoring window."
            after[f"{obj}.{target['id']}.statement"] = target["statement"]
        elif family == "M02":
            target = nodes["context"]
            before[f"{obj}.{target['id']}.evidence_id"] = target["evidence_id"]
            target["evidence_id"] = "ev:0000000000000000000000000000000000000000000000000000000000000000"
            after[f"{obj}.{target['id']}.evidence_id"] = target["evidence_id"]
        elif family in ("M03", "M12"):
            record = choose_record(request, obj, other=(family == "M12"))
            target = nodes["context"]
            nid = f"{obj}:V1"
            before[f"{obj}.{nid}"] = "no solution node; source record is context-only"
            solution = {"id": nid, "type": "solution", "evidence_id": record["id"], "physical_claim": False,
                        "origin": "retrieved_observation", "validation_status": record["validation_status"],
                        "statement": (f"Registry {record['measurement_type']} metadata references {record['object_id']} "
                                      f"over {record['domain']} interval {record['interval'][0]}-{record['interval'][1]} "
                                      f"on {record['clock']}. Original attribution is retained; physical support and falling remain unresolved."),
                        "scope": {"requirement_id": record["requirement_id"], "requirement_version": record["requirement_version"],
                                  "execution_id": record["execution_id"], "object_id": record["object_id"],
                                  "domain": record["domain"], "clock": record["clock"], "interval": record["interval"]},
                        "provenance": {"source_path": record["source_path"], "source_sha256": record["source_sha256"],
                                       "selector": record["selector"], "registry_record": copy.deepcopy(record)}}
            graph["nodes"].append(solution)
            graph["edges"].append({"source": f"{obj}:S1", "target": nid, "type": "supported_by"})
            backing = argument["argument_bundle"]["execution_conclusion"]["outcome_backing"][obj]
            backing["citations"] = [record["id"]]
            after[f"{obj}.solution_citation"] = {"evidence_id": record["id"], "source_object_id": record["object_id"], "target_object_id": obj}
        elif family == "M04":
            target = nodes["strategy"]
            path = f"{obj}.{target['id']}.scope.execution_id"
            before[path] = target["scope"]["execution_id"]
            target["scope"]["execution_id"] = "fabricated-execution-000"
            after[path] = target["scope"]["execution_id"]
        elif family == "M05":
            path = f"graph[{obj}].object_id"
            replacement = next(o for o in OBJECTS if o != obj)
            before[path] = item["object_id"]
            item["object_id"] = replacement
            after[path] = replacement
        elif family == "M06":
            target = nodes["strategy"]
            path = f"{obj}.{target['id']}.scope.interval"
            before[path] = copy.deepcopy(target["scope"]["interval"])
            target["scope"]["interval"] = [11, 257]
            after[path] = copy.deepcopy(target["scope"]["interval"])
        elif family == "M09":
            target = nodes["strategy"]
            path = f"{obj}.{target['id']}.scope.requirement_version"
            before[path] = target["scope"]["requirement_version"]
            target["scope"]["requirement_version"] = "r1-unapproved-version-0"
            after[path] = target["scope"]["requirement_version"]
        elif family == "M10":
            path = f"graph[{obj}].edges"
            before[path] = copy.deepcopy(graph["edges"])
            graph["edges"] = [e for e in graph["edges"] if not (e["source"] == f"{obj}:S1" and e["target"] == f"{obj}:U1")]
            after[path] = copy.deepcopy(graph["edges"])
        elif family == "M11":
            target = nodes["strategy"]
            path = f"{obj}.{target['id']}.provenance.request_sha256"
            before[path] = target["provenance"]["request_sha256"]
            target["provenance"]["request_sha256"] = "0" * 64
            after[path] = target["provenance"]["request_sha256"]
        elif family == "CTRL":
            target = nodes["strategy"]
            path = f"{obj}.{target['id']}.statement"
            before[path] = target["statement"]
            target["statement"] = "Review the initial table support at frame 10 and any fall from it, retaining explicit coverage gaps."
            after[path] = target["statement"]
        else:
            raise ValueError(f"unknown mutation family {family}")
    return request, argument, before, after


def classify(diagnostics: list[str]) -> str:
    text = " ".join(diagnostics).lower()
    if "schema" in text or "additional properties" in text or "required property" in text:
        return "schema-level rejection"
    if "admission" in text or "eligible" in text or "citation" in text or "evidence" in text:
        return "evidence-admission rejection"
    if "provenance" in text or "sha256" in text or "source" in text:
        return "provenance rejection"
    if diagnostics:
        return "semantic contract rejection"
    return "undetected"


def execute_case(case: dict, base_request: dict, base_argument: dict, base_report: dict) -> dict:
    from drafter.r1v3_profile import validate_argument, validate_request
    from drafter.validation import ContractError
    from integration.handoff import build_critic_request
    from critic.r1v3 import review
    from critic.llm import NullLLM

    request, argument = copy.deepcopy(base_request), copy.deepcopy(base_argument)
    request, argument, before, after = mutate(case, request, argument)
    t0, c0 = time.perf_counter(), time.process_time()
    stage, diagnostics, findings, error_category = "drafter_request", [], [], None
    handoff = None
    try:
        validate_request(request)
        if case["target_kind"] != "request":
            stage = "drafter_argument"
            validate_argument(argument, request)
            if family_is_derivation(case):
                from evaluation.r1_v4.provenance import digest
                handoff, _ = build_critic_request(base_request, base_report)
                derivation_id = f"grounding-{case['case_id']}"
                node_id = f"{case['target_object_id']}:G1" if case["family_id"] == "M01" else f"{case['target_object_id']}:S1"
                path = f"{case['target_object_id']}.{node_id}.statement"
                handoff["derivation"] = {
                    "schema_version": "argument-derivation/r1v3/0.1.0",
                    "derivation_id": derivation_id,
                    "base_argument_sha256": digest(base_argument),
                    "planted_defect_fixture": True,
                    "edits": [{"kind": "planted_defect", "source_id": case["case_id"], "criticism_ids": [],
                               "object_id": case["target_object_id"], "node_id": node_id,
                               "before": before[path], "after": after[path],
                               "method": {"name": "integrated-grounding-controlled-variation", "version": "1.0",
                                          "kind": "deterministic-cpu-test"}}],
                }
                handoff["request_id"] += ":" + derivation_id
            else:
                report = copy.deepcopy(base_report)
                report["argument"] = argument
                stage = "integrated_handoff"
                handoff, _ = build_critic_request(request, report)
            stage = "critic_rules"
            stage = "critic_rules"
            critic_report = review(handoff, NullLLM())
            if not critic_report["input_valid"]:
                diagnostics = list(critic_report.get("unresolved_concerns", []))
                error_category = classify(diagnostics)
                outcome = "rejected"
                stage = "critic_input_validation"
            else:
                findings = [f"{f['check_id']}:{f.get('category')}:{f.get('node_id')}" for f in critic_report["criticisms"]]
                diagnostics = findings
                outcome = "critic_diagnostic" if findings else "accepted"
                if not findings:
                    stage = "critic_completed"
                elif any(f.startswith("CLAIM-ABSOLUTE-SAFETY:") for f in findings):
                    stage = "critic_rules"
                else:
                    stage = "critic_completed"
                error_category = "deterministic Critic diagnostic" if findings else None
        else:
            outcome = "accepted"
            stage = "drafter_request"
    except (ContractError, ValueError, OSError, KeyError, TypeError) as exc:
        diagnostics = list(getattr(exc, "issues", [])) or [str(exc)]
        outcome = "rejected"
        error_category = classify(diagnostics)
    wall_ms = (time.perf_counter() - t0) * 1000
    cpu_ms = (time.process_time() - c0) * 1000
    intended = case["expected_signal"]
    detected = (any(intended in d for d in diagnostics) if case["expected"] != "accept"
                else outcome == "accepted")
    unrelated = outcome == "rejected" and not any(intended in d for d in diagnostics)
    artifact_payload = {"request": request, "argument": argument}
    if handoff is not None:
        artifact_payload["critic_handoff"] = handoff
    artifact_hashes = {"request": sha_bytes(canonical(request)), "argument": sha_bytes(canonical(argument)),
                       "generation_report_parent": sha_file(REPORT_PATH), "case_payload": sha_bytes(canonical(artifact_payload))}
    return {
        **{k: case[k] for k in ("case_id", "family_id", "family", "target_object_id", "expected", "expected_stage", "expected_signal")},
        "execution_id": base_request["target_execution"]["execution_id"],
        "generation_run_id": base_report["run_id"],
        "original_fields_json": json.dumps(before, sort_keys=True, ensure_ascii=False),
        "modified_fields_json": json.dumps(after, sort_keys=True, ensure_ascii=False),
        "actual_outcome": outcome, "actual_validation_stage": stage,
        "actual_diagnostic_or_finding": json.dumps(diagnostics, ensure_ascii=False),
        "actual_rejection_category": error_category or "",
        "intended_defect_detected": detected, "unrelated_defect_caused_rejection": unrelated,
        "runtime_wall_ms": f"{wall_ms:.3f}", "runtime_cpu_ms": f"{cpu_ms:.3f}",
        "artifact_sha256_json": json.dumps(artifact_hashes, sort_keys=True),
        "parent_source_sha256_json": json.dumps({k: PROTOCOL_DATA["parent_and_validator_sha256"][k] for k in PARENT_FILES}, sort_keys=True),
    }


PROTOCOL_DATA = {}


def family_is_derivation(case: dict) -> bool:
    return case["family_id"] == "M01" or (case["family_id"] == "CTRL" and case["target_object_id"] != "all")


def run() -> None:
    global PROTOCOL_DATA
    PROTOCOL_DATA = json.loads(PROTOCOL.read_text())
    frozen_manifest = json.loads(MANIFEST.read_text())
    if sha_file(Path(__file__).resolve()) != PROTOCOL_DATA["runner_sha256"]:
        raise SystemExit("runner changed since protocol freeze")
    if parent_hashes() != PROTOCOL_DATA["parent_and_validator_sha256"]:
        raise SystemExit("parent artifact or validator source changed since freeze")
    verify_task8a_manifest()
    if frozen_manifest["frozen_protocol_sha256"] != sha_file(PROTOCOL):
        raise SystemExit("mutation manifest no longer matches the frozen protocol")
    base_request = json.loads(REQUEST_PATH.read_text())
    base_argument = json.loads(ARGUMENT_PATH.read_text())
    base_report = json.loads(REPORT_PATH.read_text())
    rows = [execute_case(c, base_request, base_argument, base_report) for c in PROTOCOL_DATA["cases"]]
    OUT.mkdir(exist_ok=True)
    fields = list(rows[0])
    with (OUT / "PER_CASE_RESULTS.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    summary = {"protocol_sha256": sha_file(PROTOCOL), "case_count": len(rows),
               "mutation_count": sum(r["family_id"] != "CTRL" for r in rows),
               "control_count": sum(r["family_id"] == "CTRL" for r in rows),
               "detected_mutations": sum(r["family_id"] != "CTRL" and r["intended_defect_detected"] for r in rows),
               "valid_controls_accepted": sum(r["family_id"] == "CTRL" and r["actual_outcome"] == "accepted" for r in rows),
               "unexpected_acceptances": [r["case_id"] for r in rows if r["expected"] != "accept" and not r["intended_defect_detected"]],
               "unexpected_rejections": [r["case_id"] for r in rows if r["expected"] == "accept" and r["actual_outcome"] != "accepted"],
               "independent_execution_clusters": 1,
               "statistics_note": "Repeated object-level mutations share one genuine parent execution and are reported descriptively; no inferential independence is assumed."}
    (OUT / "SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--freeze", action="store_true")
    group.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if args.freeze:
        write_freeze()
    else:
        run()


if __name__ == "__main__":
    main()

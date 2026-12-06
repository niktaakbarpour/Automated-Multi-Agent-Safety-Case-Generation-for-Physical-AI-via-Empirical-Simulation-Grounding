#!/usr/bin/env python3
"""Score frozen retrieval responses against independently frozen references."""
import argparse
import csv
import json
from pathlib import Path


def _item_frames(item):
    frames = set()
    value_frame = item.get("value", {}).get("saved_frame_index") if isinstance(item.get("value"), dict) else None
    if type(value_frame) is int:
        frames.add(value_frame)
    for sample in item.get("samples", []):
        value = sample.get("saved_frame_index", sample.get("frame_index"))
        if type(value) is int:
            frames.add(value)
    coverage = item.get("coverage", {})
    for value in coverage.get("returned", []):
        if type(value) is int:
            frames.add(value)
    return frames


def score_rows(reference_rows, response_rows, family_map=None):
    """Return per-case records and denominator-aware aggregate metrics.

    family_map maps authored measurement_type to retriever family. A missing
    mapping stays unmapped and is never counted as a retrieval miss.
    """
    family_map = family_map or {}
    refs = {}
    for row in reference_rows:
        cid = row["case_id"]
        if cid in refs:
            raise ValueError("duplicate reference case_id: " + cid)
        refs[cid] = row
    responses = {}
    for row in response_rows:
        cid = row["case_id"]
        if cid in responses:
            raise ValueError("duplicate response case_id: " + cid)
        responses[cid] = row
    if set(refs) != set(responses):
        raise ValueError("reference/response case IDs differ: missing=%s extra=%s" %
                         (sorted(set(refs)-set(responses)), sorted(set(responses)-set(refs))))
    per_case = []
    family_num = family_den = obligation_num = obligation_den = 0
    source_num = source_den = temporal_num = temporal_den = citation_num = citation_den = 0
    abstention_num = abstention_den = 0
    for cid in sorted(refs):
        ref, response = refs[cid], responses[cid]
        scope = json.loads(ref["expected_source_and_scope_checks"])
        obligations = json.loads(ref["requested_evidence_obligations"])
        unsupported = json.loads(ref["unsupported_or_missing_obligation"])
        abstention_ref = json.loads(ref["expected_abstention_if_any"])
        body = response.get("response", response)
        groups = body.get("groups", [])
        items = [item for group in groups for item in group.get("items", [])]
        available_families = set()
        group_by_family = {}
        for group in groups:
            group_by_family.setdefault(group.get("family"), []).append(group)
            if group.get("status") == "AVAILABLE":
                available_families.add(group.get("family"))
        mapped_obligations = []
        unmapped = []
        covered_obligations = []
        source_ok = []
        temporal_ok = []
        cited_ok = []
        for ob in obligations:
            mapped = family_map.get(ob["measurement_type"], ob["measurement_type"] if any(g.get("family") == ob["measurement_type"] for g in groups) else None)
            if mapped is None:
                unmapped.append(ob["obligation_id"])
                continue
            mapped_obligations.append(ob)
            family_items = [i for i in items if i.get("family") == mapped]
            family_returned_ids = set(eid for i in family_items for eid in i.get("original_evidence_ids", []))
            matches = [i for i in family_items if i.get("execution_id") == scope["execution_id"] and
                       i.get("task_id") == scope["task_id"] and i.get("variant_id") == scope["variant_id"]]
            has_group = mapped in available_families
            obligation_den += 1
            if has_group and matches:
                obligation_num += 1
            expected_binding = {x["evidence_id"]: x for x in scope.get("evidence_bindings", [])}
            expected_ids = set(ob["evidence_ids"])
            cited_items = [i for i in family_items if expected_ids.intersection(i.get("original_evidence_ids", []))]
            source_pass = bool(cited_items) and all(
                any(eid in expected_binding and
                    i.get("source_artifact", {}).get("sha256") == expected_binding[eid]["source_sha256"] and
                    i.get("source_artifact", {}).get("selector") == expected_binding[eid]["selector"]
                    for eid in expected_ids.intersection(i.get("original_evidence_ids", []))) for i in cited_items)
            source_den += 1
            source_num += int(source_pass)
            temporal_den += 1
            requested = set(range(ob["frame_start"], ob["frame_end"] + 1))
            observed = set().union(*[_item_frames(i) for i in matches]) if matches else set()
            for group in group_by_family.get(mapped, []):
                if group.get("status") == "AVAILABLE":
                    observed.update(x for x in group.get("coverage", {}).get("returned", []) if type(x) is int)
            temporal_pass = bool(matches) and requested <= observed
            temporal_num += int(temporal_pass)
            citation_den += 1
            citation_pass = bool(ob["evidence_ids"]) and set(ob["evidence_ids"]) <= family_returned_ids
            citation_num += int(citation_pass)
            covered_obligations.append(ob["obligation_id"] if has_group and matches else "")
            source_ok.append(source_pass)
            temporal_ok.append(temporal_pass)
            cited_ok.append(citation_pass)
        family_slots = {}
        for ob in mapped_obligations:
            mapped = family_map.get(ob["measurement_type"], ob["measurement_type"] if any(g.get("family") == ob["measurement_type"] for g in groups) else None)
            if mapped is not None:
                family_slots[mapped] = family_slots.get(mapped, False) or (mapped in available_families and any(
                    i.get("family") == mapped and i.get("execution_id") == scope["execution_id"] and
                    i.get("task_id") == scope["task_id"] and i.get("variant_id") == scope["variant_id"] for i in items))
        case_family_den = len(family_slots)
        case_family_num = sum(1 for value in family_slots.values() if value)
        family_den += case_family_den
        family_num += case_family_num
        expected_abstention = bool(unsupported)
        actual_abstention = (body.get("completeness_status") in
                             ("UNAVAILABLE", "UNSUPPORTED", "AMBIGUOUS", "INVALID SCOPE", "PARTIAL"))
        abstention_den += 1
        correct_abstention = (actual_abstention == expected_abstention == abstention_ref["expected"])
        abstention_num += int(correct_abstention)
        per_case.append({
            "case_id": cid, "execution_id": scope["execution_id"], "task_id": scope["task_id"],
            "variant_id": scope["variant_id"], "source_group_id": scope["execution_id"],
            "response_status": body.get("completeness_status", "MISSING_STATUS"),
            "mapped_obligations": len(mapped_obligations), "unmapped_obligation_ids": ";".join(unmapped),
            "obligation_coverage": (sum(i != "" for i in covered_obligations) / float(len(mapped_obligations))) if mapped_obligations else "not_estimable",
            "evidence_family_coverage": (case_family_num / float(case_family_den)) if case_family_den else "not_estimable",
            "source_attribution_correct": (sum(source_ok) == len(source_ok)) if source_ok else "not_estimable",
            "temporal_correct": (sum(temporal_ok) == len(temporal_ok)) if temporal_ok else "not_estimable",
            "citation_valid": (sum(cited_ok) == len(cited_ok)) if cited_ok else "not_estimable",
            "expected_abstention": expected_abstention, "actual_abstention": actual_abstention,
            "abstention_correct": correct_abstention,
        })
    def ratio(n, d):
        return n / float(d) if d else None
    summary = {
        "case_count": len(per_case), "source_group_count": len(set(r["source_group_id"] for r in per_case)),
        "obligation_coverage": {"numerator": obligation_num, "denominator": obligation_den, "value": ratio(obligation_num, obligation_den)},
        "evidence_family_coverage": {"numerator": family_num, "denominator": family_den, "value": ratio(family_num, family_den)},
        "source_attribution": {"numerator": source_num, "denominator": source_den, "value": ratio(source_num, source_den)},
        "temporal_correctness": {"numerator": temporal_num, "denominator": temporal_den, "value": ratio(temporal_num, temporal_den)},
        "citation_validity": {"numerator": citation_num, "denominator": citation_den, "value": ratio(citation_num, citation_den)},
        "abstention_correctness": {"numerator": abstention_num, "denominator": abstention_den, "value": ratio(abstention_num, abstention_den)},
        "interpretation": "Retrieval obligation coverage only; no physical-safety sufficiency or continuous-coverage claim.",
    }
    return per_case, summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("references", type=Path)
    ap.add_argument("responses", type=Path, help="JSONL keyed by case_id; response may be nested under response")
    ap.add_argument("--family-map", type=Path, help="authorized JSON mapping authored measurement type to retriever family")
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    _, refs = _read_csv(args.references)
    response_rows = [json.loads(x) for x in args.responses.read_text(encoding="utf-8").splitlines() if x.strip()]
    mapping = json.loads(args.family_map.read_text(encoding="utf-8")) if args.family_map else {}
    cases, summary = score_rows(refs, response_rows, mapping)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with open(args.out_dir / "PER_CASE.csv", "w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(cases[0]) if cases else [])
        writer.writeheader(); writer.writerows(cases)
    (args.out_dir / "SUMMARY.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames, list(reader)


if __name__ == "__main__":
    main()

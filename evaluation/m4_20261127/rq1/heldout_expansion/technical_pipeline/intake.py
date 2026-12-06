#!/usr/bin/env python3
"""Fail-closed validator for the existing RQ1 authoring CSV; Python 3.9+."""
import argparse
import csv
import gzip
import hashlib
import json
import re
from pathlib import Path

PACKAGE_DEFAULT = Path(__file__).resolve().parents[1] / "RYIAD_AUTHORING_PACKAGE"
EXPECTED_COLUMNS = [
    "case_id", "execution_id", "task_id", "variant_id", "question_text_by_Ryiad",
    "unique_formulation_confirmed", "requested_object_ids",
    "requested_temporal_scope_saved_frames", "requested_evidence_obligations",
    "required_families", "required_record_ids", "expected_source_and_scope_checks",
    "unsupported_or_missing_obligation", "expected_abstention_if_any",
    "reference_author_verification",
]
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames, list(reader)


def parse_json_cell(row, field, errors, case_id, expected_type):
    try:
        value = json.loads(row[field])
    except Exception as exc:
        errors.append("%s: %s is not valid JSON (%s)" % (case_id, field, exc))
        return None
    if not isinstance(value, expected_type):
        errors.append("%s: %s must decode to %s" % (case_id, field, expected_type.__name__))
        return None
    return value


def build_indexes(package):
    _, capabilities = read_csv(package / "SOURCE_CAPABILITIES.csv")
    _, evidence = read_csv(package / "SOURCE_EVIDENCE_INDEX.csv")
    by_execution = {row["execution_id"]: row for row in capabilities}
    evidence_by_id = {}
    for row in evidence:
        evidence_by_id.setdefault(row["evidence_id"], []).append(row)
    sample_refs = {}
    sample_path = package / "OFFLINE_EVIDENCE" / "EVIDENCE_SAMPLES.jsonl.gz"
    with gzip.open(sample_path, "rt", encoding="utf-8") as stream:
        for line in stream:
            sample = json.loads(line)
            key = (sample["evidence_id"], sample["execution_id"], sample["task_id"],
                   sample["variant_id"], sample["original_selector"])
            sample_refs.setdefault(key, set()).add(int(sample["frame_index"]))
    return by_execution, evidence_by_id, sample_refs


def validate(form_path, package=PACKAGE_DEFAULT, require_complete=False):
    errors, warnings = [], []
    header, rows = read_csv(form_path)
    if header != EXPECTED_COLUMNS:
        errors.append("CSV header must exactly match the existing authoring schema and column order")
    caps, evidence_by_id, samples = build_indexes(package)
    _, template = read_csv(package / "BLANK_QUERY_REFERENCE_FORM.csv")
    expected = {row["case_id"]: row for row in template}
    counts = {}
    for row in rows:
        cid = row.get("case_id", "")
        counts[cid] = counts.get(cid, 0) + 1
    for cid, n in counts.items():
        if not cid:
            errors.append("blank case_id row")
        elif n != 1:
            errors.append("%s: duplicate case_id (%d rows)" % (cid, n))
    if set(counts) != set(expected):
        errors.append("case ID set differs from the frozen 60-slot template (missing=%d, unexpected=%d)" %
                      (len(set(expected)-set(counts)), len(set(counts)-set(expected))))
    completed = 0
    for row in rows:
        cid = row.get("case_id", "")
        if cid not in expected:
            continue
        template_row = expected[cid]
        for col in ("execution_id", "task_id", "variant_id"):
            if row.get(col) != template_row[col]:
                errors.append("%s: frozen identity mismatch in %s" % (cid, col))
        if not row.get("question_text_by_Ryiad", "").strip():
            warnings.append("%s: author question is blank; pending" % cid)
            continue
        row_errors_before = len(errors)
        if row.get("unique_formulation_confirmed", "").strip().lower() != "yes":
            errors.append("%s: unique_formulation_confirmed must be yes" % cid)
        if row.get("reference_author_verification", "").strip().lower() != "complete":
            errors.append("%s: author verification is not complete" % cid)
        cap = caps.get(row["execution_id"])
        if cap is None:
            errors.append("%s: execution absent from capabilities index" % cid)
            continue
        try:
            frame_lo, frame_hi = [int(x) for x in cap["saved_frame_interval"].split("-")]
        except Exception:
            errors.append("%s: invalid saved-frame interval in source capabilities" % cid)
            continue
        objects = parse_json_cell(row, "requested_object_ids", errors, cid, list)
        scopes = parse_json_cell(row, "requested_temporal_scope_saved_frames", errors, cid, list)
        obligations = parse_json_cell(row, "requested_evidence_obligations", errors, cid, list)
        families = parse_json_cell(row, "required_families", errors, cid, list)
        record_ids = parse_json_cell(row, "required_record_ids", errors, cid, list)
        scope_checks = parse_json_cell(row, "expected_source_and_scope_checks", errors, cid, dict)
        unsupported = parse_json_cell(row, "unsupported_or_missing_obligation", errors, cid, list)
        abstention = parse_json_cell(row, "expected_abstention_if_any", errors, cid, dict)
        if any(x is None for x in (objects, scopes, obligations, families, record_ids, scope_checks, unsupported, abstention)):
            continue
        allowed_objects = set(cap["object_ids"].split("|")) | {"robot0", "main_table", "*"}
        if not objects or len(objects) != len(set(objects)) or not set(objects) <= allowed_objects:
            errors.append("%s: requested object IDs are empty, duplicated or outside source capability" % cid)
        if not scopes:
            errors.append("%s: temporal scope is empty" % cid)
        for interval in scopes:
            if (not isinstance(interval, dict) or type(interval.get("start_frame")) is not int or
                    type(interval.get("end_frame")) is not int or interval["start_frame"] > interval["end_frame"] or
                    interval["start_frame"] < frame_lo or interval["end_frame"] > frame_hi):
                errors.append("%s: temporal scope is malformed or outside saved-frame bounds" % cid)
        if not obligations:
            errors.append("%s: no evidence obligations" % cid)
        obligation_ids, expected_ids, obligation_families, unsupported_ids = set(), set(), set(), set()
        for item in unsupported:
            if not isinstance(item, dict) or not item.get("obligation_id") or not item.get("reason", "").strip():
                errors.append("%s: malformed unsupported obligation" % cid)
            else:
                unsupported_ids.add(item["obligation_id"])
        for ob in obligations:
            if not isinstance(ob, dict):
                errors.append("%s: obligation must be an object" % cid); continue
            required = ("obligation_id", "measurement_type", "object_id", "frame_start", "frame_end", "evidence_ids", "selector")
            if any(k not in ob for k in required):
                errors.append("%s: obligation is missing required fields" % cid); continue
            oid = ob["obligation_id"]
            if oid in obligation_ids:
                errors.append("%s: duplicate obligation_id %s" % (cid, oid))
            obligation_ids.add(oid)
            obligation_families.add(ob["measurement_type"])
            if ob["object_id"] not in allowed_objects:
                errors.append("%s: obligation object outside source capability (%s)" % (cid, oid))
            if type(ob["frame_start"]) is not int or type(ob["frame_end"]) is not int or ob["frame_start"] > ob["frame_end"] or ob["frame_start"] < frame_lo or ob["frame_end"] > frame_hi:
                errors.append("%s: obligation interval outside saved-frame bounds (%s)" % (cid, oid))
            if not isinstance(ob["evidence_ids"], list) or len(ob["evidence_ids"]) != len(set(ob["evidence_ids"])):
                errors.append("%s: malformed or duplicate evidence_ids (%s)" % (cid, oid)); continue
            expected_ids.update(ob["evidence_ids"])
            if not ob["evidence_ids"] and oid not in unsupported_ids:
                errors.append("%s: empty evidence list without explicit unsupported obligation (%s)" % (cid, oid))
            if ob["evidence_ids"] and oid in unsupported_ids:
                errors.append("%s: obligation marked unsupported while evidence IDs are supplied (%s)" % (cid, oid))
            for eid in ob["evidence_ids"]:
                candidates = evidence_by_id.get(eid, [])
                match = [e for e in candidates if e["execution_id"] == row["execution_id"] and
                         e["task_id"] == row["task_id"] and e["variant_id"] == row["variant_id"] and
                         e["measurement_type"] == ob["measurement_type"] and
                         e["object_id"] in (ob["object_id"], "*") and e["selector"] == ob["selector"]]
                if not match:
                    errors.append("%s: evidence ID/selector/type/source join failed (%s)" % (cid, eid)); continue
                for e in match:
                    if e["validation_status"] != "verified_source":
                        errors.append("%s: source record is not verified_source (%s)" % (cid, eid))
                    if int(e["saved_frame_start"]) > ob["frame_start"] or int(e["saved_frame_end"]) < ob["frame_end"]:
                        errors.append("%s: source evidence does not cover obligation interval (%s)" % (cid, eid))
                    if e["source_sha256"] != cap["trajectory_sha256"] and e["record_kind"] != "document":
                        errors.append("%s: source trajectory hash mismatch (%s)" % (cid, eid))
                if ob["measurement_type"] in ("timestamp", "contact", "object_pose", "robot_state", "native_geometry"):
                    for e in match:
                        ref = (eid, row["execution_id"], row["task_id"], row["variant_id"], ob["selector"])
                        available = samples.get(ref, set())
                        if available and not set(range(ob["frame_start"], ob["frame_end"]+1)) <= available:
                            errors.append("%s: extracted samples do not cover obligation interval (%s)" % (cid, eid))
                        elif not available:
                            errors.append("%s: requested sample selector is not present in offline extract (%s)" % (cid, eid))
        if obligation_ids != set().union(unsupported_ids, obligation_ids) or not unsupported_ids <= obligation_ids:
            errors.append("%s: unsupported obligation IDs do not map to obligations" % cid)
        if len(families) != len(set(families)) or set(families) != obligation_families:
            errors.append("%s: required_families must be unique and equal obligation measurement types" % cid)
        if len(record_ids) != len(set(record_ids)) or set(record_ids) != expected_ids:
            errors.append("%s: required_record_ids must equal the unique obligation evidence IDs" % cid)
        binding = {"execution_id": row["execution_id"], "task_id": row["task_id"], "variant_id": row["variant_id"],
                   "source_sha256": cap["trajectory_sha256"]}
        for key, value in binding.items():
            if scope_checks.get(key) != value:
                errors.append("%s: source/scope binding mismatch (%s)" % (cid, key))
        if not scope_checks.get("requirement_id") or not scope_checks.get("requirement_version"):
            errors.append("%s: requirement ID/version missing" % cid)
        evidence_bindings = scope_checks.get("evidence_bindings")
        if not isinstance(evidence_bindings, list):
            errors.append("%s: evidence_bindings must list exact evidence hash/selector bindings" % cid)
        else:
            seen_bindings = set()
            for item in evidence_bindings:
                if not isinstance(item, dict) or not all(item.get(k) for k in ("evidence_id", "source_sha256", "selector")):
                    errors.append("%s: malformed evidence binding" % cid); continue
                key = item["evidence_id"]
                if key in seen_bindings:
                    errors.append("%s: duplicate evidence binding %s" % (cid, key))
                seen_bindings.add(key)
                candidates = evidence_by_id.get(key, [])
                exact = [e for e in candidates if e["execution_id"] == row["execution_id"] and
                         e["task_id"] == row["task_id"] and e["variant_id"] == row["variant_id"] and
                         e["requirement_id"] == scope_checks["requirement_id"] and
                         e["requirement_version"] == scope_checks["requirement_version"] and
                         e["source_sha256"] == item["source_sha256"] and e["selector"] == item["selector"]]
                if not exact:
                    errors.append("%s: evidence hash/selector/requirement binding failed (%s)" % (cid, key))
            if seen_bindings != expected_ids:
                errors.append("%s: evidence_bindings IDs must exactly equal required_record_ids" % cid)
        if not isinstance(abstention.get("expected"), bool) or not abstention.get("rationale", "").strip():
            errors.append("%s: expected abstention requires boolean and rationale" % cid)
        elif abstention["expected"] != bool(unsupported_ids):
            errors.append("%s: abstention declaration conflicts with unsupported obligations" % cid)
        if len(errors) == row_errors_before:
            completed += 1
    if require_complete and completed != len(expected):
        errors.append("actual evaluation blocked: %d of %d rows pass intake" % (completed, len(expected)))
    return {"valid": not errors, "complete_rows": completed, "total_rows": len(rows), "expected_rows": len(expected),
            "pending_rows": max(0, len(expected)-completed), "errors": errors, "warnings": warnings,
            "form_sha256": sha256(form_path), "source_index_rows": sum(map(len, evidence_by_id.values()))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("form", type=Path)
    parser.add_argument("--package", type=Path, default=PACKAGE_DEFAULT)
    parser.add_argument("--require-complete", action="store_true")
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()
    result = validate(args.form, args.package, args.require_complete)
    rendered = json.dumps(result, indent=2, sort_keys=True)
    if args.json_out:
        args.json_out.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    raise SystemExit(0 if result["valid"] else 2)


if __name__ == "__main__":
    main()

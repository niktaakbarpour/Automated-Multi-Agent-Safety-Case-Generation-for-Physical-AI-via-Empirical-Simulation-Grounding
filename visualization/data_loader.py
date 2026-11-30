"""Source-bound readers and integrity checks for publication figure inputs."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from pathlib import Path


def load_json(path):
    """Read UTF-8 JSON without rewriting or normalizing the source artifact."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_csv_rows(path):
    """Load a CSV as dictionaries while tolerating an optional UTF-8 BOM."""
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def require_columns(rows, required, source="CSV"):
    """Raise a useful error if a source table lacks required fields."""
    columns = set(rows[0]) if rows else set()
    missing = set(required) - columns
    if missing:
        raise ValueError(f"{source} is empty or missing required columns: {sorted(missing)}")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _resolve_artifact(path_text: str, *, base: Path, repo_root: Path) -> Path:
    path = Path(path_text).expanduser()
    if path.is_absolute():
        result = path
    else:
        candidates = (base / path, repo_root / path)
        result = next((p for p in candidates if p.is_file()), candidates[0])
    result = result.resolve()
    if not result.is_file():
        raise ValueError(f"source artifact is unavailable: {path_text}")
    return result


def _require_sha(value: str, label: str) -> str:
    value = (value or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError(f"{label} must be a 64-character SHA-256 digest")
    return value


def _norm_text(value: str | None) -> str:
    return "" if value is None else value.strip()


def _finite_number(value: str, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be a finite number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{label} must be a finite number")
    return number


def _csv_sha(path: Path) -> str:
    return sha256_file(path)


F07_TRAJECTORY_COLUMNS = {
    "group_id", "initialization_id", "condition", "object_id", "frame", "source_frame_id",
    "elapsed_seconds", "object_z_m", "table_support", "floor_contact", "robot_contact",
    "source_artifact", "source_sha256", "extraction_record_id",
}
F07_LABEL_COLUMNS = {
    "group_id", "initialization_id", "condition", "object_id", "approved_outcome",
    "source_artifact", "source_sha256", "source_record_id",
}
F07_SOURCE_OBSERVATION_COLUMNS = {
    "group_id", "initialization_id", "condition", "object_id", "frame", "source_frame_id",
    "elapsed_seconds", "object_z_m", "table_support", "floor_contact", "robot_contact",
    "extraction_record_id", "source_recording", "source_recording_sha256",
}
F07_SOURCE_LABEL_COLUMNS = {
    "source_record_id", "group_id", "initialization_id", "condition", "object_id", "approved_outcome",
}
F07_CONDITIONS = {"perturbation", "sham"}
F07_OUTCOMES = {"support_loss", "no_support_loss", "insufficient_information"}
F07_STATES = {"yes", "no", "unresolved", ""}


def validate_f07_inputs(
    repo_root: Path,
    trajectory_csv: Path,
    labels_csv: Path,
    extraction_manifest: Path,
    expected_manifest_sha256: str,
) -> dict:
    """Validate an authorized F07 extraction, source artifacts, labels, and all row bindings.

    The extraction manifest digest must be supplied independently by the authorized data custodian.
    Its row bindings must match the trajectory and label CSVs, and every cited source artifact is
    opened and checksum-verified. This validates provenance and faithful tabular extraction; it does
    not decode video or independently reassess human reference labels.
    """
    repo_root = Path(repo_root).expanduser().resolve()
    trajectory_csv = Path(trajectory_csv).expanduser().resolve()
    labels_csv = Path(labels_csv).expanduser().resolve()
    extraction_manifest = Path(extraction_manifest).expanduser().resolve()
    if not all(p.is_file() for p in (trajectory_csv, labels_csv, extraction_manifest)):
        raise ValueError("F07 trajectory CSV, approved-label CSV, and extraction manifest must all exist")

    expected_manifest_sha256 = _require_sha(expected_manifest_sha256, "expected extraction-manifest SHA-256")
    actual_manifest_sha256 = sha256_file(extraction_manifest)
    if actual_manifest_sha256 != expected_manifest_sha256:
        raise ValueError("F07 extraction manifest checksum does not match the independently supplied digest")

    manifest = load_json(extraction_manifest)
    if manifest.get("schema_version") != "controlled-fall-source-binding/1":
        raise ValueError("F07 extraction manifest schema_version is unsupported")
    if manifest.get("authorization_status") != "approved":
        raise ValueError("F07 extraction manifest is not marked approved")
    if manifest.get("trajectory_csv_sha256") != sha256_file(trajectory_csv):
        raise ValueError("F07 trajectory CSV checksum does not match the extraction manifest")
    if manifest.get("approved_labels_csv_sha256") != sha256_file(labels_csv):
        raise ValueError("F07 approved-label CSV checksum does not match the extraction manifest")

    trajectory_rows = load_csv_rows(trajectory_csv)
    label_rows = load_csv_rows(labels_csv)
    require_columns(trajectory_rows, F07_TRAJECTORY_COLUMNS, "F07 trajectory CSV")
    require_columns(label_rows, F07_LABEL_COLUMNS, "F07 approved-label CSV")
    manifest_rows = manifest.get("trajectory_rows")
    manifest_labels = manifest.get("approved_labels")
    if not isinstance(manifest_rows, list) or not manifest_rows:
        raise ValueError("F07 extraction manifest has no trajectory row bindings")
    if not isinstance(manifest_labels, list) or not manifest_labels:
        raise ValueError("F07 extraction manifest has no approved-label bindings")
    if len(manifest_rows) != len(trajectory_rows) or len(manifest_labels) != len(label_rows):
        raise ValueError("F07 CSV row counts do not match the extraction manifest")

    bindings = manifest.get("source_artifact_bindings")
    if not isinstance(bindings, list) or not bindings:
        raise ValueError("F07 extraction manifest must enumerate checksummed source artifacts")
    binding_map = {}
    for binding in bindings:
        if not isinstance(binding, dict) or not {"path", "sha256", "artifact_type"} <= set(binding):
            raise ValueError("F07 source_artifact_bindings entries require path, sha256, and artifact_type")
        path = _resolve_artifact(binding["path"], base=extraction_manifest.parent, repo_root=repo_root)
        declared = _require_sha(binding["sha256"], f"F07 source artifact checksum ({path.name})")
        actual = sha256_file(path)
        if actual != declared:
            raise ValueError(f"F07 source artifact checksum mismatch: {path.name}")
        key = path.resolve()
        if key in binding_map:
            raise ValueError(f"F07 source artifact is listed more than once: {path.name}")
        binding_map[key] = {"sha256": actual, "artifact_type": binding["artifact_type"], "path": path}

    def checked_source(row, expected_type, owner):
        source = _resolve_artifact(row["source_artifact"], base=owner.parent, repo_root=repo_root)
        declared = _require_sha(row["source_sha256"], f"{owner.name} source_sha256")
        binding = binding_map.get(source)
        if binding is None or binding["artifact_type"] != expected_type:
            raise ValueError(f"F07 {owner.name} source artifact is not bound as {expected_type}: {source.name}")
        if declared != binding["sha256"] or sha256_file(source) != declared:
            raise ValueError(f"F07 {owner.name} declared source checksum mismatch: {source.name}")
        return source

    trajectory_sources = {}
    for row in trajectory_rows:
        source = checked_source(row, "trajectory_observations", trajectory_csv)
        trajectory_sources.setdefault(source, load_csv_rows(source))
    label_sources = {}
    for row in label_rows:
        source = checked_source(row, "approved_labels", labels_csv)
        label_sources.setdefault(source, load_csv_rows(source))

    source_observations = {}
    source_recordings = set()
    for source, rows in trajectory_sources.items():
        require_columns(rows, F07_SOURCE_OBSERVATION_COLUMNS, f"F07 source observations ({source.name})")
        for row in rows:
            key = (row["group_id"], row["condition"], row["object_id"], row["source_frame_id"])
            if key in source_observations:
                raise ValueError(f"F07 duplicate source-frame identity in {source.name}: {key}")
            source_observations[key] = (row, source)
            recording = _resolve_artifact(row["source_recording"], base=source.parent, repo_root=repo_root)
            expected = _require_sha(row["source_recording_sha256"], "source_recording_sha256")
            if sha256_file(recording) != expected:
                raise ValueError(f"F07 authoritative recording checksum mismatch: {recording.name}")
            record = (recording, expected)
            source_recordings.add(record)
            binding = binding_map.get(recording)
            if binding is None or binding["artifact_type"] != "physical_recording" or binding["sha256"] != expected:
                raise ValueError(f"F07 raw recording lacks an authorized manifest binding: {recording.name}")

    expected_rows = {}
    for item in manifest_rows:
        key = (item.get("group_id"), item.get("condition"), item.get("object_id"), item.get("source_frame_id"))
        if key in expected_rows:
            raise ValueError(f"F07 duplicate trajectory binding in extraction manifest: {key}")
        expected_rows[key] = item
    frame_keys, source_frame_keys, time_values = set(), set(), {}
    groups, normalized_rows = {}, []
    for row in trajectory_rows:
        condition = _norm_text(row["condition"])
        if condition not in F07_CONDITIONS:
            raise ValueError(f"F07 unsupported condition: {condition!r}")
        gid, init, obj = (_norm_text(row[k]) for k in ("group_id", "initialization_id", "object_id"))
        if not gid or not init or not obj:
            raise ValueError("F07 group_id, initialization_id, and designated object_id are required")
        try:
            frame = int(row["frame"])
        except (TypeError, ValueError) as exc:
            raise ValueError("F07 frame must be a non-negative integer identity") from exc
        if frame < 0:
            raise ValueError("F07 frame must be a non-negative integer identity")
        source_frame = _norm_text(row["source_frame_id"])
        if not source_frame:
            raise ValueError("F07 source_frame_id is required")
        identity = (gid, condition, obj, frame)
        src_identity = (gid, condition, obj, source_frame)
        if identity in frame_keys or src_identity in source_frame_keys:
            raise ValueError(f"F07 duplicate frame identity: {identity}")
        frame_keys.add(identity); source_frame_keys.add(src_identity)
        t = _finite_number(row["elapsed_seconds"], "F07 elapsed_seconds")
        z = _finite_number(row["object_z_m"], "F07 object_z_m")
        if t < 0:
            raise ValueError("F07 elapsed_seconds must be non-negative")
        for state in ("table_support", "floor_contact", "robot_contact"):
            if _norm_text(row[state]).lower() not in F07_STATES:
                raise ValueError(f"F07 {state} must be yes, no, unresolved, or blank")
        pair = (gid, condition, obj)
        previous = time_values.setdefault(pair, [])
        previous.append((frame, t))
        expected = expected_rows.get((gid, condition, obj, source_frame))
        if expected is None:
            raise ValueError(f"F07 trajectory row has no extraction-manifest frame binding: {src_identity}")
        comparison_fields = (
            "group_id", "initialization_id", "condition", "object_id", "frame", "source_frame_id",
            "elapsed_seconds", "object_z_m", "table_support", "floor_contact", "robot_contact", "extraction_record_id",
        )
        for field in comparison_fields:
            if _norm_text(str(expected.get(field, ""))) != _norm_text(row[field]):
                raise ValueError(f"F07 trajectory value disagrees with authorized extraction manifest at {src_identity}: {field}")
        source_row, source_path = source_observations.get((gid, condition, obj, source_frame), (None, None))
        if source_row is None:
            raise ValueError(f"F07 frame is absent from source observation artifact: {src_identity}")
        for field in comparison_fields:
            if _norm_text(source_row[field]) != _norm_text(row[field]):
                raise ValueError(f"F07 trajectory was not faithfully extracted from {source_path.name}: {src_identity}, {field}")
        if _norm_text(expected.get("source_artifact", "")) != _norm_text(row["source_artifact"]):
            raise ValueError(f"F07 extraction-manifest source artifact mismatch: {src_identity}")
        if _norm_text(expected.get("source_sha256", "")).lower() != _norm_text(row["source_sha256"]).lower():
            raise ValueError(f"F07 extraction-manifest source checksum mismatch: {src_identity}")
        group_info = groups.setdefault(gid, {"initialization_id": init, "object_id": obj, "conditions": set()})
        if (group_info["initialization_id"], group_info["object_id"]) != (init, obj):
            raise ValueError(f"F07 matched group changes initialization or designated object: {gid}")
        group_info["conditions"].add(condition)
        normalized_rows.append(row)
    for key, times in time_values.items():
        ordered = sorted(times)
        if [f for f, _ in ordered] != [f for f, _ in times]:
            raise ValueError(f"F07 rows are not in recorded frame order: {key}")
        if any(b[1] <= a[1] for a, b in zip(ordered, ordered[1:])):
            raise ValueError(f"F07 timestamps must be strictly increasing with frame identity: {key}")
    if set(expected_rows) != source_frame_keys:
        raise ValueError("F07 extraction manifest contains missing or extra trajectory frame identities")

    source_label_records = {}
    for source, rows in label_sources.items():
        require_columns(rows, F07_SOURCE_LABEL_COLUMNS, f"F07 label source ({source.name})")
        for row in rows:
            rid = _norm_text(row["source_record_id"])
            if not rid or rid in source_label_records:
                raise ValueError(f"F07 duplicate or empty approved-label source record ID: {rid!r}")
            source_label_records[rid] = (row, source)
    expected_labels = {}
    for item in manifest_labels:
        key = (item.get("group_id"), item.get("condition"), item.get("object_id"))
        if key in expected_labels:
            raise ValueError(f"F07 duplicate approved-label binding in extraction manifest: {key}")
        expected_labels[key] = item
    labels_by_key, record_ids = {}, set()
    for row in label_rows:
        condition = _norm_text(row["condition"])
        if condition not in F07_CONDITIONS:
            raise ValueError(f"F07 unsupported approved-label condition: {condition!r}")
        gid, init, obj = (_norm_text(row[k]) for k in ("group_id", "initialization_id", "object_id"))
        outcome = _norm_text(row["approved_outcome"])
        if outcome not in F07_OUTCOMES:
            raise ValueError(f"F07 unsupported approved physical outcome: {outcome!r}")
        key = (gid, condition, obj)
        if key in labels_by_key:
            raise ValueError(f"F07 duplicate approved label: {key}")
        rid = _norm_text(row["source_record_id"])
        if not rid or rid in record_ids:
            raise ValueError(f"F07 duplicate or empty approved-label record ID: {rid!r}")
        record_ids.add(rid)
        binding = expected_labels.get(key)
        if binding is None:
            raise ValueError(f"F07 approved label has no extraction-manifest binding: {key}")
        for field in ("initialization_id", "approved_outcome", "source_record_id", "source_artifact", "source_sha256"):
            if _norm_text(str(binding.get(field, ""))).lower() != _norm_text(row[field]).lower():
                raise ValueError(f"F07 approved-label binding mismatch for {key}: {field}")
        source = checked_source(row, "approved_labels", labels_csv)
        source_row, source_path = source_label_records.get(rid, (None, None))
        if source_row is None or source_path != source:
            raise ValueError(f"F07 approved label is absent from its declared source artifact: {rid}")
        for field in ("source_record_id", "group_id", "initialization_id", "condition", "object_id", "approved_outcome"):
            if _norm_text(source_row[field]).lower() != _norm_text(row[field]).lower():
                raise ValueError(f"F07 approved label differs from its source record: {rid}, {field}")
        if (gid, obj) not in {(g, v["object_id"]) for g, v in groups.items()} or groups[gid]["initialization_id"] != init:
            raise ValueError(f"F07 approved label is not bound to a plotted matched initialization: {key}")
        labels_by_key[key] = outcome
    if set(expected_labels) != set(labels_by_key):
        raise ValueError("F07 extraction manifest contains missing or extra approved-label bindings")
    for gid, info in groups.items():
        if info["conditions"] != F07_CONDITIONS:
            raise ValueError(f"F07 matched initialization group must have perturbation and sham rows: {gid}")
        for condition in F07_CONDITIONS:
            if (gid, condition, info["object_id"]) not in labels_by_key:
                raise ValueError(f"F07 matched initialization group lacks an approved outcome: {gid}, {condition}")

    artifacts = [trajectory_csv, labels_csv, extraction_manifest]
    artifacts.extend(binding["path"] for binding in binding_map.values())
    return {
        "trajectory_rows": normalized_rows,
        "labels_by_key": labels_by_key,
        "groups": groups,
        "verified_artifacts": sorted(set(artifacts)),
        "extraction_manifest_sha256": actual_manifest_sha256,
    }


def verify_revision_response_binding(
    response_bundle: Path,
    expected_response_bundle_sha256: str,
    result_path: Path,
    artifact_checksums: Path,
    output_id: str,
    expected_revision_request_sha256: str,
    expected_public_judgment: dict,
) -> dict:
    """Bind a selected revision result to the frozen archived response and evaluated output ID."""
    response_bundle = Path(response_bundle).resolve()
    result_path = Path(result_path).resolve()
    artifact_checksums = Path(artifact_checksums).resolve()
    expected_bundle = _require_sha(expected_response_bundle_sha256, "authoritative response-bundle SHA-256")
    if sha256_file(response_bundle) != expected_bundle:
        raise ValueError("F12 response bundle differs from the authoritative frozen response digest")
    if not result_path.is_file() or not artifact_checksums.is_file():
        raise ValueError("F12 archived revision result or checksum manifest is missing")

    checksums = []
    for line in artifact_checksums.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 2 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            checksums.append((parts[1], parts[0].lower()))
    def matches_archive(path: Path) -> bool:
        candidates = [(name, digest) for name, digest in checksums if name == path.as_posix() or name.endswith("/" + path.name) or name == path.name]
        return len(candidates) == 1 and candidates[0][1] == sha256_file(path)
    if not matches_archive(response_bundle):
        raise ValueError("F12 frozen response bundle is not verified by its archived checksum list")
    if not matches_archive(result_path):
        raise ValueError("F12 revision result does not match its archived artifact checksum")

    rows = []
    for line_number, line in enumerate(response_bundle.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"F12 response bundle has invalid JSON on line {line_number}") from exc
        if row.get("run_id") == output_id:
            rows.append(row)
    if not rows:
        raise ValueError(f"F12 frozen response bundle has no row for output identity {output_id}")
    successful = [r for r in rows if isinstance(r.get("reply"), str) and r.get("error") is None]
    if len(successful) != 1:
        raise ValueError(f"F12 output identity {output_id} has {len(successful)} successful archived replies")
    response = successful[0]
    reply_sha = _require_sha(response.get("reply_sha256"), "F12 archived reply SHA-256")
    actual_reply_sha = hashlib.sha256(response["reply"].encode("utf-8")).hexdigest()
    if reply_sha != actual_reply_sha:
        raise ValueError("F12 archived reply text does not match its recorded response digest")
    if response.get("case_id") != "P2-M1c" or response.get("condition") != "Q" or int(response.get("repeat", -1)) != 1:
        raise ValueError("F12 frozen response row does not identify P2-M1c Qwen repetition 1")

    result_record = load_json(result_path)
    if (result_record.get("run_id") != output_id or result_record.get("case_id") != response.get("case_id")
            or result_record.get("repeat") != response.get("repeat")):
        raise ValueError("F12 revision-result identity does not match its archived response")
    if result_record.get("reply_sha256") != reply_sha:
        raise ValueError("F12 revision result is not bound to the selected archived Qwen reply")
    if result_record.get("attempts") != len(rows) or response.get("attempt") != len(rows):
        raise ValueError("F12 saved result does not identify the accepted attempt in its frozen response history")
    for field in ("user_sha256", "system_sha256", "input_sha256"):
        if result_record.get(field) != response.get(field):
            raise ValueError(f"F12 revision result {field} does not match its archived response")
    if result_record.get("revision_request_sha256") != expected_revision_request_sha256:
        raise ValueError("F12 revision result is not bound to the frozen revision request")
    try:
        proposal = json.loads(response["reply"])
    except json.JSONDecodeError as exc:
        raise ValueError("F12 selected archived Qwen reply is not valid JSON") from exc
    result = result_record.get("result", {})
    if result.get("proposal") != proposal or result.get("edits") != proposal.get("edits"):
        raise ValueError("F12 saved revision proposal differs from the exact archived Qwen response")
    if result.get("revision_request_sha256") != expected_revision_request_sha256:
        raise ValueError("F12 revision result payload request binding does not match the frozen request")
    if expected_public_judgment.get("output_id") != output_id or expected_public_judgment.get("correct_repair") != "1":
        raise ValueError("F12 selected output identity lacks the finalized correct-repair judgment")

    # The plotted statement must be the exact archived edit and the exact applied graph statement.
    matching_edits = [e for e in proposal.get("edits", []) if e.get("object_id") == "vial_b" and e.get("node_id") == "U1"]
    if len(matching_edits) != 1:
        raise ValueError("F12 archived reply does not contain exactly one edit for the selected U1 claim")
    edit = matching_edits[0]
    if edit.get("op") != "replace_statement" or not isinstance(edit.get("statement"), str):
        raise ValueError("F12 archived Qwen edit is not the expected statement replacement")
    graphs = result.get("revised_argument_bundle", {}).get("graphs", [])
    target_statements = []
    for item in graphs:
        if item.get("object_id") == "vial_b":
            graph = item.get("graph", item)
            target_statements.extend(n.get("statement") for n in graph.get("nodes", []) if n.get("id") == "U1")
    if target_statements != [edit["statement"]]:
        raise ValueError("F12 plotted Qwen statement is not the exact edited statement in the archived revision result")
    return {
        "response_bundle_sha256": expected_bundle,
        "response_row_count_for_output": len(rows),
        "successful_response_attempts": len(successful),
        "selected_reply_sha256": reply_sha,
        "revision_result_sha256": sha256_file(result_path),
        "output_id": output_id,
        "revision_request_sha256": expected_revision_request_sha256,
        "finalized_correct_repair": True,
        "proposal_matches_archived_reply": True,
        "revised_statement_matches_archived_edit": True,
    }

#!/usr/bin/env python3
"""Fail-closed adapter for the repository's pinned retrieval backend."""
import argparse
import csv
import hashlib
import json
import sys
import platform
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
PACKAGE = HERE.parent / "RYIAD_AUTHORING_PACKAGE"
sys.path.insert(0, str(REPO))
from intake import validate as validate_intake
from score import score_rows

DATABASE_SHA = "f6dbea047ad16c5420c34ff002e068e4ade41ab52806c936816aaf7019f303c8"
CATALOGUE_SHA = "ff9fe4d422c274f3f109d76ae21b91d9d6364fd568f52ce7b5fa1501bbcbae0e"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def require_gate(path, label):
    if not path or not path.is_file():
        raise RuntimeError("missing required %s record" % label)
    return json.loads(path.read_text(encoding="utf-8"))


def preflight(form, verification_path, freeze_path, database, database_sha, catalogue, catalogue_sha, package=PACKAGE):
    intake = validate_intake(form, package, require_complete=True)
    if not intake["valid"]:
        raise RuntimeError("reference intake failed: " + "; ".join(intake["errors"][:8]))
    verification = require_gate(verification_path, "independent verification")
    frozen = require_gate(freeze_path, "authorized reference freeze")
    _, references = _read_csv(form)
    expected_case_ids = sorted(row["case_id"] for row in references)
    source_manifest = package / "OFFLINE_EVIDENCE" / "EXTRACT_MANIFEST.json"
    source_manifest_sha = sha256(source_manifest)
    if verification.get("status") != "VERIFIED" or verification.get("authored_csv_sha256") != intake["form_sha256"]:
        raise RuntimeError("independent verification is missing, incomplete or bound to another author CSV")
    if verification.get("unresolved_issue_count") != 0 or not verification.get("verifier_identity") or not verification.get("exposure_declaration"):
        raise RuntimeError("independent verification record lacks identity/exposure/zero-issue fields")
    if verification.get("source_package_manifest_sha256") != source_manifest_sha or sorted(verification.get("reviewed_case_ids", [])) != expected_case_ids:
        raise RuntimeError("independent verification does not bind the source manifest and every intake case")
    if frozen.get("status") != "FROZEN" or frozen.get("authored_csv_sha256") != intake["form_sha256"]:
        raise RuntimeError("authorized reference freeze is missing or bound to another author CSV")
    if frozen.get("verification_record_sha256") != sha256(verification_path):
        raise RuntimeError("freeze record does not bind the supplied independent-verification record")
    if frozen.get("source_package_manifest_sha256") != source_manifest_sha:
        raise RuntimeError("freeze record does not bind the current source package manifest")
    if not frozen.get("authorizing_owner") or not frozen.get("authorization_reference") or not frozen.get("frozen_at_utc"):
        raise RuntimeError("freeze record lacks authorization provenance")
    if Path(database).is_file() is False or Path(catalogue).is_file() is False:
        raise RuntimeError("pinned SQLite database/catalogue unavailable; bundled evidence extracts are not backend inputs")
    if sha256(database) != database_sha or database_sha != DATABASE_SHA:
        raise RuntimeError("retrieval database hash differs from pinned implementation contract")
    if sha256(catalogue) != catalogue_sha or catalogue_sha != CATALOGUE_SHA:
        raise RuntimeError("retrieval catalogue hash differs from pinned implementation contract")
    if sys.version_info < (3, 10):
        raise RuntimeError("retrieval implementation uses Python 3.10+ union syntax; this runtime is too old")
    for module in ("numpy", "h5py"):
        try:
            __import__(module)
        except ImportError:
            raise RuntimeError("required retrieval dependency is unavailable: " + module)
    return intake


def run(form, verification, freeze, database, database_sha, catalogue, catalogue_sha, out_dir, family_map_path=None):
    intake = preflight(form, verification, freeze, database, database_sha, catalogue, catalogue_sha, PACKAGE)
    from evaluation.r1_v4.rag_evidence_database.retrieval_remediation.bundle import BundleRequest, Retriever
    from evaluation.r1_v4.rag_evidence_database.retrieval_remediation.config import FAMILIES
    _, refs = _read_csv(form)
    mapping = json.loads(family_map_path.read_text(encoding="utf-8")) if family_map_path else {}
    required_types = sorted({ob["measurement_type"] for row in refs for ob in json.loads(row["requested_evidence_obligations"])})
    unmapped = [t for t in required_types if mapping.get(t, t) not in FAMILIES]
    if unmapped:
        raise RuntimeError("authorized authored-type to backend-family mapping is required for: " + ", ".join(unmapped))
    retriever = Retriever(catalogue, catalogue_sha)
    response_rows = []
    try:
        _, capabilities = _read_csv(PACKAGE / "SOURCE_CAPABILITIES.csv")
        for cap in capabilities:
            registered = retriever.catalogue.execute("select body from catalogue where execution=?", (cap["execution_id"],)).fetchone()
            recorded = retriever.store.db.execute("select body from h_execution where execution=?", (cap["execution_id"],)).fetchone()
            if registered is None or recorded is None:
                raise RuntimeError("pinned retrieval store lacks a required 30-execution source: " + cap["execution_id"])
            cat = json.loads(registered[0]); source_record = json.loads(recorded[0])
            if (cat.get("task_id") != cap["task_id"] or cat.get("variant_id") != cap["variant_id"] or
                    cat.get("source_sha256") != cap["trajectory_sha256"] or source_record.get("source_sha256") != cap["trajectory_sha256"]):
                raise RuntimeError("pinned retrieval store source/task/variant identity conflicts with authoring package: " + cap["execution_id"])
        for row in refs:
            scopes = json.loads(row["requested_temporal_scope_saved_frames"])
            if len(scopes) != 1:
                raise RuntimeError("retriever accepts one typed frame interval per request; split cases require an authorized design decision")
            interval = (scopes[0]["start_frame"], scopes[0]["end_frame"])
            objects = json.loads(row["requested_object_ids"])
            object_id = objects[0] if len(objects) == 1 else None
            request = BundleRequest(row["question_text_by_Ryiad"], execution_id=row["execution_id"],
                                    task_id=row["task_id"], variant_id=row["variant_id"],
                                    object_id=object_id, frame_interval=interval, verification_mode="verified_session")
            response_rows.append({"case_id": row["case_id"], "response": retriever.retrieve(request)})
    finally:
        retriever.close()
    out_dir.mkdir(parents=True, exist_ok=False)
    raw_path = out_dir / "RETRIEVAL_RESPONSES.jsonl"
    raw_path.write_text("".join(json.dumps(x, sort_keys=True) + "\n" for x in response_rows), encoding="utf-8")
    cases, summary = score_rows(refs, response_rows, mapping)
    with open(out_dir / "PER_CASE.csv", "w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(cases[0]) if cases else [])
        writer.writeheader(); writer.writerows(cases)
    summary.update({"reference_sha256": intake["form_sha256"], "database_sha256": database_sha,
                    "catalogue_sha256": catalogue_sha, "backend": "repository retrieval_remediation Retriever"})
    summary_path = out_dir / "SUMMARY.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    files = {name: sha256(out_dir / name) for name in ("RETRIEVAL_RESPONSES.jsonl", "PER_CASE.csv", "SUMMARY.json")}
    run_manifest = {
        "runner": "repository retrieval_remediation Retriever",
        "python_version": platform.python_version(),
        "reference_csv_sha256": intake["form_sha256"],
        "independent_verification_sha256": sha256(verification),
        "authorized_freeze_sha256": sha256(freeze),
        "source_extract_manifest_sha256": sha256(PACKAGE / "OFFLINE_EVIDENCE" / "EXTRACT_MANIFEST.json"),
        "database_sha256": database_sha, "catalogue_sha256": catalogue_sha,
        "family_map_sha256": sha256(family_map_path) if family_map_path else None,
        "pipeline_code_sha256": {name: sha256(HERE / name) for name in ("intake.py", "run_retrieval.py", "score.py")},
        "outputs_sha256": files,
        "interpretation_limit": "Retrieval obligation coverage only; not physical-safety sufficiency.",
    }
    (out_dir / "RUN_MANIFEST.json").write_text(json.dumps(run_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary


def _read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames, list(reader)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--form", type=Path, required=True)
    ap.add_argument("--verification", type=Path, required=True)
    ap.add_argument("--freeze", type=Path, required=True)
    ap.add_argument("--database", type=Path, required=True)
    ap.add_argument("--database-sha256", required=True)
    ap.add_argument("--catalogue", type=Path, required=True)
    ap.add_argument("--catalogue-sha256", required=True)
    ap.add_argument("--family-map", type=Path)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--preflight-only", action="store_true")
    args = ap.parse_args()
    if args.preflight_only:
        print(json.dumps(preflight(args.form, args.verification, args.freeze, args.database,
                                   args.database_sha256, args.catalogue, args.catalogue_sha256), indent=2))
    else:
        print(json.dumps(run(args.form, args.verification, args.freeze, args.database,
                             args.database_sha256, args.catalogue, args.catalogue_sha256,
                             args.out_dir, args.family_map), indent=2))


if __name__ == "__main__":
    main()

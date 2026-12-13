"""Build seven neutral R1 v3 GSN request fixtures. No inference or admission."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from drafter import r1v3_generation as generation
from drafter import r1v3_profile as profile
from . import admission


def template(slot, scope):
    config = profile.build_configuration()
    version = config["requirement_version"]
    checker = config["checker"]
    roster = config["protected_objects"]
    interval = scope["monitored_interval"]
    if (scope["requirement_id"] != config["requirement_id"]
            or scope["requirement_version"] != version
            or scope["object_id"] != admission.OBJECT or admission.OBJECT not in roster
            or interval != [10, 257]):
        raise ValueError("Incompatible Task 7C scope")
    # Required provenance fields use explicit null sentinels only in test fixtures.
    empty = "0" * 64
    package = {
        "schema": profile.PACKAGE_SCHEMA,
        "execution": {
            "execution_id": scope["execution_id"],
            "trajectory_sha256": scope["recording_sha256"],
            "trajectory_path_hestia": "fixture://unavailable",
            "source_identity_status": "fixture_only",
            "requirement_id": config["requirement_id"], "requirement_version": version,
            "protected_objects": roster, "monitoring_interval_saved_frames_inclusive": interval,
        },
        "rag_source": {
            "database_path": "fixture://unavailable", "database_sha256": empty,
            "source_commit": "0" * 40, "retrieval_api": "not_run",
            "queried_interval": interval, "indexed_requirement_version": "unavailable",
            "record_types_included": [], "record_count_included": 0,
            "records": [], "coverage_queries": [], "citation_status": {},
        },
        "checker_assessment": {
            "status": "withheld_fixture", "checker_version": checker["checker_version"],
            "config_sha256": checker["config_sha256"], "predictions_sha256": empty,
            "seal_sha256": empty, "reference_answers_loaded": False,
            "object_assessments": [
                {"object_id": obj, "classification": profile.INSUFFICIENT,
                 "applicability": "unknown", "requirement_version": version,
                 "checker_version": checker["checker_version"]} for obj in roster],
        },
        "coverage_and_limitations": [
            "Template only. No measurements or Checker conclusions supplied. "
            "Zero provenance hashes and object assessments are placeholders."],
    }
    request = profile.build_request(package, request_id=slot, test_fixture=True)
    payload = json.loads(generation.messages(request)[1]["content"])
    if (payload["host_execution_outcome"] != profile.INSUFFICIENT
            or payload["checker_context"]["admission"]["state"] != "not_admitted"
            or payload["eligible_evidence_catalogue"]):
        raise ValueError("Unexpected evidence in neutral request")
    return request


def prepare(output, source=None):
    aliases = admission.candidates()
    if len(set(aliases)) != 7 or len(aliases) != 7:
        raise ValueError("Expected seven distinct public candidates")
    output = output.resolve()
    if admission.ROOT.parent in output.parents:
        raise ValueError("Choose a new output directory outside the checkout")
    index = admission.replay(source) if source else {}
    if source and len(index) != 7:
        raise ValueError("Incomplete recording index")
    batch = {}
    for number, sha in enumerate(sorted(index) if source else [None] * 7, 1):
        slot = f"fixture-{number:02d}"
        scope = index[sha] if source else {
            "execution_id": slot, "recording_sha256": hashlib.sha256(slot.encode()).hexdigest(),
            "object_id": admission.OBJECT, "requirement_id": profile.REQUIREMENT_ID,
            "requirement_version": profile.REQUIREMENT_VERSION, "monitored_interval": [10, 257],
        }
        batch[slot] = template(slot, scope)
    output.mkdir(mode=0o700)
    try:
        for slot, request in batch.items():
            path = output / (slot + ".request.json")
            path.touch(mode=0o600, exist_ok=False)
            path.write_text(json.dumps(request, indent=2) + "\n", encoding="utf-8")
    except Exception:
        shutil.rmtree(output)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--source", type=Path, help="Private replay directory for scope binding")
    args = parser.parse_args()
    try:
        prepare(args.output, args.source)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print("Seven validated fixtures only. No model runs or admitted outcomes.")

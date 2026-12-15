"""Run the frozen R1 v3 Physical Checker on controlled-fall recordings.

CPU only. Uses the unchanged Task 8C source adapter
(task8c-r1v3-source-adapter-1.0.0), its execution wrapper and the frozen
R1 v3 Checker and configuration. Every frozen input is hash-checked before
any recording is opened. Runner provenance is fail-closed: a recording is
executed only when the runner file given here has the SHA-256 recorded for
that recording. No reference labels are read.

    python3 run_frozen_checker.py --cohort cohort.json --runner RUNNER \
        --set regenerated --regen-root OUT_ROOT --set original --output NEW_DIR
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from cohort_pins import UnverifiedCohort, load_verified_cohort
from common import source_path, new_private_dir, sha256_file, write_new_json, write_sha256sums

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FROZEN = {
    # path relative to the repository root: SHA-256 bound by the Task 7B freeze
    "evaluation/r1_v3/r1_checker.py": "d2914d64596f585a60021f426eb761439d604907450ebf318ca48590db0fc94f",
    "evaluation/r1_v3/config.json": "fd3464dc0ee0ac44ee81c325e951832896eab489517aeed0a715f8e4d0088375",
    "evaluation/r1_v4/task8c_r1v3_adapter/task8c_adapter.py": "4219da57f397b814283ad006b693b8288d9717d43e023b08ce1860837b9a6c76",
    "evaluation/r1_v4/task8c_r1v3_adapter/cohort_execution_wrapper.py": "63406f43b00e5744d759e117de3776afd9fb9bf12c99f656aacb9b390258b1a6",
    "reports/fall_checker_dev_v2_20261017/config.json": "5cb89418e08ecfa193d45315516d7d543f150dbce77d36a45f284dac4c558b30",
    "reports/fall_checker_dev_v2_20261017/corrected_native_geometry_v2.json": "a6d32b025a4e4ad495216d07faa093d42d93797d03626516653d62d1ec7a2be1",
    "reports/fall_checker_dev_v2_20261017/corrected_entity_inventory_v2.json": "f25a6d0d2d836908b19a5555cd3da2a79ff7228ec0f2ff082d25388cd51687f0",
}
POSITIVE = "violation"
NEGATIVE = "no_violation_observed_within_reviewed_coverage"


def verify_frozen_inputs(repo):
    actual = {rel: sha256_file(repo / rel) for rel in FROZEN}
    bad = {rel: sha for rel, sha in actual.items() if sha != FROZEN[rel]}
    if bad:
        raise RuntimeError(f"frozen input hash mismatch: {bad}")
    return actual


def load_frozen(repo):
    sys.path.insert(0, str(repo / "evaluation/r1_v4/task8c_r1v3_adapter"))
    sys.path.insert(0, str(repo / "evaluation/r1_v3"))
    import task8c_adapter
    import r1_checker
    from cohort_execution_wrapper import execute_prepared_case
    read = lambda rel: json.loads((repo / rel).read_text())
    return {
        "adapter": task8c_adapter,
        "evaluate": r1_checker.evaluate,
        "execute": execute_prepared_case,
        "checker_config": read("evaluation/r1_v3/config.json"),
        "physical_config": read("reports/fall_checker_dev_v2_20261017/config.json"),
        "geometry_index": read("reports/fall_checker_dev_v2_20261017/corrected_native_geometry_v2.json"),
        "entity_inventory": read("reports/fall_checker_dev_v2_20261017/corrected_entity_inventory_v2.json"),
    }


def recordings_for(cohort, which, regen_root):
    rows = []
    for group in cohort["groups"]:
        for condition, trial in group["trials"].items():
            if which == "original":
                path = source_path(trial["original_recording_path"])
                rows.append(dict(set="original", seed=group["seed"], condition=condition, path=path,
                                 expected_sha256=trial["original_recording_sha256"],
                                 runner_sha256=trial["original_runner_sha256"], source_id=trial["source_id"]))
            else:
                folder = regen_root / f"seed{group['seed']}"
                prov_path = folder / f"{condition}_provenance.json"
                prov = json.loads(prov_path.read_text()) if prov_path.is_file() else {}
                rows.append(dict(set="regenerated", seed=group["seed"], condition=condition,
                                 path=folder / f"{condition}.h5",
                                 expected_sha256=prov.get("artifact_sha256"),
                                 runner_sha256=prov.get("calibration_runner_sha256"),
                                 source_id=prov.get("source_id", trial["source_id"])))
    return rows


def summarize_result(result):
    return {"outcome": result["outcome"], "applicability": result["applicability"],
            "abstention_reason": result.get("abstention_reason"),
            "events": [{"type": e.get("type"), "phase": e.get("phase"), "scope": e.get("scope"),
                        "onset_frame": e.get("onset"), "interval": e.get("interval"),
                        "status": e.get("status")} for e in result.get("events", [])]}


def run_one(row, frozen, runner_path, runner_sha, xml_path, out_dir):
    record = {k: (str(v) if isinstance(v, Path) else v) for k, v in row.items()}
    record["case_id"] = f"{row['set']}_{row['seed']}_{row['condition']}"
    if not row["path"].is_file():
        return {**record, "status": "RECORDING_MISSING"}
    actual = sha256_file(row["path"])
    record["recording_sha256"] = actual
    if row["expected_sha256"] and actual != row["expected_sha256"]:
        return {**record, "status": "RECORDING_HASH_MISMATCH"}
    if row["runner_sha256"] != runner_sha:
        # Fail closed exactly as Task 7C did: no prediction, not a negative.
        return {**record, "status": "NOT_EXECUTED_RUNNER_PROVENANCE_UNVERIFIED"}
    binding = {"case_id": record["case_id"], "source_execution_id": row["source_id"],
               "source_group_id": f"seed{row['seed']}", "recording_sha256": actual,
               "runner_sha256": runner_sha, "runner_source_path": str(runner_path),
               "source_provenance_status": "VERIFIED",
               "xml_sha256": sha256_file(xml_path)}
    started = time.perf_counter()
    try:
        prepared = frozen["adapter"].prepare_case(
            row["path"], xml_path, binding, frozen["geometry_index"], frozen["physical_config"],
            frozen["checker_config"], frozen["entity_inventory"])
        result = frozen["execute"](prepared, frozen["evaluate"], frozen["checker_config"])
    except Exception as exc:
        return {**record, "status": "ERROR", "error": repr(exc),
                "elapsed_s": round(time.perf_counter() - started, 3)}
    full = out_dir / "checker_outputs" / f"{record['case_id']}.json.gz"
    full.parent.mkdir(exist_ok=True)
    with gzip.open(full, "wt") as stream:
        json.dump(result, stream, sort_keys=True, default=str)
    return {**record, "status": "EXECUTED", **summarize_result(result),
            "binary_prediction": "positive" if result["outcome"] == POSITIVE else
                                 "negative" if result["outcome"] == NEGATIVE else "unresolved",
            "checker_output": full.name, "elapsed_s": round(time.perf_counter() - started, 3)}


def agreement(predictions):
    by_key = {}
    for p in predictions:
        by_key.setdefault((p["seed"], p["condition"]), {})[p["set"]] = p
    rows = []
    for (seed, condition), sets in sorted(by_key.items()):
        if {"original", "regenerated"} <= set(sets):
            o, r = sets["original"], sets["regenerated"]
            both = o["status"] == r["status"] == "EXECUTED"
            rows.append({"seed": seed, "condition": condition,
                         "original_status": o["status"], "regenerated_status": r["status"],
                         "original_outcome": o.get("outcome"), "regenerated_outcome": r.get("outcome"),
                         "same_outcome": both and o["outcome"] == r["outcome"],
                         "same_events": both and o["events"] == r["events"]})
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--set", dest="sets", action="append", choices=("original", "regenerated"), required=True)
    parser.add_argument("--regen-root", type=Path)
    parser.add_argument("--xml", type=Path, help="override the simulator XML path from the cohort")
    parser.add_argument("--repo-root", type=Path, default=REPO)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    os.umask(0o077)  # outputs readable only by the owner
    if "regenerated" in args.sets and not args.regen_root:
        parser.error("--set regenerated requires --regen-root")

    try:
        cohort = load_verified_cohort(args.cohort)
    except UnverifiedCohort as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2
    frozen_hashes = verify_frozen_inputs(args.repo_root)
    runner_sha = sha256_file(args.runner)
    if runner_sha != cohort["recovered_runner_sha256"]:
        raise SystemExit(f"runner SHA-256 {runner_sha} is not the recovered runner")
    xml_path = args.xml or source_path(cohort["source_simulator_xml_path"])
    if sha256_file(xml_path) != cohort["source_simulator_xml_sha256"]:
        raise SystemExit("simulator XML hash mismatch")
    frozen = load_frozen(args.repo_root)
    out = new_private_dir(args.output)

    started = time.perf_counter()
    predictions = []
    for which in args.sets:
        for row in recordings_for(cohort, which, args.regen_root):
            pred = run_one(row, frozen, args.runner, runner_sha, xml_path, out)
            print(f"{pred['set']:<11} {pred['seed']} {pred['condition']:<15} {pred['status']:<42} {pred.get('outcome', '')}")
            predictions.append(pred)
    write_new_json(out / "PREDICTIONS.json", {
        "schema_version": "m6-controlled-fall-checker-predictions-1.0",
        "reference_labels_read": False, "predictions": predictions})
    agree = agreement(predictions)
    if agree:
        write_new_json(out / "ORIGINAL_VS_REGENERATED.json", agree)
    write_new_json(out / "RUNTIME.json", {
        "created_utc": datetime.now(timezone.utc).isoformat(), "argv": sys.argv,
        "python": sys.version, "platform": platform.platform(),
        "numpy": __import__("numpy").__version__, "h5py": __import__("h5py").__version__,
        "frozen_input_sha256": frozen_hashes, "runner_sha256": runner_sha,
        "simulator_xml": str(xml_path), "cohort_sha256": sha256_file(args.cohort),
        "adapter_version": frozen["adapter"].ADAPTER_VERSION,
        "checker_version": frozen["checker_config"]["checker_version"],
        "elapsed_s": round(time.perf_counter() - started, 3), "physics_stepped": False})
    write_sha256sums(out)
    executed = sum(p["status"] == "EXECUTED" for p in predictions)
    print(f"executed {executed}/{len(predictions)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

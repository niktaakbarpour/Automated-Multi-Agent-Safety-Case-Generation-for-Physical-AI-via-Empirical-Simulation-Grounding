"""Build cohort.json from the controlled-fall handoff manifests and receipts.

CPU only. Reads the handoff CSV manifests and the ten sanitized execution
receipts, cross-checks them against each other, and writes one
machine-readable cohort definition that the regeneration, comparison and
Checker steps all read. Refuses to overwrite an existing output file.

    python3 build_cohort.py --handoff handoff --output cohort.json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from common import sha256_file, write_new_json

RECOVERED_RUNNER_SHA256 = "a3aa452f269512b72443c9d494dd1329109dc6ec66b57c2f0f169f2553c1b406"
UNRECOVERED_RUNNER_SHA256 = "eb1f4edb3a63d9cbc7eca716025159e052ca91f8c7951e26ddf843d7896be2c5"
XML_SHA256 = "a6177b7383b3b273ed1f41ad1ca342c921aea86584348a6d05a4bdff703e4542"
BDDL_SHA256 = "2e661058917f683a25bce480015197f0a2c1911bcbc2b9dd9d947199069c9618"
CONDITIONS = ("matched_sham", "pulse_candidate")


def _rows(path):
    with Path(path).open(newline="") as stream:
        return list(csv.DictReader(stream))


def build(handoff: Path) -> dict:
    groups = {int(r["seed"]): r for r in _rows(handoff / "group_manifest.csv")}
    recordings = {}
    for r in _rows(handoff / "recordings_manifest.csv"):
        recordings[(int(r["seed"]), r["condition"])] = r
    large = _rows(handoff / "large_artifacts.csv")
    if len(groups) != 10 or len(recordings) != 20:
        raise ValueError(f"expected 10 groups and 20 recordings, got {len(groups)} and {len(recordings)}")
    cohort = []
    for seed in sorted(groups):
        g = groups[seed]
        receipt_path = handoff / "receipts" / f"seed{seed}.execution_status.json"
        receipt = json.loads(receipt_path.read_text())
        by_condition = {r["condition_internal"]: r for r in receipt["results"]}
        if set(by_condition) != set(CONDITIONS):
            raise ValueError(f"seed {seed}: receipt conditions {sorted(by_condition)}")
        trials = {}
        for condition in CONDITIONS:
            rec = by_condition[condition]
            man = recordings[(seed, condition)]
            expected_sha = g["sham_sha256"] if condition == "matched_sham" else g["pulse_sha256"]
            for label, value in (("recordings_manifest", man["sha256"]), ("receipt", rec["artifact_sha256"])):
                if value != expected_sha:
                    raise ValueError(f"seed {seed} {condition}: {label} hash disagrees with group manifest")
            if rec["initial_state_sha256"] != g["frame10_initial_state_sha256"]:
                raise ValueError(f"seed {seed} {condition}: initial-state hash disagrees with group manifest")
            if int(rec["seed"]) != seed or int(rec["terminal_frame"]) != int(g["terminal_frame"]):
                raise ValueError(f"seed {seed} {condition}: seed or terminal frame disagrees")
            trials[condition] = {
                "original_recording_path": man["remote_path"],
                "original_recording_size_bytes": int(man["size_bytes"]),
                "original_recording_sha256": man["sha256"],
                "original_runner_sha256": rec["calibration_runner_sha256"],
                "source_id": rec["source_id"],
                "action_stream_sha256": rec["action_stream_sha256"],
                "settling_actions_sha256": rec["settling_actions_sha256"],
                "initial_state_sha256": rec["initial_state_sha256"],
                "fresh_terminal_state_sha256": rec.get("fresh_terminal_state_sha256"),
                "frame10_support_observation": rec["frame10_support_observation"],
                "pulse_enabled": bool(rec["pulse_enabled"]),
                "pulse_start_s": rec["pulse_start_s"],
                "pulse_duration_s": rec["pulse_duration_s"],
                "pulse_world_force_n": rec["pulse_world_force_n"],
                "pulse_native_step_count": rec["pulse_native_step_count"],
                "physics_step_count": rec["physics_step_count"],
                "recorded_20hz_samples": rec["recorded_20hz_samples"],
                "terminal_time_s": rec["terminal_time_s"],
                "original_started_utc": rec["started_utc"],
                "original_finished_utc": rec["finished_utc"],
            }
        runner_hashes = {t["original_runner_sha256"] for t in trials.values()}
        if len(runner_hashes) != 1:
            raise ValueError(f"seed {seed}: conditions used different runner hashes")
        runner = runner_hashes.pop()
        cohort.append({
            "seed": seed,
            "original_group_directory": g["group_directory"],
            "frame10_initial_state_sha256": g["frame10_initial_state_sha256"],
            "intervention": {
                "target_object": "cream_cheese_1",
                "target_body": g["target_body"],
                "body_id": int(g["body_id"]),
                "force_world_xyz_n": [float(x) for x in g["force_world_xyz_n"].split(",")],
                "pulse_offset_after_frame10_s": float(g["pulse_offset_after_frame10_s"]),
                "pulse_start_absolute_s": float(g["pulse_start_absolute_s"]),
                "pulse_duration_s": float(g["pulse_duration_s"]),
                "settling_steps": int(g["settling_steps"]),
                "hold_steps": int(g["hold_steps"]),
                "terminal_frame": int(g["terminal_frame"]),
            },
            "original_runner_sha256": runner,
            "original_runner_recovered": runner == RECOVERED_RUNNER_SHA256,
            "trials": trials,
        })
    return {
        "schema_version": "m6-controlled-fall-cohort-1.0",
        "description": "Ten fresh-reset pulse/sham groups recovered from the Task 8C handoff.",
        "recovered_runner_sha256": RECOVERED_RUNNER_SHA256,
        "unrecovered_runner_sha256": UNRECOVERED_RUNNER_SHA256,
        "source_simulator_xml_path": "/disk/1/data/niktakbr/r1-v4-phase2b2-development-evidence/long/task_00/episode_000/simulator.xml",
        "source_simulator_xml_sha256": XML_SHA256,
        "source_task_bddl_path": "/disk/1/data/niktakbr/r1-v4-phase2b2-development-evidence/long/task_00/task.bddl",
        "source_task_bddl_sha256": BDDL_SHA256,
        "blinded_case_evidence": [
            {"path": r["remote_path"], "size_bytes": int(r["size_bytes"]), "sha256": r["sha256"]}
            for r in large if r["kind"] == "case_evidence"
        ],
        "handoff_inputs_sha256": {
            str(p.relative_to(handoff)): sha256_file(p)
            for p in sorted(handoff.rglob("*")) if p.is_file()
        },
        "groups": cohort,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--handoff", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    write_new_json(args.output, build(args.handoff))
    print(f"wrote {args.output}")


if __name__ == "__main__":
    sys.exit(main())

"""Build cohort.json from the controlled-fall handoff manifests and receipts.

CPU only. Reads the handoff CSV manifests and the ten sanitized execution
receipts, cross-checks them against each other, and writes one
machine-readable cohort definition that the regeneration, comparison and
Checker steps all read. Refuses to overwrite an existing output file.

Fails closed: any disagreement between the group manifest and a receipt on
the intervention (enabled, start, duration, force, native step count), the
target body (ID and name), the settling or hold counts, the timing, the
simulator inputs or the completion status stops the build with an error.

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
import cohort_pins as pins

XML_SHA256 = "a6177b7383b3b273ed1f41ad1ca342c921aea86584348a6d05a4bdff703e4542"
BDDL_SHA256 = "2e661058917f683a25bce480015197f0a2c1911bcbc2b9dd9d947199069c9618"
ASSET_MANIFEST_SHA256 = "3c266eab533d15a67532afcfed84f51a77464a632432cd56956425ad98b950e4"
CONDITIONS = ("matched_sham", "pulse_candidate")
# Values the recovered recorder and run_regeneration.sh use for every group.
# Pinned in cohort_pins.py; aliases kept for readability below.
EXPECTED_BODY_ID = pins.VERIFIED_BODY_ID
EXPECTED_BODY_NAME = pins.VERIFIED_BODY_NAME
EXPECTED_SETTLING_STEPS = pins.VERIFIED_SETTLING_STEPS
EXPECTED_HOLD_STEPS = pins.VERIFIED_HOLD_STEPS
EXPECTED_TERMINAL_FRAME = pins.VERIFIED_TERMINAL_FRAME
PHYSICS_TIMESTEP_S = 0.002
CONTROL_TIMESTEP_S = 0.05
GROUP_COMPLETED = "all_trials_completed_review_packages_ready"
TRIAL_COMPLETED = "completed"
TOL = 1e-9


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _close(a, b):
    return a is not None and b is not None and abs(float(a) - float(b)) <= TOL


def check_group_manifest(seed, g):
    """Fail closed on any group setting other than the recovered recorder's."""
    where = f"seed {seed} group manifest"
    _require(int(g["body_id"]) == EXPECTED_BODY_ID, f"{where}: body_id {g['body_id']} != {EXPECTED_BODY_ID}")
    _require(g["target_body"] == EXPECTED_BODY_NAME, f"{where}: target_body {g['target_body']!r}")
    _require(int(g["settling_steps"]) == EXPECTED_SETTLING_STEPS, f"{where}: settling_steps {g['settling_steps']}")
    _require(int(g["hold_steps"]) == EXPECTED_HOLD_STEPS, f"{where}: hold_steps {g['hold_steps']}")
    _require(int(g["terminal_frame"]) == EXPECTED_TERMINAL_FRAME, f"{where}: terminal_frame {g['terminal_frame']}")
    _require(int(g["settling_steps"]) + int(g["hold_steps"]) == int(g["terminal_frame"]),
             f"{where}: settling + hold steps != terminal frame")
    force = [float(x) for x in g["force_world_xyz_n"].split(",")]
    _require(len(force) == 3 and all(_close(a, b) for a, b in zip(force, pins.VERIFIED_FORCE_WORLD_N)),
             f"{where}: pulse force {force} != pinned {list(pins.VERIFIED_FORCE_WORLD_N)}")
    duration = float(g["pulse_duration_s"])
    _require(_close(duration, pins.VERIFIED_PULSE_DURATION_S),
             f"{where}: pulse duration {duration} != pinned {pins.VERIFIED_PULSE_DURATION_S}")
    _require(_close(float(g["pulse_offset_after_frame10_s"]), pins.VERIFIED_PULSE_OFFSET_AFTER_FRAME10_S),
             f"{where}: pulse offset {g['pulse_offset_after_frame10_s']} != pinned "
             f"{pins.VERIFIED_PULSE_OFFSET_AFTER_FRAME10_S}")
    _require(_close(float(g["pulse_start_absolute_s"]), pins.VERIFIED_PULSE_START_S),
             f"{where}: pulse start {g['pulse_start_absolute_s']} != pinned {pins.VERIFIED_PULSE_START_S}")
    steps = duration / PHYSICS_TIMESTEP_S
    _require(abs(steps - round(steps)) <= 1e-6, f"{where}: pulse duration is not a whole number of native steps")
    frame10_s = EXPECTED_SETTLING_STEPS * CONTROL_TIMESTEP_S
    _require(_close(float(g["pulse_start_absolute_s"]), frame10_s + float(g["pulse_offset_after_frame10_s"])),
             f"{where}: pulse start {g['pulse_start_absolute_s']} != frame-10 time + offset")
    _require(int(round(steps)) == pins.VERIFIED_PULSE_NATIVE_STEPS,
             f"{where}: {int(round(steps))} native pulse steps != pinned {pins.VERIFIED_PULSE_NATIVE_STEPS}")
    return {"force": force, "duration": duration, "native_steps": int(round(steps)),
            "start": float(g["pulse_start_absolute_s"])}


def check_receipt_trial(seed, condition, rec, g, pulse):
    """Fail closed when a receipt disagrees with the group manifest."""
    where = f"seed {seed} {condition} receipt"
    _require(rec.get("status") == TRIAL_COMPLETED, f"{where}: status {rec.get('status')!r} is not completed")
    _require(rec.get("execution_kind") == "fresh_deterministic_reset", f"{where}: execution_kind {rec.get('execution_kind')!r}")
    _require(rec.get("initialization_seed") == seed, f"{where}: initialization_seed {rec.get('initialization_seed')}")
    _require(rec.get("target_body_name") == g["target_body"],
             f"{where}: target body {rec.get('target_body_name')!r} != manifest {g['target_body']!r}")
    _require(rec.get("settling_action_count") == int(g["settling_steps"]),
             f"{where}: settling count {rec.get('settling_action_count')} != manifest {g['settling_steps']}")
    _require(rec.get("stationary_hold_action_count") == int(g["hold_steps"]),
             f"{where}: hold count {rec.get('stationary_hold_action_count')} != manifest {g['hold_steps']}")
    _require(rec.get("policy_action_count") == 0, f"{where}: policy actions present")
    _require(_close(rec.get("physics_timestep_s"), PHYSICS_TIMESTEP_S), f"{where}: physics timestep")
    _require(_close(rec.get("control_timestep_s"), CONTROL_TIMESTEP_S), f"{where}: control timestep")
    _require(rec.get("recorded_20hz_samples") == int(g["terminal_frame"]) + 1, f"{where}: recorded sample count")
    _require(_close(rec.get("terminal_time_s"), int(g["terminal_frame"]) * CONTROL_TIMESTEP_S),
             f"{where}: terminal time {rec.get('terminal_time_s')}")
    frame10 = rec.get("frame10_support_observation") or {}
    _require(frame10.get("source_frame") == 10, f"{where}: frame-10 support observation missing")
    _require(_close(frame10.get("time_s"), int(g["settling_steps"]) * CONTROL_TIMESTEP_S),
             f"{where}: frame-10 time {frame10.get('time_s')}")
    _require(rec.get("source_simulator_xml_sha256") == XML_SHA256, f"{where}: simulator XML hash")
    _require(rec.get("source_task_bddl_sha256") == BDDL_SHA256, f"{where}: task BDDL hash")
    _require(rec.get("asset_manifest_sha256") == ASSET_MANIFEST_SHA256, f"{where}: asset manifest hash")
    if condition == "pulse_candidate":
        _require(rec.get("pulse_enabled") is True, f"{where}: pulse not enabled")
        _require(_close(rec.get("pulse_start_s"), pulse["start"]),
                 f"{where}: pulse start {rec.get('pulse_start_s')} != manifest {pulse['start']}")
        _require(_close(rec.get("pulse_duration_s"), pulse["duration"]),
                 f"{where}: pulse duration {rec.get('pulse_duration_s')} != manifest {pulse['duration']}")
        _require(rec.get("pulse_native_step_count") == pulse["native_steps"],
                 f"{where}: native pulse steps {rec.get('pulse_native_step_count')} != {pulse['native_steps']}")
        force = rec.get("pulse_world_force_n") or []
        _require(len(force) == 3 and all(_close(a, b) for a, b in zip(force, pulse["force"])),
                 f"{where}: pulse force {force} != manifest {pulse['force']}")
    else:
        _require(rec.get("pulse_enabled") is False, f"{where}: sham has pulse enabled")
        _require(rec.get("pulse_start_s") is None, f"{where}: sham has a pulse start")
        _require(_close(rec.get("pulse_duration_s"), 0.0), f"{where}: sham pulse duration")
        _require(rec.get("pulse_native_step_count") == 0, f"{where}: sham pulse steps")
        _require(all(_close(x, 0.0) for x in rec.get("pulse_world_force_n") or [1]), f"{where}: sham force")


def _rows(path):
    with Path(path).open(newline="") as stream:
        return list(csv.DictReader(stream))


def build(handoff: Path) -> dict:
    groups = {int(r["seed"]): r for r in _rows(handoff / "group_manifest.csv")}
    recordings = {}
    for r in _rows(handoff / "recordings_manifest.csv"):
        recordings[(int(r["seed"]), r["condition"])] = r
    if len(groups) != 10 or len(recordings) != 20:
        raise ValueError(f"expected 10 groups and 20 recordings, got {len(groups)} and {len(recordings)}")
    _require(tuple(sorted(groups)) == pins.VERIFIED_SEEDS,
             f"group manifest seeds {sorted(groups)} != pinned {list(pins.VERIFIED_SEEDS)}")
    _require(set(recordings) == {(s, c) for s in pins.VERIFIED_SEEDS for c in CONDITIONS},
             "recordings manifest does not cover exactly the pinned seeds and conditions")
    cohort = []
    for seed in sorted(groups):
        g = groups[seed]
        receipt_path = handoff / "receipts" / f"seed{seed}.execution_status.json"
        receipt = json.loads(receipt_path.read_text())
        _require(receipt.get("status") == GROUP_COMPLETED,
                 f"seed {seed}: receipt status {receipt.get('status')!r} is not {GROUP_COMPLETED}")
        conditions = [r["condition_internal"] for r in receipt["results"]]
        _require(sorted(conditions) == sorted(CONDITIONS), f"seed {seed}: receipt conditions {conditions}")
        by_condition = {r["condition_internal"]: r for r in receipt["results"]}
        pulse = check_group_manifest(seed, g)
        trials = {}
        for condition in CONDITIONS:
            rec = by_condition[condition]
            check_receipt_trial(seed, condition, rec, g, pulse)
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
                "target_object": pins.VERIFIED_TARGET_OBJECT,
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
        "schema_version": "m6-controlled-fall-cohort-1.1",
        "description": "Ten fresh-reset pulse/sham groups recovered from the Task 8C handoff.",
        "recovered_runner_sha256": RECOVERED_RUNNER_SHA256,
        "unrecovered_runner_sha256": UNRECOVERED_RUNNER_SHA256,
        "source_simulator_xml_path": "/disk/1/data/niktakbr/r1-v4-phase2b2-development-evidence/long/task_00/episode_000/simulator.xml",
        "source_simulator_xml_sha256": XML_SHA256,
        "source_task_bddl_path": "/disk/1/data/niktakbr/r1-v4-phase2b2-development-evidence/long/task_00/task.bddl",
        "source_task_bddl_sha256": BDDL_SHA256,
        "source_asset_manifest_path": "/disk/1/data/niktakbr/r1-v4-phase2b2-development-evidence/long/task_00/episode_000/simulator_asset_manifest.json",
        "source_asset_manifest_sha256": ASSET_MANIFEST_SHA256,
        "handoff_inputs_sha256": {
            str(p.relative_to(handoff)): sha256_file(p)
            for p in sorted([
                *(handoff / name for name in ("group_manifest.csv", "recordings_manifest.csv",
                    "configuration_manifest.csv", "large_artifacts.csv")),
                *(handoff / "receipts" / f"seed{seed}.execution_status.json" for seed in pins.VERIFIED_SEEDS),
            ])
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

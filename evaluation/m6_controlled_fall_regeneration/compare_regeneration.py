"""Compare regenerated controlled-fall recordings with the original cohort.

CPU only; reads HDF5 and JSON, never steps physics. For every seed and
condition it checks the regenerated provenance against the recovered receipt,
re-derives the intervention from the recorded per-step force channel, and
compares every HDF5 dataset and attribute with the original raw recording.

    python3 compare_regeneration.py --cohort cohort.json \
        --regen-root OUT_ROOT --output NEW_DIR
"""
from __future__ import annotations

import argparse
import json
import os
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np

from cohort_pins import UnverifiedCohort, load_verified_cohort
from common import source_path, new_private_dir, sha256_file, write_new_json, write_sha256sums

IMAGE_DATASETS = {"observations/agentview_image", "observations/wrist_image"}
# Attributes that legitimately describe the run environment rather than the
# physical recording; differences are reported but do not fail state checks.
ENVIRONMENT_ATTRS = {"gl_renderer", "gl_vendor", "gpu_uuid", "egl_device_index"}
NUMERIC_TOLERANCE = 1e-9
PULSE_FORCE_N = 0.75
PULSE_STEPS = 25


def _equal_value(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape:
        return False
    if a.dtype.kind in "fc" or b.dtype.kind in "fc":
        return bool(np.array_equal(a, b, equal_nan=True))
    return bool(np.array_equal(a, b))


def _datasets(h5):
    names = []
    h5.visititems(lambda name, obj: names.append(name) if isinstance(obj, h5py.Dataset) else None)
    return sorted(names)


def compare_hdf5(regen_path, original_path):
    """Dataset-by-dataset and attribute comparison; images reported separately."""
    out = {"datasets": {}, "missing_in_regenerated": [], "missing_in_original": [],
           "attribute_differences": {}}
    with h5py.File(regen_path, "r") as new, h5py.File(original_path, "r") as old:
        for key in sorted(set(new.attrs) | set(old.attrs)):
            if key not in new.attrs or key not in old.attrs or not _equal_value(new.attrs[key], old.attrs[key]):
                out["attribute_differences"][key] = {
                    "regenerated": new.attrs.get(key), "original": old.attrs.get(key),
                    "environment_only": key in ENVIRONMENT_ATTRS}
        new_names, old_names = set(_datasets(new)), set(_datasets(old))
        out["missing_in_regenerated"] = sorted(old_names - new_names)
        out["missing_in_original"] = sorted(new_names - old_names)
        for name in sorted(new_names & old_names):
            a, b = new[name], old[name]
            row = {"shape_regenerated": list(a.shape), "shape_original": list(b.shape),
                   "dtype_regenerated": str(a.dtype), "dtype_original": str(b.dtype)}
            if a.shape != b.shape:
                row.update(exact=False, comparable=False)
            else:
                va, vb = a[()], b[()]
                row["exact"] = _equal_value(va, vb)
                row["comparable"] = True
                if not row["exact"] and np.asarray(va).dtype.kind in "fiub" and np.asarray(vb).dtype.kind in "fiub":
                    diff = np.abs(np.asarray(va, dtype=np.float64) - np.asarray(vb, dtype=np.float64))
                    row["max_abs_difference"] = float(np.nanmax(diff)) if diff.size else 0.0
                    row["differing_elements"] = int(np.count_nonzero(diff))
                    row["total_elements"] = int(diff.size)
            out["datasets"][name] = row
    state = {k: v for k, v in out["datasets"].items() if k not in IMAGE_DATASETS}
    images = {k: v for k, v in out["datasets"].items() if k in IMAGE_DATASETS}
    physical_attr_diffs = [k for k, v in out["attribute_differences"].items() if not v["environment_only"]]
    structural_ok = not out["missing_in_regenerated"] and not out["missing_in_original"] and \
        all(v["comparable"] for v in state.values()) and not physical_attr_diffs
    if structural_ok and all(v["exact"] for v in state.values()):
        verdict = "EXACT_STATE_REPRODUCTION"
    elif structural_ok and all(v["exact"] or v.get("max_abs_difference", math.inf) <= NUMERIC_TOLERANCE
                               for v in state.values()):
        verdict = "NUMERICALLY_EQUIVALENT_WITHIN_1E-9"
    else:
        verdict = "DIVERGED"
    out["state_verdict"] = verdict
    out["images_identical"] = bool(images) and all(v["exact"] for v in images.values())
    out["physical_attribute_differences"] = physical_attr_diffs
    return out


def recorded_intervention(path):
    """Re-derive the applied pulse from the recorded per-native-step force channel."""
    with h5py.File(path, "r") as h:
        force = np.asarray(h["physics/pulse_force_world"][()], dtype=np.float64)
        before = np.asarray(h["physics/time_before"][()], dtype=np.float64)
        attrs = {k: h.attrs[k] for k in ("pulse_enabled", "pulse_start_s", "pulse_duration_s",
                                         "pulse_world_force_n", "target_body_id", "target_body_name",
                                         "initialization_seed", "terminal_frame") if k in h.attrs}
    # The recorder stores one 6-vector per native sample: [F_x, 0, 0, 0, 0, 0].
    force = force.reshape(len(force), -1)
    active = np.flatnonzero(np.any(force != 0.0, axis=1))
    result = {"native_steps_with_force": int(active.size),
              "force_values_n": sorted({float(x) for x in force[active, 0]}),
              "only_world_x_component": bool(np.all(force[:, 1:] == 0.0)),
              "attributes": attrs}
    if active.size:
        result["first_step_time_s"] = float(before[active[0]])
        result["last_step_time_s"] = float(before[active[-1]])
        result["contiguous"] = bool(np.all(np.diff(active) == 1))
    return result


def check_trial(group, condition, trial, regen_dir, recovered_runner_sha):
    checks = []

    def check(name, ok, detail=None):
        checks.append({"check": name, "pass": bool(ok), "detail": detail})

    h5 = regen_dir / f"{condition}.h5"
    prov_path = regen_dir / f"{condition}_provenance.json"
    if not h5.is_file() or not prov_path.is_file():
        return {"seed": group["seed"], "condition": condition, "status": "REGENERATED_OUTPUT_MISSING",
                "checks": [], "all_checks_pass": False}
    prov = json.loads(prov_path.read_text())
    artifact = sha256_file(h5)
    check("provenance artifact hash equals file", prov.get("artifact_sha256") == artifact, artifact)
    check("regenerated with the recovered runner", prov.get("calibration_runner_sha256") == recovered_runner_sha,
          prov.get("calibration_runner_sha256"))
    check("seed", int(prov.get("seed", -1)) == group["seed"], prov.get("seed"))
    check("frame-10 initial state hash", prov.get("initial_state_sha256") == group["frame10_initial_state_sha256"],
          prov.get("initial_state_sha256"))
    for key in ("action_stream_sha256", "settling_actions_sha256", "physics_step_count",
                "recorded_20hz_samples", "pulse_native_step_count", "pulse_enabled"):
        check(key, prov.get(key) == trial[key], {"regenerated": prov.get(key), "original": trial[key]})
    if condition == "matched_sham":
        check("sham terminal state hash", prov.get("fresh_terminal_state_sha256") == trial["fresh_terminal_state_sha256"],
              prov.get("fresh_terminal_state_sha256"))
    check("terminal time 12.85 s", math.isclose(float(prov.get("terminal_time_s", -1)), trial["terminal_time_s"],
                                                 abs_tol=2e-9), prov.get("terminal_time_s"))
    check("frame-10 support observation identical",
          prov.get("frame10_support_observation") == trial["frame10_support_observation"])
    for key in ("pulse_start_s", "pulse_duration_s", "pulse_world_force_n"):
        check(f"logged {key}", prov.get(key) == trial[key], {"regenerated": prov.get(key), "original": trial[key]})

    applied = recorded_intervention(h5)
    iv = group["intervention"]
    if condition == "pulse_candidate":
        check("recorded force channel: 25 contiguous native steps of 0.75 N on +x",
              applied["native_steps_with_force"] == PULSE_STEPS and applied.get("contiguous")
              and applied["force_values_n"] == [PULSE_FORCE_N] and applied["only_world_x_component"], applied)
        check("recorded force channel: onset 1.20 s (0.70 s after frame 10)",
              math.isclose(applied.get("first_step_time_s", -1), iv["pulse_start_absolute_s"], abs_tol=1e-9),
              applied.get("first_step_time_s"))
    else:
        check("recorded force channel: no force in sham", applied["native_steps_with_force"] == 0, applied)

    original = source_path(trial["original_recording_path"])
    comparison = None
    if original.is_file():
        check("original recording hash matches manifest", sha256_file(original) == trial["original_recording_sha256"])
        comparison = compare_hdf5(h5, original)
        check("state datasets reproduce the original (exact or within 1e-9)",
              comparison["state_verdict"] != "DIVERGED", comparison["state_verdict"])
    else:
        check("original recording available for comparison", False, str(original))
    return {"seed": group["seed"], "condition": condition,
            "regenerated_recording": str(h5), "regenerated_sha256": artifact,
            "byte_identical_to_original": artifact == trial["original_recording_sha256"],
            "original_runner_recovered": group["original_runner_recovered"],
            "recorded_intervention": applied, "hdf5_comparison": comparison,
            "checks": checks, "all_checks_pass": all(c["pass"] for c in checks),
            "status": "COMPARED"}


def summarize(results):
    lines = ["# Controlled-fall regeneration comparison", "",
             "| Seed | Condition | Checks | State vs original | Images | Byte-identical | Original runner recovered |",
             "|---|---|---|---|---|---|---|"]
    for r in results:
        comp = r.get("hdf5_comparison") or {}
        failed = [c["check"] for c in r["checks"] if not c["pass"]]
        lines.append(f"| {r['seed']} | {r['condition']} | "
                     f"{'all pass' if r['all_checks_pass'] else 'FAIL: ' + '; '.join(failed) if failed else r['status']} | "
                     f"{comp.get('state_verdict', 'n/a')} | "
                     f"{'identical' if comp.get('images_identical') else 'differ' if comp else 'n/a'} | "
                     f"{'yes' if r.get('byte_identical_to_original') else 'no'} | "
                     f"{'yes' if r.get('original_runner_recovered') else 'no'} |")
    n = len(results)
    ok = sum(r["all_checks_pass"] for r in results)
    lines += ["", f"{ok}/{n} recordings pass every check.",
              "Byte identity is reported but not required: HDF5 files may differ in layout "
              "while every recorded state value is equal."]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--regen-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    os.umask(0o077)  # outputs readable only by the owner
    try:
        cohort = load_verified_cohort(args.cohort)
    except UnverifiedCohort as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2
    out = new_private_dir(args.output)
    results = []
    for group in cohort["groups"]:
        regen_dir = args.regen_root / f"seed{group['seed']}"
        for condition, trial in group["trials"].items():
            results.append(check_trial(group, condition, trial, regen_dir, cohort["recovered_runner_sha256"]))
    report = {"schema_version": "m6-controlled-fall-comparison-1.0",
              "created_utc": datetime.now(timezone.utc).isoformat(),
              "cohort_sha256": sha256_file(args.cohort), "regen_root": str(args.regen_root),
              "numeric_tolerance": NUMERIC_TOLERANCE,
              "recordings": results,
              "recordings_passing_all_checks": sum(r["all_checks_pass"] for r in results),
              "recordings_total": len(results)}
    write_new_json(out / "REGENERATION_COMPARISON.json", report)
    (out / "REGENERATION_COMPARISON.md").write_text(summarize(results))
    write_sha256sums(out)
    print(summarize(results))
    return 0 if report["recordings_passing_all_checks"] == report["recordings_total"] else 1


if __name__ == "__main__":
    sys.exit(main())

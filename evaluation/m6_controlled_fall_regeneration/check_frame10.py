"""Check one regenerated seed's frame-10 initial state against the cohort.

CPU only. run_regeneration.sh calls this after each seed finishes and stops
the run immediately if it fails, so no further GPU time is spent on a
regeneration that has already diverged. Exit status 0 means the seed
matches; 4 means it differs or cannot be confirmed.

For both conditions it checks, independently of what the recorder reports:

1. Self-report: the provenance file belongs to the recording (artifact
   SHA-256), and the provenance and execution_status.json both report the
   initial-state hash pinned for this seed in the cohort.
2. Recorded state against the original: the original recording is first
   verified against its pinned SHA-256; then every recorded native physics
   sample from the post-reset state (sample 0) through frame 10 (sample 250,
   t = 0.5 s) must be bit-identical to the original's (time, qpos, qvel and
   every other physics channel the original has), and so must the frame-10
   observation row (all non-image channels). Before frame 10 the pulse has
   not started, so this holds for both conditions.
3. Recomputed hash: the recorder hashes the post-reset state as
   [time, qpos, qvel] in float64, and records that state as native sample 0.
   The hash is recomputed from sample 0. Because the recorder computes it in
   memory, this formula is only trusted after it reproduces the pinned hash
   from the original recording itself; once it does, the regenerated
   recording must give the same hash.

    python3 check_frame10.py --cohort cohort.json --seed 20261124 --seed-dir OUT_ROOT/seed20261124
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import h5py
import numpy as np

import cohort_pins as pins
from cohort_pins import UnverifiedCohort, load_verified_cohort
from common import source_path, sha256_file

CONDITIONS = ("matched_sham", "pulse_candidate")
MISMATCH = 4
NATIVE_PER_FRAME = 25  # 0.05 s control step / 0.002 s physics step
FRAME10_SAMPLE = pins.VERIFIED_SETTLING_STEPS * NATIVE_PER_FRAME  # sample 0 is the post-reset state
FRAME10_TIME_S = pins.VERIFIED_SETTLING_STEPS * 0.05
REQUIRED_PHYSICS = ("time_after", "qpos", "qvel")


def recomputed_initial_hash(physics):
    """Hash of [time, qpos, qvel] at native sample 0, as the recorder hashes the post-reset state."""
    flat = np.concatenate([[float(physics["time_after"][0])],
                           np.asarray(physics["qpos"][0], dtype=np.float64),
                           np.asarray(physics["qvel"][0], dtype=np.float64)]).astype(np.float64)
    return hashlib.sha256(flat.tobytes()).hexdigest()


def compare_recorded_state(original_path, original_sha256, regenerated_path, expected_hash):
    """Compare the recorded state through frame 10 with the original. Returns (problems, info)."""
    problems, info = [], {}
    original_path = Path(original_path)
    if not original_path.is_file():
        return [f"original recording missing: {original_path}"], info
    if sha256_file(original_path) != original_sha256:
        return [f"original recording does not match its pinned SHA-256: {original_path}"], info
    end = FRAME10_SAMPLE + 1
    with h5py.File(original_path, "r") as orig, h5py.File(regenerated_path, "r") as regen:
        op, rp = orig["physics"], regen.get("physics")
        if rp is None:
            return ["regenerated recording has no physics group"], info
        for name in REQUIRED_PHYSICS:
            if name not in op:
                problems.append(f"original recording lacks physics/{name}")
        names = [n for n in op if isinstance(op[n], h5py.Dataset) and op[n].shape and op[n].shape[0] >= end]
        for name in names:
            if name not in rp:
                problems.append(f"regenerated recording lacks physics/{name}")
            elif not np.array_equal(op[name][:end], rp[name][:end]):
                problems.append(f"physics/{name} differs from the original between the post-reset state and frame 10")
        info["physics_channels_compared"] = sorted(names)
        if "time_after" in rp and rp["time_after"].shape[0] >= end:
            t10 = float(rp["time_after"][FRAME10_SAMPLE])
            if abs(t10 - FRAME10_TIME_S) > 1e-9:
                problems.append(f"native sample {FRAME10_SAMPLE} is at t = {t10}, not frame 10 ({FRAME10_TIME_S} s)")

        oo, ro = orig.get("observations"), regen.get("observations")
        if oo is None or ro is None or "source_frame" not in oo or "source_frame" not in ro:
            problems.append("frame-10 observation row cannot be located")
        else:
            oi = np.flatnonzero(np.asarray(oo["source_frame"]) == 10)
            ri = np.flatnonzero(np.asarray(ro["source_frame"]) == 10)
            if len(oi) != 1 or len(ri) != 1:
                problems.append("frame 10 is not recorded exactly once")
            else:
                compared = []
                for name in oo:
                    ds = oo[name]
                    if "image" in name or not isinstance(ds, h5py.Dataset) or ds.dtype.kind in "OSU" or not ds.shape:
                        continue
                    compared.append(name)
                    if name not in ro or not np.array_equal(ds[oi[0]], ro[name][ri[0]]):
                        problems.append(f"frame-10 observation {name} differs from the original")
                info["frame10_observation_channels_compared"] = sorted(compared)

        if all(n in op for n in REQUIRED_PHYSICS) and all(n in rp for n in REQUIRED_PHYSICS):
            original_hash = recomputed_initial_hash(op)
            info["recomputed_hash_formula_validated_on_original"] = original_hash == expected_hash
            if original_hash == expected_hash:
                regen_hash = recomputed_initial_hash(rp)
                info["recomputed_regenerated_initial_state_sha256"] = regen_hash
                if regen_hash != expected_hash:
                    problems.append(f"initial-state hash recomputed from the recording {regen_hash} != expected")
    return problems, info


def check_seed(cohort, seed, seed_dir):
    """Return (ok, problems, info) for one seed's regenerated output."""
    group = next((g for g in cohort["groups"] if g["seed"] == seed), None)
    if group is None:
        return False, [f"seed {seed} is not in the cohort"], {}
    expected = group["frame10_initial_state_sha256"]
    seed_dir = Path(seed_dir)
    problems, info = [], {}
    for condition in CONDITIONS:
        h5 = seed_dir / f"{condition}.h5"
        prov_path = seed_dir / f"{condition}_provenance.json"
        if not h5.is_file() or not prov_path.is_file():
            problems.append(f"{condition}: recording or provenance missing")
            continue
        try:
            prov = json.loads(prov_path.read_text())
        except Exception as exc:
            problems.append(f"{condition}: provenance unreadable: {exc!r}")
            continue
        if prov.get("artifact_sha256") != sha256_file(h5):
            problems.append(f"{condition}: provenance does not belong to {h5.name}")
        if prov.get("initial_state_sha256") != expected:
            problems.append(f"{condition}: reported frame-10 hash {prov.get('initial_state_sha256')} != expected {expected}")
        trial = group["trials"][condition]
        try:
            recorded, info[condition] = compare_recorded_state(
                source_path(trial["original_recording_path"]), trial["original_recording_sha256"], h5, expected)
        except Exception as exc:
            recorded = [f"recording unreadable: {exc!r}"]
        problems.extend(f"{condition}: {p}" for p in recorded)
    status_path = seed_dir / "execution_status.json"
    try:
        results = json.loads(status_path.read_text())["results"]
        by_condition = {r.get("condition_internal"): r for r in results}
        for condition in CONDITIONS:
            got = (by_condition.get(condition) or {}).get("initial_state_sha256")
            if got != expected:
                problems.append(f"{condition}: execution_status frame-10 hash {got} != expected {expected}")
    except Exception as exc:
        problems.append(f"execution_status.json unreadable: {exc!r}")
    return not problems, problems, info


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--seed-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        cohort = load_verified_cohort(args.cohort)
    except UnverifiedCohort as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return MISMATCH
    ok, problems, info = check_seed(cohort, args.seed, args.seed_dir)
    print(json.dumps({"seed": args.seed, "ok": ok, "problems": problems, "details": info}, sort_keys=True))
    if ok:
        print(f"seed {args.seed}: frame-10 initial state matches the cohort and the original recording")
        return 0
    print(f"seed {args.seed}: FRAME-10 CHECK FAILED: " + "; ".join(problems), file=sys.stderr)
    return MISMATCH


if __name__ == "__main__":
    sys.exit(main())

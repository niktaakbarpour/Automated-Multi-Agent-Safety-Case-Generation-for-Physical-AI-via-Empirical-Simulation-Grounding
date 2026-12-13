"""Check one regenerated seed's frame-10 initial-state hash against the cohort.

CPU only. run_regeneration.sh calls this after each seed finishes and stops
the run immediately if it fails, so no further GPU time is spent on a
regeneration that has already diverged.

For both conditions it requires that the HDF5 recording and its provenance
file exist, that the provenance belongs to that recording (artifact
SHA-256), and that the provenance and the seed's execution_status.json both
report the frame-10 initial-state hash recorded for this seed in the pinned
cohort. Exit status 0 means the hash matches; 4 means it differs or cannot
be confirmed.

    python3 check_frame10.py --cohort cohort.json --seed 20261124 --seed-dir OUT_ROOT/seed20261124
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cohort_pins import UnverifiedCohort, load_verified_cohort
from common import sha256_file

CONDITIONS = ("matched_sham", "pulse_candidate")
MISMATCH = 4


def check_seed(cohort, seed, seed_dir):
    """Return (ok, problems) for one seed's regenerated output."""
    group = next((g for g in cohort["groups"] if g["seed"] == seed), None)
    if group is None:
        return False, [f"seed {seed} is not in the cohort"]
    expected = group["frame10_initial_state_sha256"]
    seed_dir = Path(seed_dir)
    problems = []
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
            problems.append(f"{condition}: frame-10 hash {prov.get('initial_state_sha256')} != expected {expected}")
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
    return not problems, problems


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
    ok, problems = check_seed(cohort, args.seed, args.seed_dir)
    if ok:
        print(f"seed {args.seed}: frame-10 initial-state hash matches")
        return 0
    print(f"seed {args.seed}: FRAME-10 CHECK FAILED: " + "; ".join(problems), file=sys.stderr)
    return MISMATCH


if __name__ == "__main__":
    sys.exit(main())

"""Link blinded reviewer case files to the raw recordings they were copied from.

CPU only. The recorder writes each blinded case by copying the raw recording's
`actions`, `observations` and `contacts` groups and a subset of `physics`,
with new attributes and without the force channel, so the file hashes differ
by construction. This script compares every copied dataset value by value and
reports which raw recording, if any, each blinded case reproduces exactly.

The output identifies the raw source of each blinded case and therefore its
condition. It is written only to a new directory with mode 0700, as files
with mode 0600, and the mapping is never printed: stdout reports only how
many cases were linked and where the report is. Keep it with the restricted
reviewer materials on Hestia.

    python3 link_blinded_cases.py --cohort cohort.json --output NEW_DIR \
        [--regen-root OUT_ROOT]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np

import os

from cohort_pins import UnverifiedCohort, load_verified_cohort
from common import new_private_dir, sha256_file, write_new_json, write_sha256sums

COPIED_GROUPS = ("actions", "observations", "contacts")
COPIED_PHYSICS = ("time_before", "time_after", "qpos", "qvel", "ctrl", "actuator_force", "body_xpos",
                  "body_xipos", "body_xquat", "cvel", "cfrc_ext", "ncon", "action_index")


def copied_dataset_names(blind):
    names = []
    for group in COPIED_GROUPS:
        if group in blind:
            blind[group].visititems(lambda n, o, g=group: names.append(f"{g}/{n}") if isinstance(o, h5py.Dataset) else None)
    names += [f"physics/{n}" for n in COPIED_PHYSICS if f"physics/{n}" in blind]
    return sorted(names)


def compare(blind_path, raw_path):
    mismatched, missing = [], []
    with h5py.File(blind_path, "r") as blind, h5py.File(raw_path, "r") as raw:
        names = copied_dataset_names(blind)
        for name in names:
            if name not in raw:
                missing.append(name)
                continue
            a, b = blind[name][()], raw[name][()]
            if np.asarray(a).shape != np.asarray(b).shape or not np.array_equal(a, b):
                mismatched.append(name)
    return {"raw_recording": str(raw_path), "datasets_compared": len(names),
            "missing_in_raw": missing, "mismatched": mismatched,
            "exact_copy": not missing and not mismatched and len(names) > 0}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--regen-root", type=Path,
                        help="also compare against regenerated recordings of the same seed")
    parser.add_argument("--seed", type=int, default=20261124,
                        help="group whose raw recordings are candidates (default: the group of the two cases)")
    args = parser.parse_args(argv)
    os.umask(0o077)  # nothing this script creates may be group/world readable
    try:
        cohort = load_verified_cohort(args.cohort)
    except UnverifiedCohort as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2
    group = next(g for g in cohort["groups"] if g["seed"] == args.seed)
    candidates = [Path(t["original_recording_path"]) for t in group["trials"].values()]
    if args.regen_root:
        candidates += [args.regen_root / f"seed{args.seed}" / f"{c}.h5" for c in group["trials"]]
    out = new_private_dir(args.output)
    links = []
    for case in cohort["blinded_case_evidence"]:
        path = Path(case["path"])
        row = {"blinded_case": path.name, "path": str(path), "sha256": sha256_file(path)}
        row["hash_matches_manifest"] = row["sha256"] == case["sha256"]
        row["comparisons"] = [compare(path, raw) for raw in candidates if raw.is_file()]
        row["exact_sources"] = [c["raw_recording"] for c in row["comparisons"] if c["exact_copy"]]
        links.append(row)
    report = {"schema_version": "m6-blinded-case-link-1.0", "confidential": True,
              "created_utc": datetime.now(timezone.utc).isoformat(), "seed": args.seed, "links": links}
    write_new_json(out / "BLINDED_CASE_LINKS.json", report, private=True)
    write_sha256sums(out, private=True)
    linked = sum(bool(r["exact_sources"]) for r in links)
    # Counts only: the case-to-recording mapping stays in the 0600 report.
    print(f"linked {linked}/{len(links)} blinded case(s) to an exact raw source; "
          f"confidential report: {out / 'BLINDED_CASE_LINKS.json'} (mode 0600)")
    return 0 if links and linked == len(links) else 1


if __name__ == "__main__":
    sys.exit(main())

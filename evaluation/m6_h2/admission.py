"""Retrospective Task 7C replay for M6 H2 only. Never grants prospective admission."""

import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re

from evaluation.r1_v3 import r1_checker

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "m4_20261127/rq2/task7c_retrospective/SCORING_INPUTS_PUBLIC.csv"
PUBLIC_SHA = "a60648d0273b05b58bc8eb0fa8a523dc794e8e2ea707c073ae8b8adf04940412"
# From rq2/expanded_evaluation/supplementary_results/PROVENANCE.json.
PINS = {
    "COHORT_PREDICTIONS.csv": "50242e67485ac6dc6cdaebaf0e2044fcc868dbb4f79f835d748c7dda5d97430b",
    "PER_CASE_RESULTS.csv": "6e75e36d5b66971dc563717e1dbce32386d4c0ef05597c1fbf81f024c14aad54",
    "PREDICTION_EVIDENCE.json.gz": "acc2fc987a9139954bf10ffe3191936f9bffb7b124d266a15f408fab724f8bd9",
    "PREDICTION_SEAL.json": "ba80afb7dc3016a695553e73c0308ca92ca78c57e7ab6f4793e0f9c62519206e",
}
OBJECT = "cream_cheese_1"


def verified(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Digest mismatch for " + path.name)
    return data


def rows(data):
    return csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))


def candidates():
    # Public aliases are for accounting only. Never join private files by row order.
    return [r["case"] for r in rows(verified(PUBLIC, PUBLIC_SHA))
            if r["execution_status"] == "EXECUTED" and r["checker_applicability"] == "applies"
            and r["checker_outcome"] == "violation"
            and r["reference_classification"] == "violation_observed"]


def require(condition):
    if not condition:
        raise ValueError("Task 7C cohort, scope or witness mismatch")


def replay(source):
    """Return a private index keyed by original recording digest. No reference fields escape."""
    source = Path(source)
    missing = [name for name in PINS if not (source / name).is_file()]
    if missing:
        raise ValueError("Missing Task 7C files: " + ", ".join(missing))
    files = {name: verified(source / name, sha) for name, sha in PINS.items()}
    verified(Path(r1_checker.__file__),
             "d2914d64596f585a60021f426eb761439d604907450ebf318ca48590db0fc94f")
    config = json.loads(verified(ROOT / "r1_v3/config.json",
        "fd3464dc0ee0ac44ee81c325e951832896eab489517aeed0a715f8e4d0088375"))
    evidence = json.loads(gzip.decompress(files["PREDICTION_EVIDENCE.json.gz"]))
    ledger = [row["case_id"] for row in rows(files["COHORT_PREDICTIONS.csv"])]
    output = {}
    groups = set()
    for row in rows(files["PER_CASE_RESULTS.csv"]):
        if (row["reference_classification"] != "violation_observed"
                or row["checker_outcome"] != "violation"):
            continue
        case = row["case_id"]
        sha = row["recording_sha256"]
        require(ledger.count(case) == 1 and row["object_id"] == OBJECT)
        require(re.fullmatch("[0-9a-f]{64}", sha) and sha not in output)
        frames = sorted(evidence[case], key=lambda f: f["frame"])
        require([f["frame"] for f in frames] == list(range(258)))
        result = r1_checker.evaluate(frames, OBJECT, case, config)
        require(result["applicability"] == "applies" and result["outcome"] == "violation"
                and result["requested_frame_interval"] == [10, 257])

        def falls(events):
            return [e["interval"] for e in events
                    if e["type"] == "r1_fall" and e["scope"] == "in_scope"]

        witnesses = falls(result["events"])
        require(witnesses and witnesses == falls(json.loads(row["checker_events_json"])))
        require(all(10 <= start < end <= 257 for start, end in witnesses))
        groups.add(row["source_group_id"])
        output[sha] = {
            "execution_id": case, "recording_sha256": sha, "object_id": OBJECT,
            "requirement_id": config["requirement_id"],
            "requirement_version": config["requirement_version"],
            "monitored_interval": [10, 257], "fall_intervals": witnesses,
        }
    require(len(output) == len(groups) == len(candidates()) == 7)
    return output


def retrospective_witness(source, scope):
    """Private diagnostic only. Never create an admission from retrospective replay."""
    record = replay(source).get(scope["recording_sha256"])
    require(record is not None and scope == {k: v for k, v in record.items()
                                             if k != "fall_intervals"})
    return {
        "assessment_id": "m6-h2-" + record["recording_sha256"],
        "object_id": OBJECT, "outcome": "violation", "applicability": "applies",
        "interval": record["fall_intervals"][0], "admitted": False,
        "route": "m6_retrospective_task7c_replay_only",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="private Task 7C directory")
    args = parser.parse_args()
    print("Public true-positive candidates:", len(candidates()))
    if args.source is None:
        print("Replay blocked. Required private files:", ", ".join(PINS))
        return 2
    try:
        records = replay(args.source)
    except ValueError as exc:
        if str(exc).startswith(("Missing Task 7C files:", "Digest mismatch for ")):
            print(exc)
        else:
            print("Replay blocked: invalid evidence or scope.")
        return 2
    except (OSError, KeyError, IndexError, TypeError, csv.Error, EOFError):
        print("Replay blocked: cannot read the required evidence.")
        return 2
    print("Verified retrospective replays:", len(records))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

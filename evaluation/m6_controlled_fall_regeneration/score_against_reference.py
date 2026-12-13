"""Score Checker predictions against the approved controlled-fall reference.

CPU only. Run after run_frozen_checker.py. Nothing is written, and the exit
status is non-zero, unless every input check below passes.

Reference (fails closed with BLOCKED, exit status 3):

* The reference join is a confidential CSV with one row per recording,
  ``seed,condition,reference_label[,case_id]``, covering exactly the cohort's
  20 seed/condition pairs, with reference_label ``violation_observed`` or
  ``no_violation_observed_within_validated_coverage`` and no duplicates.
* A reference approval record (see prepare_reference_approval.py) must
  bind the SHA-256 of the reference join, of the pinned cohort.json and of
  every source file the reference was built from (for example the sealed
  mapping and the adjudicated forms). Each source file is re-hashed here.
* The record must carry a valid SSH signature (ssh-keygen -Y sign, namespace
  m6-controlled-fall-reference-approval) by the approver it names, made with
  a key listed for that approver in reference_allowed_signers in this
  package. A typed name alone authorizes nothing: the signature is what is
  verified. The signers file in use must be byte-identical to the version
  on origin/main, so a key added locally, or only on a feature branch, is
  refused: keys count only once a reviewed pull request has merged them. The committed file
  lists no keys, so scoring stays BLOCKED until an approver's key is merged
  that way.
* The join and the approval record must be owned by the current user and not
  readable by group or others (mode 0600 or stricter).

Predictions (fails closed with INVALID_PREDICTIONS, exit status 2):

* PREDICTIONS.json must be listed with its SHA-256 in the SHA256SUMS.txt
  written next to it by run_frozen_checker.py, and must declare that no
  reference labels were read.
* Every set present must have exactly one prediction for each of the
  cohort's 20 seed/condition pairs: duplicates, missing pairs, unknown
  seeds or conditions, unknown sets, unknown statuses and unknown
  prediction labels are all rejected.

The reference contents are not copied to the output; only aggregate counts
are written, to a new directory with mode 0700. Recordings without an
executed prediction are counted in execution coverage and excluded from the
binary confusion matrix, as in Task 7C.

    python3 score_against_reference.py --cohort cohort.json \
        --predictions DIR/PREDICTIONS.json --reference-join JOIN.csv \
        --reference-approval APPROVAL.json --reference-approval-signature APPROVAL.json.sig \
        --output NEW_DIR
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from cohort_pins import UnverifiedCohort, load_verified_cohort
from common import (is_private, new_private_dir, read_sha256sums, sha256_file, wilson_interval,
                    write_new_json, write_private_text, write_sha256sums)

POSITIVE_LABEL = "violation_observed"
NEGATIVE_LABEL = "no_violation_observed_within_validated_coverage"
REFERENCE_LABELS = (POSITIVE_LABEL, NEGATIVE_LABEL)
APPROVAL_SCHEMA = "m6-controlled-fall-reference-approval-2.0"
SIGNATURE_NAMESPACE = "m6-controlled-fall-reference-approval"
ALLOWED_SIGNERS = Path(__file__).resolve().parent / "reference_allowed_signers"
PREDICTIONS_SCHEMA = "m6-controlled-fall-checker-predictions-1.0"
SETS = ("original", "regenerated")
STATUSES = ("EXECUTED", "NOT_EXECUTED_RUNNER_PROVENANCE_UNVERIFIED", "RECORDING_MISSING",
            "RECORDING_HASH_MISMATCH", "ERROR")
PREDICTION_LABELS = ("positive", "negative", "unresolved")


class ReferenceBlocked(Exception):
    """The reference or its provenance is not verified; scoring must not run."""


class InvalidPredictions(Exception):
    """The predictions are not exactly one valid record per seed/condition."""


def cohort_keys(cohort):
    return {(g["seed"], c) for g in cohort["groups"] for c in g["trials"]}


def load_reference(path, keys):
    """Read the join; it must cover exactly the cohort keys with valid labels."""
    with Path(path).open(newline="") as stream:
        reader = csv.DictReader(stream)
        missing_cols = {"seed", "condition", "reference_label"} - set(reader.fieldnames or ())
        if missing_cols:
            raise ReferenceBlocked(f"reference join lacks columns {sorted(missing_cols)}")
        rows = list(reader)
    reference = {}
    for i, r in enumerate(rows, start=2):
        try:
            key = (int(r["seed"]), r["condition"].strip())
        except (TypeError, ValueError):
            raise ReferenceBlocked(f"reference join line {i}: invalid seed {r.get('seed')!r}")
        label = (r["reference_label"] or "").strip()
        if label not in REFERENCE_LABELS:
            raise ReferenceBlocked(f"reference join line {i}: unexpected label {label!r}")
        if key not in keys:
            raise ReferenceBlocked(f"reference join line {i}: {key} is not in the cohort")
        if key in reference:
            raise ReferenceBlocked(f"reference join line {i}: duplicate row for {key}")
        reference[key] = label
    missing = sorted(keys - set(reference))
    if missing:
        raise ReferenceBlocked(f"reference join is missing {len(missing)} cohort recording(s): {missing}")
    return reference


def authorized_principals(allowed_signers):
    """Principals listed in an OpenSSH allowed_signers file (comments ignored)."""
    path = Path(allowed_signers)
    if not path.is_file():
        return []
    principals = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            principals.extend(p for p in line.split()[0].split(",") if p)
    return principals


AUTHORIZING_REF = "origin/main"


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          universal_newlines=True)


def verify_signers_provenance(allowed_signers):
    """The signers file in use must be byte-identical to the version merged to origin/main."""
    path = Path(allowed_signers).resolve()
    if shutil.which("git") is None:
        raise ReferenceBlocked("git is not available, so the signers file's provenance cannot be verified")
    top = _git(path.parent, "rev-parse", "--show-toplevel")
    if top.returncode != 0:
        raise ReferenceBlocked(f"{path.name} is not inside a git checkout, so its provenance cannot be verified")
    repo = Path(top.stdout.strip()).resolve()
    rel = path.relative_to(repo).as_posix()
    if _git(repo, "rev-parse", "--verify", "--quiet", AUTHORIZING_REF).returncode != 0:
        raise ReferenceBlocked(f"{AUTHORIZING_REF} is not available (run git fetch origin), so the signers "
                               "file cannot be shown to be merged")
    merged = subprocess.run(["git", "-C", str(repo), "show", f"{AUTHORIZING_REF}:{rel}"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if merged.returncode != 0:
        raise ReferenceBlocked(f"{rel} does not exist on {AUTHORIZING_REF}")
    if path.read_bytes() != merged.stdout:
        raise ReferenceBlocked(f"{rel} differs from the version merged to {AUTHORIZING_REF}; approver keys "
                               "count only after a reviewed merge (local or feature-branch keys are refused)")
    last = _git(repo, "log", "-1", "--format=%H", AUTHORIZING_REF, "--", rel).stdout.strip()
    return {"signers_file": rel, "authorizing_ref": AUTHORIZING_REF, "last_changed_by_commit": last,
            "authorizing_ref_commit": _git(repo, "rev-parse", AUTHORIZING_REF).stdout.strip()}


def verify_signature(approval_path, signature_path, identity, allowed_signers):
    """Verify an ssh-keygen -Y signature; return ssh-keygen's confirmation line."""
    principals = authorized_principals(allowed_signers)
    if not principals:
        raise ReferenceBlocked(
            f"no authorized reference approver is configured in {Path(allowed_signers).name}; an approver's "
            "SSH public key must be added there through a reviewed commit before scoring can run")
    signers_provenance = verify_signers_provenance(allowed_signers)
    if identity not in principals:
        raise ReferenceBlocked(f"approver {identity!r} is not an authorized signer in {Path(allowed_signers).name}")
    if not Path(signature_path).is_file():
        raise ReferenceBlocked(f"approval signature not found: {signature_path}")
    ssh_keygen = shutil.which("ssh-keygen")
    if ssh_keygen is None:
        raise ReferenceBlocked("ssh-keygen is not available, so the approval signature cannot be verified")
    with open(approval_path, "rb") as message:
        res = subprocess.run([ssh_keygen, "-Y", "verify", "-f", str(allowed_signers), "-I", identity,
                              "-n", SIGNATURE_NAMESPACE, "-s", str(signature_path)],
                             stdin=message, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             universal_newlines=True)
    if res.returncode != 0:
        raise ReferenceBlocked(f"approval signature does not verify for {identity!r}: "
                               f"{(res.stderr or res.stdout).strip()}")
    return {"ssh_keygen": res.stdout.strip() or res.stderr.strip(), **signers_provenance}


def verify_reference(join_path, approval_path, signature_path, cohort_path, keys,
                     allowed_signers=None):
    """Return (reference, approval, signature_report) only if the signed approval verifies."""
    allowed_signers = ALLOWED_SIGNERS if allowed_signers is None else allowed_signers
    for label, path in (("reference join", join_path), ("reference approval", approval_path)):
        if not Path(path).is_file():
            raise ReferenceBlocked(f"{label} not found: {path}")
        if not is_private(path):
            raise ReferenceBlocked(f"{label} {path} must be owned by you with mode 0600 or stricter")
    try:
        approval = json.loads(Path(approval_path).read_text())
    except Exception as exc:
        raise ReferenceBlocked(f"reference approval unreadable: {exc!r}")
    if approval.get("schema_version") != APPROVAL_SCHEMA:
        raise ReferenceBlocked(f"reference approval schema {approval.get('schema_version')!r}")
    identity = approval.get("approver_identity")
    if not isinstance(identity, str) or not identity.strip():
        raise ReferenceBlocked("reference approval names no approver identity")
    signature_report = verify_signature(approval_path, signature_path, identity, allowed_signers)
    if approval.get("cohort_sha256") != sha256_file(cohort_path):
        raise ReferenceBlocked("reference approval was made for a different cohort.json")
    if approval.get("reference_join_sha256") != sha256_file(join_path):
        raise ReferenceBlocked("reference join SHA-256 does not match the approval record")
    sources = approval.get("reference_sources")
    if not isinstance(sources, list) or not sources:
        raise ReferenceBlocked("reference approval lists no reference source files")
    for src in sources:
        path = Path(str(src.get("path", "")))
        if not path.is_file():
            raise ReferenceBlocked(f"reference source missing: {path}")
        if sha256_file(path) != src.get("sha256"):
            raise ReferenceBlocked(f"reference source changed since approval: {path}")
    reference = load_reference(join_path, keys)
    if approval.get("reference_rows") != len(reference):
        raise ReferenceBlocked("reference approval row count does not match the join")
    return reference, approval, signature_report


def validate_predictions(predictions_path, keys):
    """Return {set: {(seed, condition): prediction}} with exactly one valid record per key."""
    predictions_path = Path(predictions_path)
    sums_path = predictions_path.parent / "SHA256SUMS.txt"
    if not sums_path.is_file():
        raise InvalidPredictions(f"{sums_path} not found; predictions must come from run_frozen_checker.py")
    if read_sha256sums(sums_path).get(predictions_path.name) != sha256_file(predictions_path):
        raise InvalidPredictions(f"{predictions_path.name} does not match its SHA256SUMS.txt entry")
    doc = json.loads(predictions_path.read_text())
    if doc.get("schema_version") != PREDICTIONS_SCHEMA:
        raise InvalidPredictions(f"predictions schema {doc.get('schema_version')!r}")
    if doc.get("reference_labels_read") is not False:
        raise InvalidPredictions("predictions do not declare reference_labels_read = false")
    rows = doc.get("predictions")
    if not isinstance(rows, list) or not rows:
        raise InvalidPredictions("no predictions")
    by_set = {}
    for i, p in enumerate(rows):
        where = f"prediction {i}"
        which, seed, condition, status = p.get("set"), p.get("seed"), p.get("condition"), p.get("status")
        if which not in SETS:
            raise InvalidPredictions(f"{where}: unknown set {which!r}")
        if type(seed) is not int or (seed, condition) not in keys:
            raise InvalidPredictions(f"{where}: unknown seed/condition {(seed, condition)!r}")
        if status not in STATUSES:
            raise InvalidPredictions(f"{where}: unknown status {status!r}")
        label = p.get("binary_prediction")
        if status == "EXECUTED":
            if label not in PREDICTION_LABELS:
                raise InvalidPredictions(f"{where}: unknown prediction label {label!r}")
            if "outcome" not in p:
                raise InvalidPredictions(f"{where}: executed prediction has no Checker outcome")
        elif label is not None:
            raise InvalidPredictions(f"{where}: {status} record carries a prediction label {label!r}")
        bucket = by_set.setdefault(which, {})
        if (seed, condition) in bucket:
            raise InvalidPredictions(f"{where}: duplicate prediction for {which} {(seed, condition)}")
        bucket[(seed, condition)] = p
    for which, bucket in by_set.items():
        missing = sorted(keys - set(bucket))
        if missing:
            raise InvalidPredictions(f"set {which} is missing {len(missing)} prediction(s): {missing}")
    return by_set


def metric(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "value": numerator / denominator if denominator else None,
            "wilson_95": wilson_interval(numerator, denominator)}


def score(predictions, reference, which):
    """predictions: one validated record per key for this set (see validate_predictions)."""
    rows = [p for p in predictions if p["set"] == which]
    tp = fp = tn = fn = 0
    unresolved = not_executed = 0
    for p in rows:
        truth = reference[(p["seed"], p["condition"])]
        if p["status"] != "EXECUTED":
            not_executed += 1
            continue
        if p["binary_prediction"] == "unresolved":
            unresolved += 1
            continue
        positive = p["binary_prediction"] == "positive"
        if truth == POSITIVE_LABEL:
            tp, fn = tp + positive, fn + (not positive)
        else:
            fp, tn = fp + positive, tn + (not positive)
    scored = tp + fp + tn + fn
    f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None
    return {"set": which, "recordings": len(rows), "executed": len(rows) - not_executed,
            "not_executed": not_executed, "executed_unresolved": unresolved, "scored": scored,
            "confusion": {"TP": tp, "FP": fp, "TN": tn, "FN": fn},
            "precision": metric(tp, tp + fp), "recall": metric(tp, tp + fn),
            "specificity": metric(tn, tn + fp), "accuracy": metric(tp + tn, scored),
            "f1": f1, "execution_coverage": metric(len(rows) - not_executed, len(rows)),
            "decision_coverage_among_executed": metric(scored, len(rows) - not_executed)}


def markdown(results):
    def fmt(m):
        if m["value"] is None:
            return f"{m['numerator']}/{m['denominator']} (n/a)"
        lo, hi = m["wilson_95"]
        return f"{m['numerator']}/{m['denominator']} = {100*m['value']:.1f}% [{100*lo:.0f}, {100*hi:.0f}]"
    lines = ["# Controlled-fall Checker scores", "",
             "Brackets are 95% Wilson intervals; recordings and conditions are clustered in matched groups, "
             "so the intervals understate uncertainty.", "",
             "| Measure | " + " | ".join(r["set"] for r in results) + " |",
             "|---|" + "---|" * len(results)]
    for key in ("execution_coverage", "decision_coverage_among_executed", "precision", "recall",
                "specificity", "accuracy"):
        lines.append(f"| {key} | " + " | ".join(fmt(r[key]) for r in results) + " |")
    lines.append("| F1 | " + " | ".join(f"{100*r['f1']:.1f}%" if r["f1"] is not None else "n/a"
                                          for r in results) + " |")
    lines.append("| TP/FP/TN/FN | " + " | ".join("{TP}/{FP}/{TN}/{FN}".format(**r["confusion"])
                                                 for r in results) + " |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--reference-join", type=Path, required=True)
    parser.add_argument("--reference-approval", type=Path, required=True)
    parser.add_argument("--reference-approval-signature", type=Path, required=True,
                        help="ssh-keygen -Y signature of the approval record (APPROVAL.json.sig)")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    os.umask(0o077)
    try:
        cohort = load_verified_cohort(args.cohort)
    except UnverifiedCohort as exc:
        print(f"BLOCKED: human-reference scoring not run: {exc}", file=sys.stderr)
        return 3
    keys = cohort_keys(cohort)
    try:
        reference, approval, signature_report = verify_reference(
            args.reference_join, args.reference_approval, args.reference_approval_signature, args.cohort, keys)
    except ReferenceBlocked as exc:
        print(f"BLOCKED: human-reference scoring not run: {exc}", file=sys.stderr)
        return 3
    try:
        by_set = validate_predictions(args.predictions, keys)
    except InvalidPredictions as exc:
        print(f"INVALID_PREDICTIONS: scoring not run: {exc}", file=sys.stderr)
        return 2
    results = [score(list(by_set[s].values()), reference, s) for s in sorted(by_set)]
    out = new_private_dir(args.output)
    write_new_json(out / "SCORES.json", {
        "schema_version": "m6-controlled-fall-scores-1.2",
        "cohort_sha256": sha256_file(args.cohort),
        "predictions_sha256": sha256_file(args.predictions),
        "reference_join_sha256": sha256_file(args.reference_join),
        "reference_approval_sha256": sha256_file(args.reference_approval),
        "reference_approval_signature_sha256": sha256_file(args.reference_approval_signature),
        "reference_approver_identity": approval["approver_identity"],
        "reference_signature_verification": signature_report,
        "reference_rows_copied": False, "results": results}, private=True)
    write_private_text(out / "SCORES.md", markdown(results))
    write_sha256sums(out, private=True)
    print(markdown(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Write the approval record that the approver must sign before scoring.

CPU only. Run on Hestia after the reference join has been built from the
sealed mapping and the approved reviewer reference. The record binds the
SHA-256 of the join, of the pinned cohort.json and of every source file the
join was built from, and names the approver identity. It is written with
mode 0600.

Writing the record approves nothing. Scoring accepts it only with a valid
SSH signature by that identity, made with a key listed for it in
reference_allowed_signers (added through a reviewed commit):

    python3 prepare_reference_approval.py --cohort cohort.json \
        --reference-join JOIN.csv --source "sealed mapping=/path/SEALED.json" \
        --source "adjudicated reference=/path/REFERENCE.csv" \
        --approver-identity IDENTITY --output APPROVAL.json
    ssh-keygen -Y sign -f ~/.ssh/APPROVER_KEY -n m6-controlled-fall-reference-approval APPROVAL.json

The second command, run by the approver with their own private key, writes
APPROVAL.json.sig. Nothing here reads or prints the reference labels beyond
checking them.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from cohort_pins import UnverifiedCohort, load_verified_cohort
from common import is_private, sha256_file, write_new_json
from score_against_reference import (ALLOWED_SIGNERS, APPROVAL_SCHEMA, SIGNATURE_NAMESPACE, ReferenceBlocked,
                                     authorized_principals, cohort_keys, load_reference)


def build_approval(cohort_path, join_path, sources, approver_identity, notes=None):
    try:
        cohort = load_verified_cohort(cohort_path)
    except UnverifiedCohort as exc:
        raise ReferenceBlocked(str(exc))
    if not is_private(join_path):
        raise ReferenceBlocked(f"reference join {join_path} must be owned by you with mode 0600 or stricter")
    reference = load_reference(join_path, cohort_keys(cohort))
    if not approver_identity or not approver_identity.strip():
        raise ReferenceBlocked("an approver identity is required")
    rows = []
    for item in sources:
        description, sep, path = item.partition("=")
        path = Path(path)
        if not sep or not description.strip() or not path.is_file():
            raise ReferenceBlocked(f"--source must be DESCRIPTION=EXISTING_FILE, got {item!r}")
        rows.append({"description": description.strip(), "path": str(path.resolve()),
                     "sha256": sha256_file(path)})
    if not rows:
        raise ReferenceBlocked("at least one --source file is required")
    return {
        "schema_version": APPROVAL_SCHEMA,
        "approver_identity": approver_identity.strip(),
        "signature_namespace": SIGNATURE_NAMESPACE,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "cohort_sha256": sha256_file(cohort_path),
        "reference_join_path": str(Path(join_path).resolve()),
        "reference_join_sha256": sha256_file(join_path),
        "reference_rows": len(reference),
        "reference_sources": rows,
        "notes": notes,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--reference-join", type=Path, required=True)
    parser.add_argument("--source", action="append", default=[],
                        help="DESCRIPTION=PATH of a file the join was built from (repeatable)")
    parser.add_argument("--approver-identity", required=True,
                        help="the approver's principal in reference_allowed_signers")
    parser.add_argument("--notes")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    os.umask(0o077)
    try:
        approval = build_approval(args.cohort, args.reference_join, args.source, args.approver_identity, args.notes)
    except ReferenceBlocked as exc:
        print(f"BLOCKED: approval record not written: {exc}", file=sys.stderr)
        return 3
    write_new_json(args.output, approval, private=True)
    print(f"wrote {args.output} (mode 0600); it is not an approval until signed:")
    print(f"  ssh-keygen -Y sign -f <approver private key> -n {SIGNATURE_NAMESPACE} {args.output}")
    if approval["approver_identity"] not in authorized_principals(ALLOWED_SIGNERS):
        print(f"note: {approval['approver_identity']!r} is not yet an authorized signer in "
              f"{ALLOWED_SIGNERS.name}, so scoring will stay BLOCKED until their key is added "
              "through a reviewed commit", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

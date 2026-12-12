"""Write the approval record that unblocks human-reference scoring.

CPU only. Run on Hestia by the person approving the reference, after the
reference join has been built from the sealed mapping and the approved
reviewer reference. The record binds the SHA-256 of the join, of
cohort.json and of every source file the join was built from, and names the
approvers. It is written with mode 0600 and its own SHA-256 is printed: pass
that value to score_against_reference.py as --reference-approval-sha256.
Nothing here reads or prints the reference labels beyond checking them.

    python3 prepare_reference_approval.py --cohort cohort.json \
        --reference-join JOIN.csv --source "sealed mapping=/path/SEALED.json" \
        --source "adjudicated reference=/path/REFERENCE.csv" \
        --approved-by "Name" --output APPROVAL.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from common import is_private, sha256_file, write_new_json
from score_against_reference import APPROVAL_SCHEMA, ReferenceBlocked, cohort_keys, load_reference


def build_approval(cohort_path, join_path, sources, approvers, notes=None):
    cohort = json.loads(Path(cohort_path).read_text())
    if not is_private(join_path):
        raise ReferenceBlocked(f"reference join {join_path} must be owned by you with mode 0600 or stricter")
    reference = load_reference(join_path, cohort_keys(cohort))
    if not approvers or not all(a.strip() for a in approvers):
        raise ReferenceBlocked("at least one approver is required")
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
        "status": "APPROVED",
        "approved_by": [a.strip() for a in approvers],
        "approved_utc": datetime.now(timezone.utc).isoformat(),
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
    parser.add_argument("--approved-by", action="append", default=[], help="approver name (repeatable)")
    parser.add_argument("--notes")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    os.umask(0o077)
    try:
        approval = build_approval(args.cohort, args.reference_join, args.source, args.approved_by, args.notes)
    except ReferenceBlocked as exc:
        print(f"BLOCKED: approval not written: {exc}", file=sys.stderr)
        return 3
    write_new_json(args.output, approval, private=True)
    print(f"wrote {args.output} (mode 0600)")
    print(f"reference approval SHA-256: {sha256_file(args.output)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

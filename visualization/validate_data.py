"""Run required published saved-result validators; missing validators fail closed."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

VALIDATORS = [
    "evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/validate_publication.py",
    "evaluation/m4_20261127/rq4/finalized_results/validate_public_results.py",
]


def validate_repository(repo_root: Path, runner=subprocess.run, emit=print) -> int:
    """Validate all required scripts from a normalized repository root.

    Returns nonzero if any required validator is unavailable or returns a failure code.
    """
    repo_root = Path(repo_root).expanduser().resolve()
    failed = False
    for relative in VALIDATORS:
        script = (repo_root / relative).resolve()
        if not script.is_file():
            emit(f"{relative} UNAVAILABLE: required validator is missing")
            failed = True
            continue
        result = runner([sys.executable, str(script)], cwd=repo_root)
        if result.returncode == 0:
            emit(f"{relative} PASS")
        else:
            emit(f"{relative} FAIL (exit {result.returncode})")
            failed = True
    return int(failed)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True,
                        help="absolute or relative path to the repository checkout")
    args = parser.parse_args(argv)
    raise SystemExit(validate_repository(args.repo_root))


if __name__ == "__main__":
    main()

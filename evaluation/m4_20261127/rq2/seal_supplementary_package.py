#!/usr/bin/env python3
"""Create/check a complete digest inventory for the supplementary RQ2 package."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RQ2 = ROOT / "evaluation/m4_20261127/rq2"
OUT = RQ2 / "SUPPLEMENTARY_PACKAGE_MANIFEST.json"
TRACKED = [
    "evaluation/m4_20261127/rq2/expanded_evaluation/SUPPLEMENTARY_FAILURE_ABSTENTION_REPORT.md",
    "evaluation/m4_20261127/rq2/expanded_evaluation/FAILURE_ABSTENTION_ANALYSIS.md",
    "evaluation/m4_20261127/rq2/expanded_evaluation/build_supplementary_analysis.py",
    "evaluation/m4_20261127/rq2/expanded_evaluation/render_trajectory_figures.swift",
    "evaluation/m4_20261127/rq2/expanded_evaluation/seal_supplementary_outputs.py",
    "evaluation/m4_20261127/rq2/expanded_evaluation/test_supplementary_analysis.py",
    "evaluation/m4_20261127/rq2/expanded_evaluation/failure_abstention_analysis.py",
    "evaluation/m4_20261127/rq2/expanded_evaluation/test_failure_abstention.py",
    "evaluation/m4_20261127/rq2/seal_supplementary_package.py",
    "README.md",
    "evaluation/m4_20261127/MILESTONE4_RESULTS.md",
    "evaluation/m4_20261127/integration/CURRENT_INTEGRATION_STATUS.md",
    "evaluation/m4_20261127/integration/EXPERIMENT_REPRODUCTION_INDEX.md",
    "evaluation/m4_20261127/EXPERIMENT_REGISTRY.md",
    "evaluation/m4_20261127/integration/GSN_HUMAN_REVIEW/README.md",
    "evaluation/m4_20261127/integration/GSN_HUMAN_REVIEW/SHA256SUMS.txt",
]

def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def build():
    files = {name: sha(ROOT / name) for name in TRACKED}
    generated = RQ2 / "expanded_evaluation/supplementary_results"
    for path in sorted(generated.iterdir()):
        if path.is_file():
            files[str(path.relative_to(ROOT))] = sha(path)
    old = RQ2 / "expanded_evaluation/failure_abstention_results"
    for path in sorted(old.iterdir()):
        if path.is_file():
            files[str(path.relative_to(ROOT))] = sha(path)
    evidence = json.loads((generated / "PROVENANCE.json").read_text())
    return {
        "package": "RQ2 detailed failure and abstention supplementary analysis",
        "base_commit": "d4bca21",
        "branch": "codex/rq2-supplementary-failure-analysis",
        "source_input_sha256": evidence["inputs"],
        "artifact_sha256": files,
        "preservation": {"frozen_predictions_changed": False, "reference_labels_changed": False, "historical_metrics_changed": False},
        "private_inputs_included": False,
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = json.dumps(build(), indent=2, sort_keys=True) + "\n"
    if args.check:
        if not OUT.exists() or OUT.read_text() != result:
            raise SystemExit("supplementary package manifest differs; rerun without --check")
        print("PASS: supplementary package digests match the committed manifest")
    else:
        OUT.write_text(result)
        print(f"Wrote {OUT}")

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Write provenance and a checksum inventory for the publication package."""
import hashlib
from importlib.metadata import version
import json
import platform
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    import h5py
    import numpy

    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    summary = json.loads((HERE / "results/ANALYSIS_SUMMARY.json").read_text())
    provenance = {
        "experiment": "Integrated Safety-Case Evidence-Grounding Robustness Evaluation",
        "protocol": protocol["protocol"],
        "protocol_sha256": sha(HERE / "PROTOCOL.json"),
        "mutation_manifest_sha256": sha(HERE / "MUTATION_MANIFEST.json"),
        "runner_sha256": sha(HERE / "run_evaluation.py"),
        "analysis_generator_sha256": sha(HERE / "analyze_results.py"),
        "renderer_sha256": sha(HERE / "render_figures.swift"),
        "parent_and_validator_sha256": protocol["parent_and_validator_sha256"],
        "runtime": {"python": sys.version, "platform": platform.platform(), "architecture": platform.machine(),
                    "jsonschema": version("jsonschema"), "h5py": h5py.__version__, "numpy": numpy.__version__,
                    "gpu_used": False, "model_inference": False, "simulation": False},
        "result_counts": {"mutations": summary["mutation_cases"], "controls": summary["valid_control_acceptance"]["denominator"],
                          "mutations_detected": summary["mutation_detection"]["detected"],
                          "controls_accepted": summary["valid_control_acceptance"]["accepted"],
                          "independent_execution_clusters": summary["independent_execution_clusters"]},
        "parent_artifacts_modified": False,
        "frozen_results_modified": False,
        "checker_admission_created": False,
        "physical_evidence_or_human_judgment_created": False,
        "private_artifacts_included": False,
        "overleaf_modified": False,
    }
    (HERE / "PROVENANCE.json").write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n")
    files = [p for p in HERE.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt" and "__pycache__" not in p.parts]
    lines = [f"{sha(p)}  {p.relative_to(ROOT)}" for p in sorted(files)]
    (HERE / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n")
    print(f"sealed {len(files)} files")


if __name__ == "__main__":
    main()

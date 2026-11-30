"""Generate figures from published saved results into a new, isolated output directory."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from .common import git_commit, sha
from .figures.render import render

RESULTS_SOURCE_COMMIT = "14d10980ddeef236b689370b33b0d53f4a9844f2"

ALIASES = {
    "F01": "F01_framework_architecture", "F02": "F02_critic_workflow",
    "F03": "F03_retrieval_performance", "F04": "F04_retrieval_outcomes",
    "F05": "F05_checker_transfer", "F06": "F06_checker_classification",
    "F06_combined": "F06_combined_checker_results", "F07": "F07_controlled_fall_trajectory",
    "F08": "F08_critic_mutation_heatmaps", "F09": "F09_critic_tradeoff",
    "F10": "F10_revision_outcome_matrix", "F11": "F11_genuine_GSN",
    "F11V": "F11_genuine_GSN_verbatim", "F11_OBJ1": "F11_object_cream_cheese",
    "F11_OBJ2": "F11_object_ketchup", "F11_OBJ3": "F11_object_orange_juice",
    "F11_OBJ4": "F11_object_milk", "F11_OBJ5": "F11_object_butter",
    "F12": "F12_GSN_revision_comparison", "F13": "F13_retrieval_planning_remediation",
}
IDS = list(ALIASES)


def _parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True,
                        help="a new or empty directory reserved for this generation run")
    parser.add_argument("--figure", choices=IDS)
    parser.add_argument("--presentation", action="store_true")
    parser.add_argument("--rq4-detail-root", type=Path)
    parser.add_argument("--trajectory-csv", type=Path)
    parser.add_argument("--approved-labels-csv", type=Path)
    parser.add_argument("--source-manifest", type=Path,
                        help="authorized F07 extraction/source-binding manifest")
    parser.add_argument("--source-manifest-sha256", help="independently supplied manifest SHA-256")
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    repo_root = args.repo_root.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    if not repo_root.is_dir():
        raise SystemExit(f"repository root does not exist: {repo_root}")
    if output_dir.exists() and (not output_dir.is_dir() or any(output_dir.iterdir())):
        raise SystemExit(f"refusing to reuse non-empty output directory: {output_dir}; choose a new run directory")
    output_dir.mkdir(parents=True, exist_ok=True)

    figures = [args.figure] if args.figure else IDS
    work_dir = output_dir / ".working"
    work_dir.mkdir()
    records = []
    try:
        for figure_id in figures:
            temp = work_dir / figure_id
            status = render(
                figure_id, repo_root, temp, args.presentation, args.rq4_detail_root,
                args.trajectory_csv, args.approved_labels_csv,
                args.source_manifest, args.source_manifest_sha256,
            )
            base = ALIASES[figure_id]
            source_record = json.loads((temp / f"{figure_id}.provenance.json").read_text())
            outputs = []
            if status == "generated":
                for ext in ("pdf", "svg", "png"):
                    folder = output_dir / ext
                    folder.mkdir(exist_ok=True)
                    target = folder / f"{base}.{ext}"
                    shutil.copy2(temp / f"{figure_id}.{ext}", target)
                    outputs.append({"path": target.relative_to(output_dir).as_posix(), "sha256": sha(target)})
                print(f"{figure_id} generated")
            else:
                print(f"{figure_id} BLOCKED: required authorized source input unavailable")

            for suffix in ("data.json", "provenance.json"):
                shutil.copy2(temp / f"{figure_id}.{suffix}", output_dir / f"{base}.{suffix}")
            source_record["outputs"] = outputs
            records.append(source_record)

        manifest = {
            "source_commit": RESULTS_SOURCE_COMMIT,
            "generation_commit": git_commit(repo_root),
            "generation_run_figures": figures,
            "figures": records,
        }
        provenance_dir = output_dir / "provenance"
        provenance_dir.mkdir(exist_ok=True)
        (provenance_dir / "figure_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    main()

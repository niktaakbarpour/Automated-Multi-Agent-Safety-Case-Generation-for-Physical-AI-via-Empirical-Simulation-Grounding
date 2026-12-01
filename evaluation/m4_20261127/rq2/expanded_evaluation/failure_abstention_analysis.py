#!/usr/bin/env python3
"""Recompute the public RQ2 transfer and abstention summary from frozen rows."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
RQ2 = HERE.parent
ROOT = RQ2.parents[2]
PREDICTIONS = ROOT / "evaluation/r1_v3_generalization/execution/predictions.json"
SEAL = ROOT / "evaluation/r1_v3_generalization/execution/PREDICTION_SEAL.json"
ROWS = HERE / "CHECKER_CASE_RESULTS.csv"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_rows():
    with ROWS.open(newline="") as f:
        return list(csv.DictReader(f))


def summarize(rows, partition):
    selected = [r for r in rows if r["partition"] == partition]
    applicable = [r for r in selected if r["applicability"] == "applies"]
    abstain = [r for r in applicable if r["abstention"].lower() == "true"]
    determinate = [r for r in applicable if r["abstention"].lower() == "false"]
    runs = {r["canonical_execution_id"] for r in selected}
    by_run = Counter(r["canonical_execution_id"] for r in selected)
    return {
        "executions": len(runs),
        "object_units": len(selected),
        "objects_per_execution": sorted(set(by_run.values())),
        "applicable_units": len(applicable),
        "not_applicable_units": sum(r["applicability"] == "does_not_apply" for r in selected),
        "determinate_decisions": len(determinate),
        "abstentions": len(abstain),
        "decision_coverage": len(determinate) / len(applicable) if applicable else None,
        "abstention_rate": len(abstain) / len(applicable) if applicable else None,
        "decision_outcomes": dict(sorted(Counter(r["checker_decision"] for r in determinate).items())),
        "abstention_reasons": dict(sorted(Counter(r["abstention_reason"] or "unspecified" for r in abstain).items())),
    }


def build():
    rows = [r for r in load_rows() if r["population"] == "same_scene_generalization_60"]
    predictions = json.loads(PREDICTIONS.read_text())
    seal = json.loads(SEAL.read_text())
    pred_digest = sha(PREDICTIONS)
    expected_digest = seal["files"]["predictions.json"]
    assert pred_digest == expected_digest
    assert len(rows) == len(predictions) == 300
    assert {(r["canonical_execution_id"], r["object_id"]) for r in rows} == {
        (p["run_id"], p["canonical_object_id"]) for p in predictions
    }
    partition_by_run = {p["run_id"]: p["partition"] for p in predictions}
    for row in rows:
        row["partition"] = partition_by_run[row["canonical_execution_id"]]
    table = {
        "same_task_reserved": summarize(rows, "same_task_reserved"),
        "cross_task_same_scene": summarize(rows, "cross_task_same_scene"),
    }
    assert table["same_task_reserved"]["executions"] == 10
    assert table["same_task_reserved"]["determinate_decisions"] == 20
    assert table["cross_task_same_scene"]["executions"] == 50
    assert table["cross_task_same_scene"]["abstentions"] == 100
    return {
        "title": "RQ2 same-scene task-transfer failure and abstention analysis",
        "scope": "Frozen, unlabeled R1 v3 predictions; coverage and abstention only.",
        "source": {
            "prediction_file": "evaluation/r1_v3_generalization/execution/predictions.json",
            "prediction_sha256": pred_digest,
            "prediction_seal_file": "evaluation/r1_v3_generalization/execution/PREDICTION_SEAL.json",
            "prediction_seal_sha256": sha(SEAL),
            "case_rows_file": "evaluation/m4_20261127/rq2/expanded_evaluation/CHECKER_CASE_RESULTS.csv",
            "case_rows_sha256": sha(ROWS),
            "repository_base_commit": "d4bca21",
            "relationship": "Case rows matched bijectively to frozen predictions by execution and object identifiers; prediction digest matches seal.",
        },
        "cohorts": table,
        "exclusions": {
            "cross_scene_mapping_gate_rejected_executions": 38,
            "interpretation": "Mapping eligibility rejections; not evaluated checker cases and not abstentions.",
            "earlier_development_and_calibration": "Separate cohorts, excluded from this comparison.",
            "reference_labels": "None for the 60-execution generalization cohort; no accuracy or violation-detection metric is estimated.",
        },
    }


def write(out: Path):
    result = build()
    out.mkdir(parents=True, exist_ok=True)
    (out / "SUMMARY.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    with (out / "TABLE.csv").open("w", newline="") as f:
        fields = ["partition", "executions", "object_units", "applicable_units", "not_applicable_units", "determinate_decisions", "abstentions", "decision_coverage", "abstention_rate"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for partition, s in result["cohorts"].items():
            writer.writerow({"partition": partition, **{k: s[k] for k in fields if k != "partition"}})
    tex = r"""\begin{table}[t]
\centering
\caption{Decision coverage and abstention by same-scene task partition. The 60 executions contribute five object units each. Coverage is calculated among applicable object units; no independent reference labels are available for this cohort.}
\label{tab:rq2-transfer-abstention}
\begin{tabular}{lrrrrrr}
\toprule
Partition & Executions & Applicable & N/A & Decisions & Abstentions & Coverage \\
\midrule
Same-task reserved & 10 & 20 & 30 & 20 & 0 & 100\% \\
Cross-task same-scene & 50 & 100 & 150 & 0 & 100 & 0\% \\
\bottomrule
\end{tabular}
\end{table}
"""
    (out / "TABLE.tex").write_text(tex)
    svg = '''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="520" viewBox="0 0 960 520">
<rect width="960" height="520" fill="#ffffff"/>
<style>text{font-family:Arial,Helvetica,sans-serif;fill:#202b3c}.title{font-size:25px;font-weight:700}.sub{font-size:15px;fill:#526174}.label{font-size:17px;font-weight:600}.small{font-size:14px;fill:#526174}.axis{stroke:#9aa7b5;stroke-width:1}.grid{stroke:#e1e7ed;stroke-width:1}.bar{fill:#286c91}.abstain{fill:#c66052}.na{fill:#d9e1e8}.value{font-size:16px;font-weight:700}</style>
<text x="56" y="50" class="title">RQ2 decision coverage and abstention by task partition</text>
<text x="56" y="78" class="sub">Rates use applicable object units only; each execution contributes five object units.</text>
<line x1="250" y1="125" x2="250" y2="385" class="axis"/><line x1="250" y1="385" x2="850" y2="385" class="axis"/>
<line x1="250" y1="385" x2="850" y2="385" class="grid"/><line x1="250" y1="255" x2="850" y2="255" class="grid"/><line x1="250" y1="125" x2="850" y2="125" class="grid"/>
<text x="210" y="390" class="small">0%</text><text x="200" y="260" class="small">50%</text><text x="190" y="130" class="small">100%</text>
<text x="56" y="210" class="label">Same-task reserved</text><text x="56" y="236" class="small">10 executions · 20 applicable</text>
<rect x="250" y="155" width="600" height="65" rx="5" class="bar"/><text x="865" y="194" class="value">100% coverage</text>
<text x="56" y="312" class="label">Cross-task, same-scene</text><text x="56" y="338" class="small">50 executions · 100 applicable</text>
<rect x="250" y="275" width="600" height="65" rx="5" class="abstain"/><text x="865" y="314" class="value">100% abstention</text>
<text x="250" y="425" class="small">Same-task abstention: 0/20</text><text x="548" y="425" class="small">Cross-task decisions: 0/100</text>
<rect x="56" y="462" width="848" height="34" rx="4" fill="#f2f5f8"/><text x="70" y="484" class="small">Coverage only: the 60-execution cohort has no independent reference labels. Cross-scene mapping exclusions are not shown as abstentions.</text>
</svg>'''
    (out / "figure.svg").write_text(svg)
    manifest = {
        "generator": "failure_abstention_analysis.py",
        "generator_sha256": sha(Path(__file__).resolve()),
        "inputs": result["source"],
        "outputs": {},
        "scope": result["scope"],
    }
    for name in ("SUMMARY.json", "TABLE.csv", "TABLE.tex", "figure.svg"):
        manifest["outputs"][name] = sha(out / name)
    (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE / "failure_abstention_results")
    args = parser.parse_args()
    print(json.dumps(write(args.output), indent=2))

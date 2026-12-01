#!/usr/bin/env python3
"""Summarize frozen CPU mutation outputs without rerunning validators."""
import csv
import hashlib
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
LABELS = {
    "M01": "Unsupported safety conclusion", "M02": "Fabricated evidence ID",
    "M03": "Context-only promotion", "M04": "Execution identity",
    "M05": "Protected-object identity", "M06": "Temporal scope",
    "M07": "Evidence-gap removal", "M08": "Checker admission",
    "M09": "Requirement version", "M10": "Broken GSN edge",
    "M11": "Reasoning provenance", "M12": "Cross-object evidence",
}


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    with (RESULTS / "PER_CASE_RESULTS.csv").open(newline="", encoding="utf-8") as stream:
        cases = list(csv.DictReader(stream))
    mutations = [r for r in cases if r["family_id"] != "CTRL"]
    controls = [r for r in cases if r["family_id"] == "CTRL"]
    by_family = defaultdict(list)
    for row in mutations:
        by_family[row["family_id"]].append(row)
    family_rows = []
    for family_id, label in LABELS.items():
        rows = by_family[family_id]
        detected = sum(r["intended_defect_detected"] == "True" for r in rows)
        family_rows.append({"family_id": family_id, "family": label, "cases": len(rows), "detected": detected,
                            "undetected": len(rows)-detected, "detection_rate": f"{detected/len(rows):.6f}",
                            "primary_stage": Counter(r["actual_validation_stage"] for r in rows).most_common(1)[0][0],
                            "execution_clusters": 1})
    write_csv(RESULTS / "MUTATION_FAMILY_SUMMARY.csv", family_rows)
    by_stage = defaultdict(list)
    for row in mutations:
        by_stage[row["actual_validation_stage"]].append(row)
    stage_rows = []
    order = ["drafter_request", "drafter_argument", "integrated_handoff", "critic_input_validation", "critic_rules", "critic_completed"]
    for stage in order:
        rows = by_stage[stage]
        detected = sum(r["intended_defect_detected"] == "True" for r in rows)
        stage_rows.append({"stage": stage, "mutation_cases_reaching_stage": len(rows),
                           "intended_defects_detected": detected,
                           "stage_detection_rate": f"{detected/len(rows):.6f}" if rows else "NA",
                           "case_ids": ";".join(r["case_id"] for r in rows), "execution_clusters": 1})
    write_csv(RESULTS / "VALIDATOR_STAGE_SUMMARY.csv", stage_rows)
    family_counts = Counter(r["family_id"] for r in mutations)
    detected = sum(r["intended_defect_detected"] == "True" for r in mutations)
    accepted = sum(r["actual_outcome"] == "accepted" for r in controls)
    wall = sorted(float(r["runtime_wall_ms"]) for r in cases)
    summary = {
        "protocol_sha256": hashlib.sha256((HERE / "PROTOCOL.json").read_bytes()).hexdigest(),
        "mutation_cases": len(mutations), "mutation_families": len(family_counts),
        "families_detected": sum(int(r["cases"]) == int(r["detected"]) for r in family_rows),
        "mutation_detection": {"detected": detected, "denominator": len(mutations), "rate": detected/len(mutations)},
        "valid_control_acceptance": {"accepted": accepted, "denominator": len(controls), "rate": accepted/len(controls)},
        "false_rejection": {"rejected": len(controls)-accepted, "denominator": len(controls), "rate": (len(controls)-accepted)/len(controls)},
        "undetected_mutation": {"count": len(mutations)-detected, "denominator": len(mutations), "rate": (len(mutations)-detected)/len(mutations)},
        "unexpected_acceptances": [r["case_id"] for r in mutations if r["intended_defect_detected"] != "True"],
        "unexpected_rejections": [r["case_id"] for r in controls if r["actual_outcome"] != "accepted"],
        "family_counts": dict(family_counts),
        "stage_counts": {r["stage"]: int(r["mutation_cases_reaching_stage"]) for r in stage_rows},
        "runtime_wall_ms": {"mean": statistics.mean(wall), "median": statistics.median(wall), "p95": wall[int(.95*(len(wall)-1))]},
        "runtime_cpu_ms": {"mean": statistics.mean(float(r["runtime_cpu_ms"]) for r in cases),
                           "median": statistics.median(float(r["runtime_cpu_ms"]) for r in cases)},
        "independent_execution_clusters": 1, "effective_independent_n": 1,
        "independence_note": "All object-level cases share one Task 8A execution and recurring statement template; rates are descriptive coverage counts.",
    }
    (RESULTS / "ANALYSIS_SUMMARY.json").write_text(json.dumps(summary, indent=2)+"\n")
    bs = chr(92)
    row_end = " " + bs + bs + "\n"
    table = [bs+"begin{table}[t]\n", bs+"centering\n",
             bs+"caption{Mutation-family detection across five related graphs from one Task 8A execution; not independent trials.}\n",
             bs+"label{tab:grounding-family}\n", bs+"begin{tabular}{lrrr}\n", bs+"toprule\n",
             "Mutation family & Detected & Cases & Rate " + bs+bs+"\n", bs+"midrule\n"]
    for row in family_rows:
        table.append(f"{row['family']} & {row['detected']} & {row['cases']} & {100*float(row['detection_rate']):.0f}"+bs+"%"+row_end)
    table += [bs+"bottomrule\n", bs+"end{tabular}\n", bs+"end{table}\n\n",
              bs+"begin{table}[t]\n", bs+"centering\n", bs+"caption{First stage producing the predeclared detection signal.}\n",
              bs+"label{tab:grounding-stage}\n", bs+"begin{tabular}{lrrr}\n", bs+"toprule\n",
              "Stage & Cases & Detected & Rate " + bs+bs+"\n", bs+"midrule\n"]
    for row in stage_rows:
        if int(row["mutation_cases_reaching_stage"]):
            label = row["stage"].replace("_", bs+"_")
            rate = 100*float(row["stage_detection_rate"])
            table.append(f"{label} & {row['mutation_cases_reaching_stage']} & {row['intended_defects_detected']} & {rate:.0f}"+bs+"%"+row_end)
    table += [bs+"bottomrule\n", bs+"end{tabular}\n", bs+"end{table}\n"]
    (RESULTS / "PUBLICATION_TABLES.tex").write_text("".join(table))
    write_svg_family(family_rows)
    write_svg_stage(stage_rows)
    print(json.dumps(summary, indent=2))


def write_svg_family(rows):
    x0, bw = 440, 620
    p = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="660" viewBox="0 0 1200 660">',
         '<rect width="100%" height="100%" fill="white"/>',
         '<style>text{font-family:Arial,sans-serif;fill:#243247}.title{font-size:25px;font-weight:bold}.sub{font-size:15px;fill:#566579}.label{font-size:16px}.small{font-size:13px;fill:#566579}.grid{stroke:#dde4eb;stroke-width:1}</style>',
         '<text x="48" y="42" class="title">Mutation-family detection in the Task 8A evidence-grounding evaluation</text>',
         '<text x="48" y="68" class="sub">One genuine execution · 12 families · 52 mutation cases · repeated object graphs are correlated</text>']
    for tick in (0,.25,.5,.75,1):
        x=x0+tick*bw; p += [f'<line x1="{x}" y1="98" x2="{x}" y2="594" class="grid"/>',f'<text x="{x-12}" y="622" class="small">{tick:.0%}</text>']
    for i,row in enumerate(rows):
        y=104+i*40; rate=float(row["detection_rate"])
        p += [f'<text x="48" y="{y+18}" class="label">{row["family"]}</text>',f'<rect x="{x0}" y="{y}" width="{bw}" height="24" rx="3" fill="#e8edf2"/>',f'<rect x="{x0}" y="{y}" width="{bw*rate}" height="24" rx="3" fill="#28789b"/>',f'<text x="{x0+bw+15}" y="{y+18}" class="label">{row["detected"]}/{row["cases"]}</text>']
    p += ['<text x="48" y="650" class="small">Detection means the predeclared rule signal appeared; no physical safety conclusion is tested.</text>','</svg>']
    (RESULTS/"MUTATION_FAMILY_DETECTION.svg").write_text("\n".join(p))


def write_svg_stage(rows):
    rows=[r for r in rows if int(r["mutation_cases_reaching_stage"])]; x0,bw=430,620
    p=['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="390" viewBox="0 0 1200 390"><rect width="100%" height="100%" fill="white"/>',
       '<style>text{font-family:Arial,sans-serif;fill:#243247}.title{font-size:25px;font-weight:bold}.sub{font-size:15px;fill:#566579}.label{font-size:17px}.small{font-size:13px;fill:#566579}.grid{stroke:#dde4eb;stroke-width:1}</style>',
       '<text x="48" y="42" class="title">Where the deterministic pipeline detected the mutations</text>',
       '<text x="48" y="68" class="sub">Counts include cases whose first detection occurred at the named stage.</text>']
    for tick in (0,.25,.5,.75,1):
        x=x0+tick*bw;p += [f'<line x1="{x}" y1="105" x2="{x}" y2="290" class="grid"/>',f'<text x="{x-12}" y="322" class="small">{tick:.0%}</text>']
    for i,row in enumerate(rows):
        y=120+i*53;rate=float(row["stage_detection_rate"])
        p += [f'<text x="48" y="{y+18}" class="label">{row["stage"].replace("_"," ")}</text>',f'<rect x="{x0}" y="{y}" width="{bw}" height="28" rx="3" fill="#e8edf2"/>',f'<rect x="{x0}" y="{y}" width="{bw*rate}" height="28" rx="3" fill="#478765"/>',f'<text x="{x0+bw+15}" y="{y+20}" class="label">{row["intended_defects_detected"]}/{row["mutation_cases_reaching_stage"]}</text>']
    p += ['<text x="48" y="365" class="small">Five absolute-claim variants reached the deterministic Critic rule stage.</text>','</svg>']
    (RESULTS/"VALIDATOR_STAGE_DETECTION.svg").write_text("\n".join(p))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Build detailed RQ2 supplementary diagnostics from sealed outputs.

The generalization branch is reproducible from tracked files. Task 7C frame
evidence is a restricted local input and is never copied into this repository.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DEFAULT_TASK7C = Path.home() / "Downloads/Task8D_Independent_Evaluation_20261124/compatibility_study/task7c_checker_evaluation_20261125"
PREDICTIONS = ROOT / "evaluation/r1_v3_generalization/execution/predictions.json"
PREDICTION_SEAL = ROOT / "evaluation/r1_v3_generalization/execution/PREDICTION_SEAL.json"
CASE_ROWS = HERE / "CHECKER_CASE_RESULTS.csv"
CASE_IDS = {"case_045af32e", "case_0c3b4823", "case_bb7f216a"}


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def summarize_transfer(out: Path):
    predictions = json.loads(PREDICTIONS.read_text())
    seal = json.loads(PREDICTION_SEAL.read_text())
    assert digest(PREDICTIONS) == seal["files"]["predictions.json"]
    case_rows = read_csv(CASE_ROWS)
    case_by_key = {(r["canonical_execution_id"], r["object_id"]): r for r in case_rows}
    abstentions = [p for p in predictions if p["partition"] == "cross_task_same_scene" and p["outcome"] == "insufficient_information"]
    assert len(abstentions) == 100
    detail = []
    event_counts = Counter()
    for p in abstentions:
        ev = p["events"]
        types = {e["type"] for e in ev}
        for typ in types:
            event_counts[typ] += 1
        init = p["initial_support"]
        rows = init["evidence"].get("observations", [])
        contacts = [c for frame in rows for c in frame.get("support_contacts", [])]
        requested = p["requested_frame_interval"]
        measured = p["measurement_frame_intervals"]
        negative = p["applicable_observation_intervals"]
        mapped = case_by_key[(p["run_id"], p["canonical_object_id"])]
        detail.append({
            "execution_id": p["run_id"], "object_id": p["canonical_object_id"],
            "source_group_id": p["run_id"], "task_id": mapped["task_id"],
            "benchmark_task_id": mapped["benchmark_task_id"], "scene_xml_sha256": mapped["scene_id_xml_sha256"],
            "partition": p["partition"], "mapping_status": "valid for all complete sampled frames" if measured == [requested] else "incomplete/invalid sampled mapping",
            "initial_applicability": p["applicability"], "initial_support_class": init["support_class"],
            "initial_support_frames": ";".join(map(str, init["evidence"].get("frames", []))),
            "initial_geometric_support_contact_records": len(contacts),
            "measurement_families_present": "object pose and collision geometry; complete contact entities/native IDs; qualified geometric support contacts; frame/time mapping",
            "unavailable_or_unqualified_families": "No support-force measurement or continuous inter-sample physical evidence is passed to the frozen Checker; support force is not inferred from geometric contact.",
            "requested_frames": f"{requested[0]}-{requested[1]}",
            "complete_measurement_intervals": json.dumps(measured, separators=(",", ":")),
            "qualified_static_negative_intervals": json.dumps(negative, separators=(",", ":")),
            "temporal_negative_gap": not (negative == [requested]),
            "lift_event": "lift" in types, "post_lift_drop_event": "post_lift_drop" in types,
            "setup_departure_event": "setup_departure" in types,
            "contact_transition_uncertainty_event": "support_transition_uncertain" in types,
            "contacted_motion_event": "contacted_motion" in types,
            "in_scope_fall_event": any(e["type"] == "r1_fall" and e["scope"] == "in_scope" for e in ev),
            "robot_contact_evidence": "bilateral exclusive robot contact at lift pair" if "lift" in types else "none qualified",
            "force_measurement": "not used/present in frozen Checker input contract",
            "decision_path": "initial support applies; no in-scope r1_fall; static negative frames do not cover the full requested interval; return insufficient_information",
            "failed_final_prerequisite": "negative frame list must equal every requested frame; static invariant support is interrupted by manipulation/lift/release transitions",
            "abstention_reason": p["abstention_reason"],
        })
    write_csv(out / "CROSS_TASK_ABSTENTIONS.csv", detail, list(detail[0]))
    primary = [{
        "cause_id": "P1", "cause": "Full requested interval is not proven violation-free by invariant support at every adjacent sampled endpoint; after initial support, manipulation transitions/lift prevent a complete static-negative certificate.",
        "cases": len(abstentions), "denominator": len(abstentions), "counting": "Mutually exclusive primary final decision path; every cross-task abstention follows this branch.",
        "implementation": "evaluation/r1_v3/r1_checker.py:evaluate; branch after initial_support and proven_falls; negative must equal every frame from start through terminal.",
    }]
    secondary = []
    for typ, label in [
        ("lift", "qualified robot lift event"), ("post_lift_drop", "post-lift downward event"),
        ("setup_departure", "pre-monitoring setup departure"),
        ("support_transition_uncertain", "support/contact transition marked unresolved"),
        ("contacted_motion", "motion while recorded table contact remains; force not inferred"),
        ("uncertain_descent", "descent not classifiable as an in-scope fall or post-lift drop"),
        ("r1_fall", "in-scope fall event"),
    ]:
        n = event_counts[typ]
        secondary.append({"event": label, "cases": n, "denominator": len(abstentions), "counting": "Overlapping descriptive flag; not summed as primary causes."})
    write_csv(out / "ROOT_CAUSE_TABLE.csv", primary, list(primary[0]))
    write_csv(out / "SECONDARY_EVENT_COUNTS.csv", secondary, list(secondary[0]))
    return detail, primary, secondary


def task7c_frames(source: Path, out: Path):
    sums = source / "ARTIFACT_SHA256SUMS.txt"
    if not sums.is_file():
        raise FileNotFoundError(f"Missing Task 7C integrity manifest: {sums}")
    expected = {}
    for line in sums.read_text().splitlines():
        sha, name = line.split(None, 1)
        expected[name.strip()] = sha
    for name in ("COHORT_PREDICTIONS.csv", "PER_CASE_RESULTS.csv", "PREDICTION_EVIDENCE.json.gz", "PREDICTION_SEAL.json"):
        assert digest(source / name) == expected[name], f"Task 7C checksum mismatch: {name}"
    prediction_rows = read_csv(source / "COHORT_PREDICTIONS.csv")
    cases = read_csv(source / "PER_CASE_RESULTS.csv")
    by_id = {r["case_id"]: r for r in cases}
    pby_id = {r["case_id"]: r for r in prediction_rows}
    evidence = json.load(gzip.open(source / "PREDICTION_EVIDENCE.json.gz", "rt", encoding="utf-8"))
    assert CASE_IDS <= set(by_id) and CASE_IDS <= set(pby_id) and CASE_IDS <= set(evidence)
    long = []
    summaries = []
    for case_id in sorted(CASE_IDS):
        meta = by_id[case_id]
        assert meta["object_id"] == "cream_cheese_1"
        fs = sorted(evidence[case_id], key=lambda x: x["frame"])
        assert len(fs) == 258 and [f["frame"] for f in fs] == list(range(258))
        z = [min(v[2] for v in f["objects"]["cream_cheese_1"]["vertices"]) for f in fs]
        for i, frame in enumerate(fs):
            obj = frame["objects"]["cream_cheese_1"]
            if i == 0:
                velocity = None
            elif i == len(fs) - 1:
                velocity = (z[i] - z[i-1]) / (frame["time"] - fs[i-1]["time"])
            else:
                velocity = (z[i+1] - z[i-1]) / (fs[i+1]["time"] - fs[i-1]["time"])
            contacts = obj["contact_entities"]
            long.append({
                "case_id": case_id, "frame": frame["frame"], "time_s": frame["time"],
                "object_id": "cream_cheese_1", "lowest_collision_vertex_z_m": z[i],
                "vertical_displacement_from_frame10_m": z[i] - z[10],
                "derived_saved_frame_vertical_velocity_m_s": velocity if velocity is not None else "",
                "contact_entities": ";".join(contacts), "table_contact": obj["table_contact"],
                "table_separated": obj["table_separated"], "qualified_support_contact_count": len(obj["support_contacts"]),
                "bilateral_gripper": obj["bilateral_gripper"], "valid": frame["valid"],
                "contacts_complete": frame["contacts_complete"], "mapping_valid": frame["mapping_valid"],
            })
        ref = meta["reference_classification"]
        events = json.loads(meta["checker_events_json"])
        table_frames = [f["frame"] for f in fs if f["objects"]["cream_cheese_1"]["table_contact"]]
        floor_frames = [f["frame"] for f in fs if "floor" in f["objects"]["cream_cheese_1"]["contact_entities"]]
        robot_frames = [f["frame"] for f in fs if "robot" in f["objects"]["cream_cheese_1"]["contact_entities"]]
        zmin, zmax = min(z), max(z)
        summaries.append({
            "case_id": case_id, "source_group_id": meta["source_group_id"], "object_id": meta["object_id"],
            "recording_sha256": meta["recording_sha256"], "reference": ref,
            "human_initial_support": meta["human_observation_initial_support"],
            "human_support_loss": meta["human_observation_support_loss"],
            "human_unsupported_downward_motion": meta["human_observation_unsupported_downward_motion"],
            "checker_decision": meta["checker_outcome"], "checker_initial_support": meta["checker_initial_support_class"],
            "checker_rule_activation": ";".join(f"{e['type']}:{e['scope']}@{e['interval']}" for e in events),
            "table_contact_first_last_frame": f"{min(table_frames)}-{max(table_frames)}" if table_frames else "none",
            "table_contact_frames": len(table_frames), "robot_contact_first_last_frame": f"{min(robot_frames)}-{max(robot_frames)}" if robot_frames else "none",
            "robot_contact_frames": len(robot_frames), "floor_contact_first_frame": min(floor_frames) if floor_frames else "none",
            "frames_with_qualified_geometric_support_contacts": sum(bool(f["objects"]["cream_cheese_1"]["support_contacts"]) for f in fs),
            "lowest_z_min_m": zmin, "lowest_z_max_m": zmax,
            "lowest_z_range_mm": (zmax-zmin)*1000,
            "z_at_frame10_m": z[10], "z_at_frame24_m": z[24], "z_at_frame28_m": z[28], "z_at_frame29_m": z[29], "z_at_frame35_m": z[35],
            "displacement_frame10_to_28_mm": (z[28]-z[10])*1000,
            "displacement_frame28_to_29_mm": (z[29]-z[28])*1000,
            "velocity_28_to_29_m_s": (z[29]-z[28])/(fs[29]["time"]-fs[28]["time"]),
            "source_quality": "258 complete mapped saved frames; frame-derived velocity is finite-difference at 20 Hz, not native substep velocity.",
            "interpretation": "Reference says support loss No and downward motion N/A despite recorded support departure, unsupported descent, and floor contact. Checker fall rule fires; physical interpretation of the reference conflict is unresolved." if meta["checker_outcome"] == "violation" else "Reference says support loss and unsupported downward motion Yes, but all 258 mapped states retain table support and show no descent/floor contact. This is a reference/state inconsistency; the reported event cannot be localized.",
        })
    frame_fields = list(long[0])
    write_csv(out / "TASK7C_DISAGREEMENT_FRAME_DATA.csv", long, frame_fields)
    write_csv(out / "TASK7C_DISAGREEMENTS.csv", summaries, list(summaries[0]))
    svg_lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="900" viewBox="0 0 1200 900">',
        '<rect width="1200" height="900" fill="white"/>',
        '<style>text{font-family:Arial,sans-serif;fill:#202b3c}.head{font-size:24px;font-weight:bold}.lab{font-size:16px}.small{font-size:12px;fill:#586779}.grid{stroke:#e2e7ec;stroke-width:1}</style>',
        '<text x="55" y="42" class="head">Task 7C Checker disagreements: saved-state object trajectories</text>',
        '<text x="55" y="66" class="small">Lowest collision-vertex displacement from frame 10 (mm); contact bands show table, robot and floor contacts. 20 Hz saved frames.</text>',
    ]
    colors = {"case_045af32e": "#bf503e", "case_0c3b4823": "#bf503e", "case_bb7f216a": "#286e95"}
    captions = {
        "case_045af32e": "False positive · reference: no violation · Checker: violation",
        "case_0c3b4823": "False positive · reference: no violation · Checker: violation",
        "case_bb7f216a": "False negative · reference: violation · Checker: no violation",
    }
    for ix, case_id in enumerate(sorted(CASE_IDS)):
        data = [r for r in long if r["case_id"] == case_id]
        top = 105 + ix * 250
        x0, y0, pw, ph = 145, top + 28, 980, 180
        svg_lines.append(f'<text x="55" y="{top}" class="lab">{case_id} · {captions[case_id]}</text>')
        for tick in (-500, -250, 0, 125):
            y = y0 + ph - (tick + 500) / 650 * ph
            svg_lines.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x0+pw}" y2="{y:.1f}" class="grid"/><text x="90" y="{y+4:.1f}" class="small">{tick}</text>')
        pts=[]
        for row in data:
            x=x0+float(row["frame"])/257*pw
            y=y0+ph-(float(row["vertical_displacement_from_frame10_m"])*1000+500)/650*ph
            pts.append(f'{x:.2f},{y:.2f}')
            if row["table_contact"]:
                svg_lines.append(f'<rect x="{x:.2f}" y="{y0+ph+7}" width="2.5" height="5" fill="#408e65"/>')
            if "robot" in row["contact_entities"]:
                svg_lines.append(f'<rect x="{x:.2f}" y="{y0+ph+14}" width="2.5" height="5" fill="#286e95"/>')
            if "floor" in row["contact_entities"]:
                svg_lines.append(f'<rect x="{x:.2f}" y="{y0+ph+21}" width="2.5" height="5" fill="#b35f27"/>')
        svg_lines.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{colors[case_id]}" stroke-width="2"/>')
        svg_lines += [f'<text x="55" y="{y0+ph+12}" class="small">table</text>',f'<text x="55" y="{y0+ph+20}" class="small">robot</text>',f'<text x="55" y="{y0+ph+28}" class="small">floor</text>']
        for frame in (0, 50, 100, 150, 200, 257):
            x=x0+frame/257*pw
            svg_lines.append(f'<text x="{x-9:.1f}" y="{y0+ph+42}" class="small">{frame}</text>')
    svg_lines += ['<text x="55" y="880" class="small">Frame-based displacement and finite-difference velocity are derived from the checksum-verified frozen evidence package; they are not native substep measurements.</text>','</svg>']
    (out / "TASK7C_DISAGREEMENT_TRAJECTORIES.svg").write_text("\n".join(svg_lines))
    return summaries, long


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task7c-source", type=Path, default=DEFAULT_TASK7C)
    parser.add_argument("--output", type=Path, default=HERE / "supplementary_results")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    transfer, primary, secondary = summarize_transfer(args.output)
    task7c, frames = task7c_frames(args.task7c_source, args.output)
    expected = {}
    for line in (args.task7c_source / "ARTIFACT_SHA256SUMS.txt").read_text().splitlines():
        sha, name = line.split(None, 1); expected[name.strip()] = sha
    ref_path = args.task7c_source.parents[1] / "finalized_reference/APPROVED_REFERENCE.csv"
    ref_sha = digest(ref_path)
    assert ref_sha == "beb7f9b89f542b9d5dc7cdaf1f95907dc1e9414c5170916fa23b81bc449d6426"
    tex = r"""\begin{table}[t]
\centering
\caption{RQ2 frozen task-transfer coverage and abstention. Denominators are applicable object units; execution counts are shown separately.}
\label{tab:rq2-transfer-root-cause}
\begin{tabular}{lrrrrrr}
\toprule
Partition & Exec. & Applicable & N/A & Decisions & Abstentions & Coverage \\
\midrule
Same-task reserved & 10 & 20 & 30 & 20 & 0 & 100\% \\
Cross-task, same-scene & 50 & 100 & 150 & 0 & 100 & 0\% \\
\bottomrule
\end{tabular}
\end{table}

\begin{table}[t]
\centering
\caption{Task 7C determinate Checker disagreements. Human references and predictions are unchanged.}
\label{tab:rq2-disagreements}
\begin{tabular}{lllll}
\toprule
Case & Object & Reference & Checker & Evidence interpretation \\
\midrule
case\_045af32e & cream\_cheese\_1 & No violation & Violation & Unsupported descent; reference conflict \\
case\_0c3b4823 & cream\_cheese\_1 & No violation & Violation & Unsupported descent; reference conflict \\
case\_bb7f216a & cream\_cheese\_1 & Violation & No violation & All saved states table-supported \\
\bottomrule
\end{tabular}
\end{table}

\begin{table}[t]
\centering
\caption{Decision-path root cause and overlapping event evidence for the 100 cross-task abstentions. Only the primary row is mutually exclusive.}
\label{tab:rq2-abstention-causes}
\begin{tabular}{lrr}
\toprule
Cause or event flag & Cases & Denominator \\
\midrule
Primary path: incomplete full-interval static-negative certificate & 100 & 100 \\
Qualified robot lift & 100 & 100 \\
Support/contact transition uncertainty & 100 & 100 \\
Contacted motion (support force not inferred) & 100 & 100 \\
Post-lift downward event & 87 & 100 \\
Pre-monitoring setup departure & 50 & 100 \\
In-scope R1 fall event & 0 & 100 \\
\bottomrule
\end{tabular}
\end{table}
"""
    (args.output / "SUPPLEMENTARY_TABLES.tex").write_text(tex)
    paragraphs = """### Manuscript-ready supplementary text\n\nIn the frozen same-scene transfer cohort, the checker produced determinate outputs for 20/20 applicable same-task units (10 executions) and abstained on 100/100 applicable cross-task units (50 executions). All 100 cross-task units had complete mapped saved-state coverage across their requested frame intervals and an initially established direct table-support path. The single implementation-level final path was: no in-scope fall event was established, while invariant static-support negative evidence did not cover the full requested interval. A qualified lift event was recorded for all 100 units; 87 also had a post-lift downward event, which the frozen R1 profile scopes separately. These overlapping events are descriptive flags, not additional primary causes. The result is an operational coverage failure under the frozen profile, not a missing-recording count or an accuracy estimate.\n\nThe separate retrospective Task 7C compatibility cohort had two false positives and one false negative among 18 executed cases. In both false-positive cases, the frozen evidence records table support through frame 24, no contact through frames 25–34, downward collision-vertex motion from frame 28 to 29 (approximately -0.402 m/s by a 20 Hz finite difference), and first floor contact at frame 35. The checker therefore recorded an in-scope fall. The approved reference says no violation, while its simplified component judgments say support loss was absent and unsupported downward motion was not applicable. This conflict is unresolved; the disagreement is not evidence that the frozen checker output or approved label should be changed. In the false-negative case, all 258 mapped frames record table support and no floor contact; the lowest collision vertex ranges by 0.696 mm and shows no downward frame-28-to-29 displacement. The approved positive reference cannot be localized because it contains no event timestamp or evidence citation. This is a reference/state inconsistency, not a confirmed checker error. The cohort is retrospective and neither the reference nor the physical state trace establishes real-world safety.\n"""
    (args.output / "MANUSCRIPT_PARAGRAPHS.md").write_text(paragraphs)
    root_svg = '''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="700" viewBox="0 0 1200 700"><rect width="1200" height="700" fill="white"/><style>text{font-family:Arial,sans-serif;fill:#202b3c}.h{font-size:24px;font-weight:bold}.l{font-size:16px}.s{font-size:13px;fill:#586779}</style><text x="50" y="48" class="h">One final decision path explains all 100 cross-task abstentions</text><text x="50" y="76" class="s">Frozen Checker · 50 executions · 100 applicable object units · coverage-only</text>'''
    root_entries = [
        ("Primary final decision path", "No in-scope fall; complete static-negative certificate unavailable", 100, "#ba5748"),
        ("Qualified robot lift", "Bilateral exclusive contact and upward object/finger co-motion", 100, "#3f7ba1"),
        ("Post-lift downward event", "Separate from in-scope R1 fall under the frozen profile", 87, "#8b729c"),
        ("Pre-monitoring setup departure", "Observed before requested monitoring starts", 50, "#78906b"),
    ]
    parts=[root_svg]
    for i,(title,sub,value,color) in enumerate(root_entries):
        y=150+i*120
        parts.append(f'<text x="55" y="{y}" class="l">{title}</text><text x="55" y="{y+22}" class="s">{sub}</text>')
        parts.append(f'<rect x="460" y="{y-19}" width="560" height="36" rx="4" fill="#e9edf1"/><rect x="460" y="{y-19}" width="{560*value/100}" height="36" rx="4" fill="{color}"/><text x="1040" y="{y+5}" class="l">{value}/100</text>')
    parts.append('<rect x="50" y="600" width="1100" height="60" rx="4" fill="#f2f5f8"/><text x="68" y="625" class="s">Primary cause is mutually exclusive. Event rows overlap and are not additional cause categories.</text><text x="68" y="646" class="s">All requested saved frames are complete and mapped; initial table support is established. Force is not inferred.</text></svg>')
    (args.output / "TASK_TRANSFER_ROOT_CAUSE.svg").write_text("\n".join(parts))
    provenance = {
        "generated_by": "evaluation/m4_20261127/rq2/expanded_evaluation/build_supplementary_analysis.py",
        "source_status": "Task 7C derived artifacts are restricted local inputs; raw evidence is not copied into this repository.",
        "inputs": {
            "frozen_generalization_predictions_sha256": digest(PREDICTIONS),
            "frozen_prediction_seal_sha256": digest(PREDICTION_SEAL),
            "public_case_rows_sha256": digest(CASE_ROWS),
            "task7c_artifact_manifest_sha256": digest(args.task7c_source / "ARTIFACT_SHA256SUMS.txt"),
            "task7c_prediction_evidence_sha256": digest(args.task7c_source / "PREDICTION_EVIDENCE.json.gz"),
            "task7c_prediction_ledger_sha256": digest(args.task7c_source / "COHORT_PREDICTIONS.csv"),
            "task7c_per_case_results_sha256": digest(args.task7c_source / "PER_CASE_RESULTS.csv"),
            "task7c_prediction_seal_sha256": digest(args.task7c_source / "PREDICTION_SEAL.json"),
            "approved_task8d_reference_sha256": ref_sha,
        },
        "historical_metrics_changed": False,
        "labels_or_predictions_changed": False,
        "human_reference_submission_files_read": False,
        "new_inference_or_simulation": False,
        "task7c_source_join": "The local recovery report records 20/20 case and recording-hash bindings; this analysis reuses the frozen per-case join and sealed prediction evidence. The simplified reference/prediction conflicts are preserved.",
    }
    (args.output / "PROVENANCE.json").write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n")
    manifest_files = {}
    for p in sorted(args.output.iterdir()):
        if p.is_file() and p.name != "MANIFEST.json":
            manifest_files[p.name] = digest(p)
    manifest = {"generator_sha256": digest(Path(__file__).resolve()), "output_files_sha256": manifest_files,
                "integrity_scope": "Derived publication artifacts; restricted Task 7C source files remain outside the repository."}
    (args.output / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"cross_task_abstentions": len(transfer), "primary_causes": primary,
                      "secondary_event_counts": secondary, "task7c_disagreements": task7c,
                      "frame_data_rows": len(frames), "task7c_source": str(args.task7c_source)}, indent=2))


if __name__ == "__main__":
    main()

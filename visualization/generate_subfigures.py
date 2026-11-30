#!/usr/bin/env python3
"""Generate caption-free standalone Overleaf subfigures from saved results.

The requested repository checkout supplies the authoritative renderer, saved-result
readers, output-level RQ4 binding, and provenance. This module redraws individual
panels from the renderer's validated data and captures approved intact figures from
the original renderer before removing only external titles/footers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import sys
import tempfile
import textwrap
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle, FancyArrowPatch
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from matplotlib.ticker import PercentFormatter
from PIL import Image

from .common import git_commit


RESULTS_COMMIT = "14d10980ddeef236b689370b33b0d53f4a9844f2"
EXPORTER_CODE = Path(__file__).resolve()
EXPORTER_SHA256 = hashlib.sha256(EXPORTER_CODE.read_bytes()).hexdigest()
PALETTE = {
    "navy": "#253858", "blue": "#4477AA", "teal": "#228833",
    "orange": "#EE7733", "purple": "#AA3377", "light_blue": "#DCE8F3",
    "gray": "#B8BEC7", "dark": "#242832", "white": "#FFFFFF",
    "pale_green": "#EAF3EC", "pale_orange": "#FBEEE5",
}
HEATMAP_CMAP = "Blues"
HEATMAP_NORM = {"vmin": 0.0, "vmax": 1.0}
HEATMAP_TICKS = [0.0, 0.25, 0.5, 0.75, 1.0]

PANEL_IDS = [
    "F03_a_historical_ranking", "F03_b_full_family_retrieval", "F03_c_common_channel_retrieval",
    "F04_a_retrieval_outcomes", "F04_b_source_integrity",
    "F06_a_confusion_matrix", "F06_b_classification_metrics",
    "F06_combined_a_classification", "F06_combined_b_transfer_coverage",
    "F08_a_model_only", "F08_b_rules_and_model",
    "F09_a_detection_false_positive_tradeoff", "F09_b_reference_correctness",
    "F12_a_original_argument", "F12_b_critic_objection", "F12_c_template_repair", "F12_d_qwen_repair",
    "F13_a_historical_planner", "F13_b_refined_planner",
]
INTACT = {
    "F01": "F01_framework_architecture",
    "F02": "F02_critic_workflow",
    "F05": "F05_checker_transfer",
    "F10": "F10_revision_outcome_matrix",
    "F11": "F11_genuine_GSN",
    "F11V": "F11_genuine_GSN_verbatim",
    "F11_OBJ1": "F11_object_cream_cheese",
    "F11_OBJ2": "F11_object_ketchup",
    "F11_OBJ3": "F11_object_orange_juice",
    "F11_OBJ4": "F11_object_milk",
    "F11_OBJ5": "F11_object_butter",
}
INTACT_TITLES = {
    "F01": {"Layered architecture"},
    "F02": {"IMPLEMENTED CRITIC REVIEW PATH",
            "Logical or missing-evidence objections can be reviewed without an admitted physical verdict.",
            "Human disposition is external; the subsequent Critic receives the revised argument."},
    "F10": {"Consensus judgments"},
}
INTACT_FIG_TEXT_EXACT = {
    "F10": {
        "Three unique planted defects; Qwen rows are stochastic repetitions within defect groups.",
        "Correct repair requires all four criteria. Template failure: unresolved-claim content was relabeled as a goal.",
    },
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def configure_matplotlib() -> None:
    matplotlib.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 8.6,
        "axes.labelsize": 8.6, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0,
        "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
        "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
        "axes.edgecolor": PALETTE["gray"], "axes.linewidth": 0.65,
        "axes.spines.top": False, "axes.spines.right": False,
        "xtick.color": PALETTE["dark"], "ytick.color": PALETTE["dark"],
        "text.color": PALETTE["dark"], "legend.frameon": False,
    })


def import_repository_renderer(repo_root: Path):
    repo_root = repo_root.expanduser().resolve()
    if not (repo_root / "visualization/figures/render.py").is_file():
        raise FileNotFoundError(f"PR #77 visualization renderer not found under {repo_root}")
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    from visualization.figures import render as render_module
    from visualization.generate_all import ALIASES
    return repo_root, render_module, ALIASES


def call_renderer(render_module, repo_root: Path, figure_id: str, scratch: Path,
                  rq4_detail_root: Path | None = None):
    """Call the source renderer, retaining its Figure before normal file export."""
    scratch.mkdir(parents=True, exist_ok=True)
    captured = {}
    original_save = render_module.save

    def retain_figure(fig, figure_name, out_dir, presentation=False):
        captured["figure"] = fig

    render_module.save = retain_figure
    try:
        status = render_module.render(
            figure_id, repo_root, scratch, detail_root=rq4_detail_root
        )
    finally:
        render_module.save = original_save
    data_path = scratch / f"{figure_id}.data.json"
    provenance_path = scratch / f"{figure_id}.provenance.json"
    data = json.loads(data_path.read_text()) if data_path.exists() else {}
    provenance = json.loads(provenance_path.read_text()) if provenance_path.exists() else {}
    return status, captured.get("figure"), data, provenance


def text_bbox_violations(fig, tolerance_px: float = 1.5) -> list[str]:
    """Return visible text artists whose rendered extent exceeds the page canvas."""
    fig.canvas.draw()
    bounds = fig.bbox
    issues = []
    for ax in fig.axes:
        texts = list(ax.texts) + [ax.title, ax.xaxis.label, ax.yaxis.label]
        if ax.get_legend():
            texts.extend(ax.get_legend().get_texts())
            texts.append(ax.get_legend().get_title())
    texts.extend(fig.texts)
    for text in texts:
        if not text.get_visible() or not text.get_text():
            continue
        box = text.get_window_extent(renderer=fig.canvas.get_renderer())
        if (box.x0 < bounds.x0 - tolerance_px or box.y0 < bounds.y0 - tolerance_px or
                box.x1 > bounds.x1 + tolerance_px or box.y1 > bounds.y1 + tolerance_px):
            issues.append(text.get_text()[:70])
    return issues


def save_figure(fig, stem: str, output: Path, panel_meta: dict) -> dict:
    """Save a fixed-physical-size vector PDF, editable SVG, and 600-DPI PNG."""
    configure_matplotlib()
    fig.canvas.draw()
    violations = text_bbox_violations(fig)
    if violations:
        raise ValueError(f"clipped text in {stem}: {violations}")
    outputs = {}
    for ext in ("pdf", "svg", "png"):
        target = output / ext / f"{stem}.{ext}"
        target.parent.mkdir(parents=True, exist_ok=True)
        metadata = {"Creator": "reproducible Overleaf subfigure generator"}
        if ext == "pdf":
            metadata["Title"] = ""
            metadata["Subject"] = "Caption-free standalone scientific panel"
        elif ext == "svg":
            metadata["Title"] = ""
        fig.savefig(target, format=ext, dpi=600 if ext == "png" else None,
                    metadata=metadata, facecolor="white")
        outputs[ext] = {"path": f"{ext}/{target.name}", "sha256": sha256(target)}
    width, height = fig.get_size_inches()
    panel_meta["figure_inches"] = [round(float(width), 4), round(float(height), 4)]
    panel_meta["clipped_text_count"] = len(violations)
    panel_meta["outputs"] = outputs
    plt.close(fig)
    return panel_meta


def add_heatmap_colorbar(fig, ax, image, label: str, cax_rect=None):
    if cax_rect:
        cax = fig.add_axes(cax_rect)
        cbar = fig.colorbar(image, cax=cax)
    else:
        cbar = fig.colorbar(image, ax=ax, fraction=0.055, pad=0.045)
    cbar.set_label(label, fontsize=8.0, labelpad=1.5)
    cbar.ax.yaxis.set_label_position("left")
    cbar.set_ticks(HEATMAP_TICKS)
    cbar.ax.tick_params(labelsize=7.8, length=2)
    cbar.outline.set_linewidth(0.55)
    return cbar


def panel_historical_ranking(data):
    fig, ax = plt.subplots(figsize=(3.45, 2.75))
    metrics = [(0, "Precision@1"), (2, "Recall@20"), (3, "MRR")]
    methods = {name: values for name, values in data["historical_relevance"]}
    names = {"exact": "Exact", "lexical": "Lexical", "semantic": "Semantic"}
    colors = {"exact": PALETTE["blue"], "lexical": PALETTE["orange"], "semantic": PALETTE["purple"]}
    markers = {"exact": "o", "lexical": "s", "semantic": "D"}
    for row, (metric, label) in enumerate(metrics):
        ybase = 2 - row
        ax.set_yticks([2, 1, 0], [m[1] for m in metrics])
        for k, method in enumerate(("exact", "lexical", "semantic")):
            value = methods[method][metric]
            y = ybase + (k - 1) * 0.19
            ax.scatter(value, y, s=35, marker=markers[method], color=colors[method],
                       edgecolor="white", linewidth=0.5, zorder=3, clip_on=False)
            text_x = value - 0.018 if value >= 0.72 else value + 0.018
            ax.text(text_x, y, f"{value:.3f}", ha="right" if value >= .72 else "left",
                    va="center", fontsize=7.8, color=PALETTE["dark"], clip_on=False)
    ax.set_xlim(0, 1.0)
    ax.set_ylim(-0.45, 2.45)
    ax.set_xlabel("Ranking score (0–1)", labelpad=5)
    ax.tick_params(axis="both", labelsize=8.0, length=2)
    ax.grid(axis="x", color="#E3E7EC", linewidth=0.55)
    handles = [plt.Line2D([], [], color=colors[m], marker=markers[m], linestyle="None",
                          markersize=5.3, label=names[m]) for m in names]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(.48, 1.17),
              ncol=3, fontsize=7.5, handletextpad=.35, columnspacing=.9)
    ax.text(.01, .98, "n = 96 queries per method", transform=ax.transAxes,
            ha="left", va="top", fontsize=7.2, color=PALETTE["dark"])
    # Reserve page space for the rightmost 1.0 tick without changing score limits.
    fig.subplots_adjust(left=.31, right=.90, top=.79, bottom=.19)
    return fig, {"type": "Cleveland dot plot", "data": data["historical_relevance"],
                 "axis_limits": [0, 1], "sample_size": "96 relevance-evaluable queries per method",
                 "legend_labels": list(names.values()),"right_margin_fraction":.10,
                 "endpoint_markers_clip_on":False}


def panel_family_heatmap(data, which: str):
    key = "full_n136" if which == "full" else "common_n72"
    n = 136 if which == "full" else 72
    labels = ["Exact\nselector", "Lexical", "Semantic", "Field /\nsingle source",
              "Hybrid /\nsingle source", "Multi-source\nbundle"]
    methods = ["exact", "lexical", "semantic", "field_single", "hybrid_single", "bundle"]
    metrics = ["P@1", "R@5", "R@20", "MRR"]
    matrix = np.asarray([[data[key][method][j] for j in range(4)] for method in methods], dtype=float)
    fig, ax = plt.subplots(figsize=(3.45, 3.15))
    im = ax.imshow(matrix, cmap=HEATMAP_CMAP, vmin=0, vmax=1, aspect="auto", interpolation="nearest")
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            ax.text(j, i, f"{matrix[i,j]:.2f}", ha="center", va="center", fontsize=8.1,
                    color="white" if matrix[i,j] >= .68 else PALETTE["dark"])
    ax.set_xticks(range(4), metrics)
    ax.set_yticks(range(6), labels)
    ax.tick_params(axis="both", labelsize=7.8, length=0, pad=3)
    ax.set_xticks(np.arange(-.5, 4, 1), minor=True)
    ax.set_yticks(np.arange(-.5, 6, 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=1.1)
    ax.tick_params(which="minor", bottom=False, left=False)
    ax.set_xlim(-.5, 3.5); ax.set_ylim(5.5, -.5)
    ax.text(.99, 1.02, f"n = {n}", transform=ax.transAxes, ha="right", va="bottom",
            fontsize=8.1, weight="bold", color=PALETTE["navy"])
    add_heatmap_colorbar(fig, ax, im, "Score (0–1)", [.84, .25, .026, .58])
    fig.subplots_adjust(left=.39, right=.76, top=.89, bottom=.11)
    return fig, {"type": "annotated retrieval heatmap", "evaluation": which, "n": n,
                 "methods": methods, "method_labels": labels, "metrics": metrics,
                 "values": matrix.tolist(), "colorbar": {"cmap": HEATMAP_CMAP,
                    "norm": HEATMAP_NORM, "ticks": HEATMAP_TICKS, "label": "Score (0–1)"}}


def panel_retrieval_outcomes(data):
    counts = data["normal_replay"]
    colors = {"Verified complete": PALETTE["teal"], "Correct abstention": PALETTE["blue"],
              "Evaluation unavailable": PALETTE["gray"]}
    fig, ax = plt.subplots(figsize=(6.9, 3.0))
    ax.set(xlim=(0, 24), ylim=(0, 11)); ax.axis("off")
    starts = {"Verified complete": 0, "Correct abstention": 133, "Evaluation unavailable": 204}
    for category, count in counts.items():
        for index in range(starts[category], starts[category] + count):
            col, row = index % 24, 8 - index // 24
            ax.add_patch(Rectangle((col + .04, row + .04), .92, .92,
                                   facecolor=colors[category], edgecolor="white", linewidth=.42))
    legend_handles = []
    total = sum(counts.values())
    for label, count in counts.items():
        legend_handles.append(Rectangle((0, 0), 1, 1, facecolor=colors[label], edgecolor="none",
                                        label=f"{label}: {count} ({count/total:.1%})"))
    # Put the two-row legend in a dedicated band above the 9-row grid.  The
    # axes are hidden, so reserve that band explicitly with the top margin.
    ax.legend(handles=legend_handles, loc="upper center", bbox_to_anchor=(.5, 1.16),
              ncol=2, fontsize=9.0, handlelength=.95, handleheight=.85,
              columnspacing=1.0, handletextpad=.4, labelspacing=.45)
    fig.subplots_adjust(left=.025, right=.99, top=.58, bottom=.07)
    return fig, {"type": "exact-count unit chart", "grid_shape": [9, 24], "cell_count": 216,
                 "outcomes": counts, "percentages": {k: round(v/total*100, 4) for k,v in counts.items()},
                 "legend_labels": [h.get_label() for h in legend_handles],
                 "legend_fontsize": 9.0, "legend_columns": 2}


def panel_source_integrity(data):
    faults = data["fault_injection"]["by_type"]
    names = ["Missing source", "Corrupted source", "Symbolic-link substitution", "Source replacement"]
    keys = ["missing_source", "corrupt_source", "symlink_source", "replace_source"]
    fig, ax = plt.subplots(figsize=(3.45, 2.65))
    ax.set(xlim=(0, 4.55), ylim=(-.35, 4.9)); ax.axis("off")
    ax.text(4.48, 4.68, "n = 12 fault tests", ha="right", va="center", fontsize=8.0, color=PALETTE["dark"])
    for i, (name, key) in enumerate(zip(names, keys)):
        y = 3.85 - i * .91
        ax.text(.02, y + .24, name, va="center", fontsize=7.9, color=PALETTE["dark"])
        for j in range(faults[key]):
            x = 2.30 + j*.44
            ax.add_patch(Rectangle((x, y), .34, .46, facecolor=PALETTE["pale_green"],
                                   edgecolor=PALETTE["teal"], linewidth=.8))
            ax.text(x+.17, y+.23, "✓", ha="center", va="center", color=PALETTE["teal"],
                    fontsize=9.0, weight="bold")
        ax.text(3.59, y+.23, f"{faults[key]}/{faults[key]} rejected", va="center",
                fontsize=7.7, color=PALETTE["teal"], weight="bold")
    fig.subplots_adjust(left=.03, right=.98, top=.95, bottom=.06)
    return fig, {"type": "four-row by three-column fault matrix", "denominator": 12,
                 "faults": faults, "indicator": "correct rejection"}


def panel_confusion(data, figsize=(3.45, 2.75)):
    matrix = np.asarray(data["confusion_matrix"], dtype=int)
    fig, ax = plt.subplots(figsize=figsize)
    cm = np.array([[PALETTE["pale_green"], PALETTE["pale_orange"]],
                   [PALETTE["pale_orange"], PALETTE["pale_green"]]])
    ax.imshow(np.array([[0, 1], [1, 0]]), cmap=ListedColormap([PALETTE["pale_green"], PALETTE["pale_orange"]]),
              vmin=0, vmax=1, aspect="equal")
    abbreviations = [["TP", "FN"], ["FP", "TN"]]
    for i in range(2):
        for j in range(2):
            ax.text(j, i, f"{matrix[i,j]}\n{abbreviations[i][j]}", ha="center", va="center",
                    fontsize=10.0, weight="bold", color=PALETTE["dark"])
            ax.add_patch(Rectangle((j-.5, i-.5), 1, 1, fill=False,
                                   edgecolor=PALETTE["teal"] if i==j else PALETTE["orange"], linewidth=1.1))
    ax.set_xticks([0, 1], ["Violation", "No violation"])
    ax.set_yticks([0, 1], ["Violation observed", "No violation\nin coverage"])
    ax.set_xlabel("Checker prediction", labelpad=5)
    ax.set_ylabel("Human reference", labelpad=5)
    ax.tick_params(labelsize=7.4, length=0, pad=3)
    ax.text(.98, 1.02, f"n = {matrix.sum()} executed cases", transform=ax.transAxes,
            ha="right", va="bottom", fontsize=7.6, color=PALETTE["dark"])
    fig.subplots_adjust(left=.36, right=.98, top=.87, bottom=.23)
    return fig, {"type": "annotated confusion matrix", "rows": "human-reference outcome",
                 "columns": "Checker prediction", "counts": matrix.tolist(),
                 "cell_labels": [["TP", "FN"], ["FP", "TN"]], "n": int(matrix.sum())}


def panel_metrics(data):
    names = ["Precision", "Recall", "F1-score", "Accuracy", "Specificity"]
    vals = [float(data["metrics"][n.replace("-score", "")]) if n != "F1-score" else float(data["metrics"]["F1"])
            for n in names]
    fig, ax = plt.subplots(figsize=(3.45, 2.75))
    y = np.arange(5)
    ax.hlines(y, 0, vals, color="#D8DEE8", linewidth=1.25, zorder=1)
    ax.scatter(vals, y, s=35, color=PALETTE["blue"], edgecolor="white", linewidth=.5, zorder=3)
    for yi, value in zip(y, vals):
        if value > .75:
            ax.text(value-.025, yi, f"{value:.2%}", ha="right", va="center", fontsize=8.1)
        else:
            ax.text(value+.025, yi, f"{value:.2%}", ha="left", va="center", fontsize=8.1)
    ax.set(yticks=y, yticklabels=names, xlim=(0, 1), ylim=(4.75, -.75),
           xticks=np.linspace(0,1,5), xlabel="Classification score (%)")
    ax.xaxis.set_major_formatter(PercentFormatter(1.0))
    ax.grid(axis="x", color="#E3E7EC", linewidth=.55)
    ax.tick_params(labelsize=7.8, length=2)
    ax.text(.98, 1.08, f"Execution coverage: {data['execution_coverage']} (90%)",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=7.4, color=PALETTE["dark"])
    fig.subplots_adjust(left=.34, right=.97, top=.82, bottom=.22)
    return fig, {"type": "horizontal Cleveland dot plot", "metrics": dict(zip(names, vals)),
                 "axis": [0, 1], "axis_label": "Classification score (%)",
                 "execution_coverage": data["execution_coverage"]}


def panel_transfer_coverage(data):
    transfer = data["transfer_cohort"]
    parts = transfer["partitions"]
    same = parts["same_task_reserved"]["decision_coverage"]
    changed = parts["cross_task_same_scene"]["decision_coverage"]
    overall = transfer["overall"]["decision_coverage"]
    fig, ax = plt.subplots(figsize=(3.45, 2.75))
    y = [1, 0]
    values = [same["rate"], changed["rate"]]
    colors = [PALETTE["teal"], PALETTE["orange"]]
    for yi, value, color in zip(y, values, colors):
        ax.hlines(yi, 0, 1, color="#E1E5E9", linewidth=3.2, zorder=1)
        ax.hlines(yi, 0, value, color=color, linewidth=3.2, zorder=2)
        ax.scatter([value], [yi], color=color, s=48, marker="o" if yi else "s", zorder=3,
                   edgecolor="white", linewidth=.5, clip_on=False)
    ax.text(.98, 1.21, f"{same['numerator']}/{same['denominator']} · 100%",
            ha="right", va="center", fontsize=8.0, color=PALETTE["teal"], weight="bold")
    ax.text(.03, -.21, f"{changed['numerator']}/{changed['denominator']} · 0%",
            ha="left", va="center", fontsize=8.0, color=PALETTE["orange"], weight="bold")
    ax.set(yticks=y, yticklabels=["Same task", "Changed task"], xlim=(0,1), ylim=(-.58,1.48),
           xticks=np.linspace(0,1,5), xlabel="Applicable decision coverage")
    ax.xaxis.set_major_formatter(PercentFormatter(1.0))
    ax.grid(axis="x", color="#E3E7EC", linewidth=.55)
    ax.tick_params(labelsize=7.8, length=2)
    ax.text(.50, .03, f"Overall: {overall['numerator']}/{overall['denominator']} ({overall['rate']:.1%})",
            transform=ax.transAxes, ha="center", va="bottom", fontsize=7.7, color=PALETTE["dark"])
    # Keep full endpoint markers and the 100% tick on-page while retaining [0, 1].
    fig.subplots_adjust(left=.31, right=.90, top=.90, bottom=.28)
    return fig, {"type": "applicable-decision coverage markers", "same_task": same,
                 "changed_task": changed, "overall": overall,
                 "not_applicable_is_not_an_outcome": True,
                 "axis_bounds": [0, 1], "endpoint_markers_clip_on": False}


def panel_mutation_heatmap(data, variant: str):
    key = "model_only" if variant == "model_only" else "rules_plus_model"
    matrix = np.asarray(data[key], dtype=float)
    denominators = [int(x) for x in data["denominators"]]
    numerators = [[int(round(matrix[i,j] * denominators[i])) for j in range(3)] for i in range(3)]
    fig, ax = plt.subplots(figsize=(3.45, 3.05))
    im = ax.imshow(matrix, cmap=HEATMAP_CMAP, vmin=0, vmax=1, aspect="equal", interpolation="nearest")
    for i in range(3):
        for j in range(3):
            v = matrix[i,j]
            ax.text(j, i, f"{numerators[i][j]}/{denominators[i]}\n{v:.0%}",
                    ha="center", va="center", fontsize=8.2, color="white" if v >= .68 else PALETTE["dark"])
    ax.set_xticks([0,1,2], ["T", "R", "C"])
    ax.set_yticks([0,1,2], ["M1", "M2", "M3"])
    ax.tick_params(labelsize=8.2, length=0, pad=3)
    ax.set_xticks(np.arange(-.5,3,1), minor=True); ax.set_yticks(np.arange(-.5,3,1), minor=True)
    ax.grid(which="minor", color="white", linewidth=1.15); ax.tick_params(which="minor", bottom=False, left=False)
    ax.add_patch(Rectangle((-.5,1.5),3,1,fill=False,edgecolor=PALETTE["orange"],linewidth=1.15,zorder=4))
    fig.text(.03, .015, "T Text-only · R Retrieval · C Retrieval + Checker-admission status",
             ha="left", va="bottom", fontsize=6.35, color=PALETTE["dark"])
    add_heatmap_colorbar(fig, ax, im, "Mutation detection rate", [.80, .31, .03, .55])
    fig.subplots_adjust(left=.23, right=.72, top=.92, bottom=.37)
    return fig, {"type": "annotated mutation-detection heatmap", "variant": variant,
                 "mutations": ["M1", "M2", "M3"], "conditions": ["T", "R", "C"],
                 "values": matrix.tolist(), "numerators": numerators, "denominators": denominators,
                 "colorbar": {"cmap": HEATMAP_CMAP, "norm": HEATMAP_NORM,
                              "ticks": HEATMAP_TICKS, "label": "Mutation detection rate"},
                 "condition_key": ["T: text-only", "R: retrieval-augmented",
                    "C: retrieval plus Checker-admission status, without an admitted physical verdict"]}


def panel_tradeoff_scatter(data):
    fig, ax = plt.subplots(figsize=(3.45, 2.9))
    conditions = ["T", "R", "C"]
    colors = [PALETTE["blue"], PALETTE["teal"], PALETTE["purple"]]
    markers = ["o", "s", "D"]
    offsets = [(10,-13), (10,13), (-12,-20)]
    for i, cond in enumerate(conditions):
        x = data["false_positives"][i] / data["clean_control_denominators"][i]
        y = data["detection"][i] / data["mutation_denominators"][i]
        ax.scatter(x, y, s=50, marker=markers[i], color=colors[i], edgecolor="white", linewidth=.55,
                   zorder=4, clip_on=False)
        ox, oy = offsets[i]
        ha = "left" if ox >= 0 else "right"
        label = f"{cond} · {data['detection'][i]}/{data['mutation_denominators'][i]}, {data['false_positives'][i]}/{data['clean_control_denominators'][i]}"
        ax.annotate(label, (x,y), xytext=(ox,oy), textcoords="offset points", ha=ha, va="center",
                    fontsize=7.3, weight="bold", color=colors[i],
                    bbox={"fc":"white","ec":"none","pad":.8},
                    arrowprops={"arrowstyle":"-","color":colors[i],"lw":.5})
    ax.set(xlim=(0,.4), ylim=(0,.5), xticks=np.linspace(0,.4,5), yticks=np.linspace(0,.5,6),
           xlabel="Clean-control false-positive rate", ylabel="Mutation detection rate")
    ax.xaxis.set_major_formatter(PercentFormatter(1.0)); ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax.grid(color="#E3E7EC", linewidth=.55); ax.tick_params(labelsize=7.2, length=2)
    fig.text(.03, .015, "T Text-only · R Retrieval · C Retrieval + Checker-admission status",
             ha="left", va="bottom", fontsize=6.35)
    fig.subplots_adjust(left=.28, right=.90, top=.88, bottom=.38)
    return fig, {"type":"categorical trade-off scatter", "detection":data["detection"],
                 "mutation_denominators":data["mutation_denominators"],
                 "false_positives":data["false_positives"],
                 "clean_control_denominators":data["clean_control_denominators"],
                 "axis_bounds":data["scatter_axis_bounds"], "conditions":data["condition_labels"],
                 "regression_line":False, "marker_clip_on":False}


def panel_reference_correctness(data):
    fig, ax = plt.subplots(figsize=(3.45, 2.9))
    conditions = ["T", "R", "C"]
    model = data["overall_model"]; combined = data["overall_rules_model"]
    for i, (m, c) in enumerate(zip(model, combined)):
        xm, xc = m/36, c/36
        ax.plot([xm,xc], [i,i], color=PALETTE["gray"], linewidth=1.2, zorder=1)
        ax.scatter(xm,i,color=PALETTE["purple"],marker="o",s=42,edgecolor="white",linewidth=.5,zorder=3)
        ax.scatter(xc,i,color=PALETTE["teal"],marker="D",s=42,edgecolor="white",linewidth=.5,zorder=3)
        label=f"{m}/36 · {c}/36"
        ax.text(max(xm,xc)+.035, i, label, ha="left", va="center", fontsize=7.5)
    ax.set(yticks=range(3), yticklabels=conditions, xlim=(0,1), ylim=(2.65,-.65),
           xticks=np.linspace(0,1,5), xlabel="Reference-correct proportion")
    ax.xaxis.set_major_formatter(PercentFormatter(1.0)); ax.grid(axis="x",color="#E3E7EC",linewidth=.55)
    ax.tick_params(labelsize=7.8,length=2)
    ax.legend(handles=[plt.Line2D([],[],color=PALETTE["purple"],marker="o",linestyle="None",label="Model only"),
                       plt.Line2D([],[],color=PALETTE["teal"],marker="D",linestyle="None",label="Rules + model")],
              loc="upper center", bbox_to_anchor=(.55,1.17), ncol=2, fontsize=7.4,
              handletextpad=.35, columnspacing=.9)
    fig.text(.03,.015,"T Text-only · R Retrieval · C Retrieval + Checker-admission status",
             ha="left",va="bottom",fontsize=6.35)
    fig.subplots_adjust(left=.17,right=.90,top=.83,bottom=.38)
    return fig,{"type":"paired reference-correctness dot plot","model_only":model,
                "rules_plus_model":combined,"denominator":36,"conditions":conditions,
                "axis_bounds":[0,1],"right_margin_fraction":.10}


def _gsn_panel_nodes(ax, node_types):
    """Draw the verified G1 -> S1 -> U1 subgraph with standard GSN shapes."""
    x_positions = [.055, .39, .725]
    width = .22; y=.80; height=.105
    labels = [("G1","Goal"),("S1","Strategy"),("U1","Unresolved\nclaim")]
    for x,(nid,label) in zip(x_positions,labels):
        if nid == "G1":
            patch=Rectangle((x,y),width,height,facecolor="white",edgecolor=PALETTE["navy"],linewidth=.8)
        elif nid == "S1":
            inset=.035
            patch=Polygon([(x+inset,y+height),(x+width,y+height),(x+width-inset,y),(x,y)],closed=True,
                          facecolor="white",edgecolor=PALETTE["navy"],linewidth=.8)
            verts=patch.get_xy()
            if len(verts)!=5: raise AssertionError("GSN Strategy polygon must be closed with four unique vertices")
            ax.add_patch(patch)
            ax.text(x+width/2,y+height/2,f"{label} · {nid}" if nid != "U1" else f"{label} · U1",
                    ha="center",va="center",fontsize=5.2 if nid == "U1" else 5.8,weight="bold")
            continue
        else:
            patch=FancyBboxPatch((x,y),width,height,boxstyle="round,pad=.005,rounding_size=.02",
                                 facecolor=PALETTE["pale_orange"],edgecolor=PALETTE["orange"],
                                 linewidth=.9,linestyle=(0,(3,2)))
        ax.add_patch(patch)
        ax.text(x+width/2,y+height/2,f"{label} · {nid}",ha="center",va="center",fontsize=5.8,weight="bold")
    for x1,x2 in [(.275,.39),(.61,.725)]:
        ax.add_patch(FancyArrowPatch((x1,y+height/2),(x2,y+height/2),arrowstyle="-|>",
                                     mutation_scale=7,color=PALETTE["navy"],linewidth=.75))


def _text_width_axes(text: str, fontsize: float, ax, fig) -> float:
    tp = TextPath((0,0), text or " ", prop=FontProperties(family="DejaVu Sans",size=fontsize))
    width_inches = tp.get_extents().width/72
    return width_inches/(ax.get_window_extent().width/fig.dpi)


def draw_highlighted_statement(ax, statement: str, kind: str, fig):
    """Display a verbatim statement, highlighting only its source phrase in situ."""
    if kind == "original": phrase="remained completely safe"; color=PALETTE["orange"]
    elif kind == "template": phrase="This goal"; color=PALETTE["orange"]
    elif kind == "qwen": phrase="cannot be established"; color=PALETTE["teal"]
    elif kind == "critic": phrase="No admitted checker assessment"; color=PALETTE["orange"]
    else: phrase=""; color=PALETTE["blue"]
    maxchars=54 if kind=="critic" else 45
    lines=textwrap.wrap(statement,width=maxchars,break_long_words=False,break_on_hyphens=False)
    if not lines: lines=[statement]
    font=6.6 if kind=="critic" else 8.0
    line_step=.056 if kind=="critic" else .075
    start_y=.65
    for i,line in enumerate(lines):
        y=start_y-i*line_step
        if phrase and phrase in line:
            start=line.index(phrase)
            pre=line[:start]
            x0=.055+_text_width_axes(pre,font,ax,fig)
            w=_text_width_axes(phrase,font,ax,fig)
            ax.add_patch(Rectangle((x0,y-.062),w,.052,transform=ax.transAxes,
                                   facecolor=PALETTE["pale_orange"] if kind in ("original","template") else PALETTE["pale_green"],
                                   edgecolor="none",zorder=1))
            if kind=="template":
                # The source sentence remains verbatim; the highlight marks its semantic mismatch with the U1 type.
                pass
        ax.text(.055,y,line,transform=ax.transAxes,ha="left",va="top",fontsize=font,
                color=PALETTE["dark"],zorder=2,clip_on=False)
    return {"verbatim":statement,"highlighted_phrase":phrase,"lines":lines,"font_pt":font}


def panel_revision(data, kind: str):
    fig,ax=plt.subplots(figsize=(3.45,2.65))
    ax.set(xlim=(0,1),ylim=(0,1));ax.axis("off")
    node_types=data["panel_node_types"]
    _gsn_panel_nodes(ax,node_types)
    if kind=="original": text=data["original_statement"]
    elif kind=="critic": text=data["critic_finding"]
    elif kind=="template": text=data["template_statement"]
    else: text=data["qwen_statement"]
    display=draw_highlighted_statement(ax,text,kind,fig)
    note={"original":"Unsupported guarantee", "critic":"Approved Critic finding",
          "template":"Template output conflicts with unresolved-claim type",
          "qwen":"Human-assessed correct repair · uncertainty retained"}[kind]
    edge=PALETTE["orange"] if kind in ("original","template") else PALETTE["teal"] if kind=="qwen" else PALETTE["blue"]
    ax.add_patch(Rectangle((.035,.705),.93,.055,transform=ax.transAxes,facecolor="none",
                           edgecolor=edge,linewidth=.85))
    ax.text(.055,.733,note,transform=ax.transAxes,ha="left",va="center",fontsize=6.5,
            color=edge,weight="bold")
    fig.subplots_adjust(left=.035,right=.025 if False else .97,top=.98,bottom=.04)
    subgraph={"nodes":["G1","S1","U1"],"edges":data["source_subgraph_edges"]}
    return fig,{"type":"source-bound GSN revision panel","case":data["case"],"object":data["object"],
                "evaluated_output_id":data["evaluated_output_id"],"panel_kind":kind,
                "subgraph":subgraph,"statement":display,"node_types":node_types,
                "binding_checks":data["binding_checks"],"human_judgment":data["public_judgment"],
                "synthetic_planted_defect":True,"not_observed_physical_violation":True}


def panel_planner(data, refined: bool):
    fig,ax=plt.subplots(figsize=(3.45,3.65));ax.set(xlim=(0,1),ylim=(0,1));ax.axis("off")
    stages=["Original request","Required evidence","Planned obligations","Retrieved measurements","Completeness assessment"]
    if not refined:
        content=["Simulator label specified","Recorded time + joint positions",
                 "Recorded time retained; joint positions omitted","Retrieved set omits requested family",
                 "Reduced set marked complete"]
        highlighted={2,4}; top=f"{data['omission_cases']} historical temporal omissions"
    else:
        content=["Same simulator label","Recorded time + joint positions",
                 "Both evidence families retained","Source-bound values retrieved",
                 "Complete requested set validated"]
        highlighted={2,4}; top=(f"{data['plans_retained']}/{data['plans_retained']} plans retained both families\n"
                                f"{data['recovered_temporal_requests']}/{data['recovered_temporal_requests']} temporal requests recovered")
    ax.text(.02,.98,top,transform=ax.transAxes,ha="left",va="top",fontsize=7.7,
            color=PALETTE["orange"] if not refined else PALETTE["teal"],weight="bold")
    for i,(stage,value) in enumerate(zip(stages,content)):
        y=.82-i*.158
        fc=PALETTE["pale_orange"] if (not refined and i in highlighted) else PALETTE["pale_green"] if (refined and i in highlighted) else "white"
        ec=PALETTE["orange"] if (not refined and i in highlighted) else PALETTE["teal"] if (refined and i in highlighted) else PALETTE["gray"]
        ax.add_patch(FancyBboxPatch((.19,y-.088),.79,.115,boxstyle="round,pad=.008,rounding_size=.012",
                                    transform=ax.transAxes,facecolor=fc,edgecolor=ec,linewidth=.8))
        ax.text(.215,y-.031,stage,transform=ax.transAxes,ha="left",va="center",fontsize=7.1,
                color=PALETTE["navy"],weight="bold")
        ax.text(.215,y-.064,value,transform=ax.transAxes,ha="left",va="center",fontsize=7.2,
                color=PALETTE["dark"])
        if i<4:
            ax.add_patch(FancyArrowPatch((.115,y-.09),(.115,y-.145),transform=ax.transAxes,
                                         arrowstyle="-|>",mutation_scale=7,color=PALETTE["navy"],linewidth=.8))
    fig.subplots_adjust(left=.015,right=.015 if False else .99,top=.98,bottom=.025)
    return fig,{"type":"five-stage vertical process diagram","planner":"refined" if refined else "historical",
                "stages":list(zip(stages,content)),"omission_cases":data["omission_cases"],
                "plans_retained":data["plans_retained"],"recovered_temporal_requests":data["recovered_temporal_requests"]}


def sanitize_intact_figure(fig, figure_id: str) -> None:
    """Remove standalone headings and footer sentences while retaining plot labels."""
    remove = INTACT_TITLES.get(figure_id, set())
    for ax in fig.axes:
        for heading in (ax.title, ax._left_title, ax._right_title):
            if heading.get_text().strip() in remove:
                heading.set_text("")
        for text in list(ax.texts):
            if text.get_text().strip() in remove:
                text.remove()
        if figure_id in ("F11_OBJ1","F11_OBJ2","F11_OBJ3","F11_OBJ4","F11_OBJ5"):
            for text in ax.texts:
                if text.get_text().startswith("UNRESOLVED: no admissible physical Checker"):
                    text.set_text("No admissible physical Checker assessment; outcome: insufficient information.")
                    text.set_position((.35,3.78))
        elif figure_id in ("F11","F11V"):
            for text in ax.texts:
                if text.get_text().startswith("UNRESOLVED: no admissible physical Checker"):
                    text.set_text("No admissible physical Checker assessment; outcome: insufficient information.")
                    text.set_position((.35,3.88))
    for text in list(fig.texts):
        if text.get_text().strip() in INTACT_FIG_TEXT_EXACT.get(figure_id,set()):
            text.remove()
        elif figure_id in ("F11","F11V") and "Project-specific dashed unresolved_claim" in text.get_text():
            text.remove()
    if figure_id == "F05":
        for ax in fig.axes:
            for text in ax.texts:
                label = text.get_text().strip()
                if label == "TASK COHORT":
                    text.set_text("TASK\nCOHORT")
                elif label == "REQUIREMENT APPLICABILITY":
                    text.set_text("REQUIREMENT\nAPPLICABILITY")
                elif label == "APPLICABLE OUTCOME":
                    text.set_text("APPLICABLE\nOUTCOME")
                if label in {"TASK COHORT", "REQUIREMENT APPLICABILITY", "APPLICABLE OUTCOME"}:
                    text.set_fontsize(7.2)
        # Reserve left-side figure canvas for the full cohort labels instead of cropping them.
        fig.subplots_adjust(left=.25,right=.90,top=.88,bottom=.10)
    elif figure_id == "F10":
        # Repeated defect-group tick labels extend beyond the renderer's default left margin.
        fig.subplots_adjust(left=.19)


def make_layout_preview(output: Path, records: list[dict], intact_stems: list[str]) -> None:
    """Assemble visual review pages; preview labels are not written into panel files."""
    by_stem={r["figure_id"]:r for r in records}
    pages=[]
    def page_group(title, stems, cols, page_aspect=(11.7,8.3)):
        rows=math.ceil(len(stems)/cols)
        fig,axs=plt.subplots(rows,cols,figsize=page_aspect,squeeze=False)
        fig.suptitle(title,fontsize=12,weight="bold",color=PALETTE["navy"],y=.985)
        for i,stem in enumerate(stems):
            ax=axs.flat[i];ax.axis("off")
            image=Image.open(output/"png"/f"{stem}.png").convert("RGB")
            ax.imshow(np.asarray(image));ax.set_title(stem,fontsize=8.8,loc="left",pad=3)
        for ax in list(axs.flat)[len(stems):]: ax.remove()
        fig.tight_layout(rect=(.02,.02,.98,.95),h_pad=.6,w_pad=.4)
        pages.append(fig)
    # Give the ranking panel a full-width page and compare the two identical-scale
    # heatmaps side by side; three columns made the 0–1 annotations too small.
    page_group("F03 · historical ranking",
               ["F03_a_historical_ranking"],1)
    page_group("F03 · family-level retrieval comparison",
               ["F03_b_full_family_retrieval","F03_c_common_channel_retrieval"],2)
    page_group("F04 · corrected retrieval outcomes",
               ["F04_a_retrieval_outcomes","F04_b_source_integrity"],1)
    for title,stems in [
        ("F06 · retrospective classification",["F06_a_confusion_matrix","F06_b_classification_metrics"]),
        ("F06 combined · classification and transfer coverage",["F06_combined_a_classification","F06_combined_b_transfer_coverage"]),
        ("F08 · Critic mutation detection",["F08_a_model_only","F08_b_rules_and_model"]),
        ("F09 · Critic trade-off",["F09_a_detection_false_positive_tradeoff","F09_b_reference_correctness"]),
        ("F13 · planner remediation",["F13_a_historical_planner","F13_b_refined_planner"]),
    ]:
        page_group(title,stems,2 if len(stems)<4 else 2)
    f12_stems=["F12_a_original_argument","F12_b_critic_objection","F12_c_template_repair","F12_d_qwen_repair"]
    if all(stem in by_stem for stem in f12_stems):
        page_group("F12 · verified GSN revision comparison",f12_stems,2)
    for stem in intact_stems:
        page_group(f"Caption-free intact figure · {stem}",[stem],1)
    review=output/"preview/subfigure_layout_review.pdf"
    review.parent.mkdir(parents=True,exist_ok=True)
    with PdfPages(review,metadata={"Title":"Subfigure layout review","Author":""}) as pdf:
        for index,fig in enumerate(pages,1):
            pdf.savefig(fig,facecolor="white")
            fig.savefig(output/f"preview/subfigure_layout_page_{index:02d}.png",dpi=120,
                        facecolor="white",metadata={"Title":"Layout review page"})
    for fig in pages: plt.close(fig)
    # A page-thumbnail overview supplements the full-size vector PDF review.
    raster_dir=output/"preview/review_pages"
    raster_dir.mkdir(exist_ok=True)
    imgs=sorted((output/"preview").glob("subfigure_layout_page_*.png"))
    thumb_w=340; gap=18; col_count=3
    thumbs=[]
    for path in imgs:
        im=Image.open(path).convert("RGB"); nh=int(im.height*thumb_w/im.width)
        thumbs.append(im.resize((thumb_w,nh),Image.Resampling.LANCZOS))
    row_heights=[max(im.height for im in thumbs[i:i+col_count]) for i in range(0,len(thumbs),col_count)]
    canvas=Image.new("RGB",(gap+col_count*(thumb_w+gap),gap+sum(row_heights)+gap*(len(row_heights)-1)),"white")
    for i,im in enumerate(thumbs):
        row,col=divmod(i,col_count);x=gap+col*(thumb_w+gap);y=gap+sum(row_heights[:row])+gap*row
        canvas.paste(im,(x,y))
    canvas.save(output/"preview/subfigure_layout_review.png",dpi=(160,160))
    shutil.rmtree(raster_dir,ignore_errors=True)


def generate(repo_root: Path, output: Path, rq4_detail_root: Path | None = None):
    repo_root,render_module,aliases=import_repository_renderer(repo_root)
    repo_root=repo_root.expanduser().resolve()
    output=output.expanduser().resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise FileExistsError(f"refusing to reuse non-empty output directory: {output}")
    output.mkdir(parents=True,exist_ok=True)
    implementation_commit=git_commit(repo_root)
    for name in ("pdf","svg","png","provenance","source","preview"):
        (output/name).mkdir(parents=True,exist_ok=True)
    configure_matplotlib()
    records=[];source_records={};data_by_id={};prov_by_id={}
    with tempfile.TemporaryDirectory(prefix="overleaf_subfigures_") as scratch_text:
        scratch=Path(scratch_text)
        needed={"F03":"F03","F04":"F04","F06":"F06","F06_combined":"F06_combined",
                "F08":"F08","F09":"F09","F13":"F13"}
        for fid,stem in needed.items():
            status,fig,data,prov=call_renderer(render_module,repo_root,fid,scratch/"source"/fid,rq4_detail_root)
            if status!="generated":raise RuntimeError(f"required public source figure {fid} was blocked")
            if fig is not None:plt.close(fig)
            data_by_id[fid]=data;prov_by_id[fid]=prov;source_records[fid]=prov

        specs=[]
        fig,meta=panel_historical_ranking(data_by_id["F03"]);specs.append(("F03_a_historical_ranking",fig,meta,"F03"))
        for stem,which in [("F03_b_full_family_retrieval","full"),("F03_c_common_channel_retrieval","common")]:
            fig,meta=panel_family_heatmap(data_by_id["F03"],which);specs.append((stem,fig,meta,"F03"))
        for stem,func,fid in [("F04_a_retrieval_outcomes",panel_retrieval_outcomes,"F04"),
                              ("F04_b_source_integrity",panel_source_integrity,"F04")]:
            fig,meta=func(data_by_id[fid]);specs.append((stem,fig,meta,fid))
        for stem,func,fid in [("F06_a_confusion_matrix",lambda d:panel_confusion(d),"F06"),
                              ("F06_b_classification_metrics",panel_metrics,"F06"),
                              ("F06_combined_a_classification",lambda d:panel_confusion(d),"F06_combined"),
                              ("F06_combined_b_transfer_coverage",panel_transfer_coverage,"F06_combined")]:
            fig,meta=func(data_by_id[fid]);specs.append((stem,fig,meta,fid))
        for stem,variant in [("F08_a_model_only","model_only"),("F08_b_rules_and_model","rules_plus_model")]:
            fig,meta=panel_mutation_heatmap(data_by_id["F08"],variant);specs.append((stem,fig,meta,"F08"))
        for stem,func,fid in [("F09_a_detection_false_positive_tradeoff",panel_tradeoff_scatter,"F09"),
                              ("F09_b_reference_correctness",panel_reference_correctness,"F09")]:
            fig,meta=func(data_by_id[fid]);specs.append((stem,fig,meta,fid))

        # Re-validate the full response bundle and exact evaluated Qwen output before splitting F12.
        f12_status,f12_fig,f12_data,f12_prov=call_renderer(
            render_module,repo_root,"F12",scratch/"source"/"F12",rq4_detail_root)
        f12_ok=(f12_status=="generated" and
                f12_data.get("binding_checks",{}).get("output_id_matches_finalized_human_row") is True and
                f12_data.get("binding_checks",{}).get("result_proposal_matches_exact_response") is True and
                f12_data.get("binding_checks",{}).get("applied_statement_matches_exact_response_edit") is True)
        if f12_fig is not None:plt.close(f12_fig)
        source_records["F12"]=f12_prov
        if f12_ok:
            data_by_id["F12"]=f12_data;prov_by_id["F12"]=f12_prov
            for stem,kind in [("F12_a_original_argument","original"),("F12_b_critic_objection","critic"),
                              ("F12_c_template_repair","template"),("F12_d_qwen_repair","qwen")]:
                fig,meta=panel_revision(f12_data,kind);specs.append((stem,fig,meta,"F12"))
        else:
            (output/"provenance/F12_blocked.json").write_text(json.dumps({
                "figure_id":"F12","generation_status":"blocked",
                "reason":f12_data.get("reason","Exact frozen response/output/result/judgment binding was unavailable or failed."),
                "render_status":f12_status,"binding_checks":f12_data.get("binding_checks",{}),
                "source_artifacts":f12_prov.get("source_artifacts",[])
            },indent=2)+"\n")
        fig,meta=panel_planner(data_by_id["F13"],False);specs.append(("F13_a_historical_planner",fig,meta,"F13"))
        fig,meta=panel_planner(data_by_id["F13"],True);specs.append(("F13_b_refined_planner",fig,meta,"F13"))

        for stem,fig,meta,source_id in specs:
            original=prov_by_id[source_id]
            meta.update({"figure_id":stem,"derived_from_figure_id":source_id,
                         "source_commit":RESULTS_COMMIT,"generation_commit":implementation_commit,
                         "visualization_implementation_commit":implementation_commit,
                         "subfigure_exporter_path":"visualization/generate_subfigures.py",
                         "subfigure_exporter_sha256":EXPORTER_SHA256,
                         "source_artifacts":original.get("source_artifacts",[]),
                         "visualization_code":original.get("visualization_code",[]),
                         "plots_authoritative_saved_results":True,"captions_present":False,
                         "subfigure_captions_present":False,"panel_letters_present":False,
                         "standalone_titles_present":False})
            records.append(save_figure(fig,stem,output,meta))

        intact_stems=[]
        for fid,stem in INTACT.items():
            local_scratch=scratch/"intact"/fid
            status,fig,data,prov=call_renderer(render_module,repo_root,fid,local_scratch)
            if status!="generated" or fig is None:raise RuntimeError(f"intact figure {fid} could not be rendered")
            sanitize_intact_figure(fig,fid)
            meta={"figure_id":stem,"derived_from_figure_id":fid,"kind":"caption-free intact figure",
                  "source_commit":RESULTS_COMMIT,"generation_commit":implementation_commit,
                  "visualization_implementation_commit":implementation_commit,
                  "subfigure_exporter_path":"visualization/generate_subfigures.py",
                  "subfigure_exporter_sha256":EXPORTER_SHA256,
                  "source_artifacts":prov.get("source_artifacts",[]),"visualization_code":prov.get("visualization_code",[]),
                  "plotted_data_sha256":sha256(local_scratch/f"{fid}.data.json"),
                  "captions_present":False,"subfigure_captions_present":False,
                  "panel_letters_present":False,"standalone_titles_present":False,
                  "legends_and_plot_labels_preserved":True}
            records.append(save_figure(fig,stem,output,meta));intact_stems.append(stem)
            source_records[fid]=prov

        # F07 is a machine-readable blocked record only; no axes or synthetic trajectory are emitted.
        f07prov=json.loads((repo_root/"visualization/provenance/F07_controlled_fall_trajectory.provenance.json").read_text())
        (output/"provenance/F07_blocked.json").write_text(json.dumps({
            "figure_id":"F07","generation_status":"blocked",
            "reason":"Authorized source-bound physical measurements and approved labels are unavailable.",
            "required_inputs":["trajectory CSV","approved-label CSV","source-binding manifest","independently supplied manifest SHA-256"],
            "source_provenance":f07prov
        },indent=2)+"\n")
        source_records["F07"]=f07prov

    f12_generated=any(r["figure_id"]=="F12_a_original_argument" for r in records)
    manifest={"source_commit":RESULTS_COMMIT,"generation_commit":implementation_commit,
              "visualization_implementation_commit":implementation_commit,
              "subfigure_exporter":{"path":"visualization/generate_subfigures.py","sha256":EXPORTER_SHA256},
              "review_layouts":{"F04":{"orientation":"vertical","panels":["F04_a_retrieval_outcomes","F04_b_source_integrity"]}},
              "repository":"Automated-Multi-Agent-Safety-Case-Generation-for-Physical-AI-via-Empirical-Simulation-Grounding",
              "restricted_input_status":{"F07":"blocked: authorized measurements/labels unavailable",
              "F12":"generated after exact frozen response/output/result/judgment binding passed" if f12_generated else "blocked: required authorized inputs unavailable or failed verification"},
              "panel_count":len(records),"panels":records,"f07_status":"blocked"}
    (output/"provenance/figure_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    (output/"provenance/source_records.json").write_text(json.dumps(source_records,indent=2)+"\n")
    make_layout_preview(output,records,intact_stems)
    panel_inventory=json.loads((repo_root/"visualization/configurations/subfigures.json").read_text())
    generated={rec["figure_id"]:rec for rec in records}
    inventory={"generation_commit":implementation_commit,"frozen_source_commit":RESULTS_COMMIT,
               "generated_count":len(records),"blocked_panels":[],"files":[]}
    for spec in panel_inventory["panels"]:
        rec=generated.get(spec["panel_id"])
        if rec:
            inventory["files"].append({**spec,"outputs":rec["outputs"]})
        else:
            inventory["blocked_panels"].append(spec)
    (output/"file_inventory.json").write_text(json.dumps(inventory,indent=2)+"\n")
    write_readme(output,records)
    create_zip(output)
    return manifest


def create_zip(output: Path):
    archive=output/"Overleaf_Subfigures.zip"
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=8) as zf:
        for path in sorted(output.rglob("*")):
            if path.is_file() and path!=archive:
                zf.write(path,path.relative_to(output).as_posix())


def write_readme(output: Path, records: list[dict]):
    lines=["# Caption-free Overleaf subfigures", "",
           "Vector PDF, editable SVG, and 600-DPI PNG outputs are under `pdf/`, `svg/`, and `png/`.",
           "Every output figure is generated without figure captions, subcaptions, panel letters, or standalone titles.",
           "Frozen saved-results commit: `14d10980ddeef236b689370b33b0d53f4a9844f2`. The generation manifest records the visualization checkout commit and exact exporter checksum.",
           ("F12 panels were generated only after the frozen response bundle, exact output, archived result, and finalized-judgment checks passed."
            if any(r["figure_id"].startswith("F12_") for r in records) else
            "F12 is blocked in this public run; no revision statements are emitted without authorized bound inputs."),
           "F07 remains blocked because authorized trajectory and approved-label inputs were not supplied.", "",
           "Generation source: `visualization/generate_subfigures.py`. Reproduction: `python -m visualization.generate_subfigures --repo-root . --output-dir /path/to/new/empty/output`.",
           "Add `--rq4-detail-root /authorized/rq4/artifacts` only when reproducing the restricted F12 panels. F07 remains blocked without separately authorized measurement and approved-label inputs.", "",
           "## Files", ""]
    for rec in records:
        lines.append(f"- `{rec['figure_id']}` — PDF, SVG, PNG")
    (output/"README.md").write_text("\n".join(lines)+"\n")


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--rq4-detail-root",type=Path,
                        help="authorized local RQ4 detail tree; F12 is blocked if absent or unverified")
    args=parser.parse_args(argv)
    result=generate(args.repo_root,args.output_dir,args.rq4_detail_root)
    print(f"Generated {result['panel_count']} independent/intact figures; F07 remains blocked.")


if __name__=="__main__":
    main()

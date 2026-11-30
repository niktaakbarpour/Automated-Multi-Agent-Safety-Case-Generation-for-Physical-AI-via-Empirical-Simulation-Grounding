"""Public-output checks for independent caption-free subfigure exports."""
from __future__ import annotations

import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

from visualization.generate_subfigures import generate
from visualization.figures.render import render


REPO = Path(os.environ.get("SAFETY_REPO_ROOT", Path(__file__).resolve().parents[2])).resolve()


@pytest.fixture(scope="module")
def public_subfigures(tmp_path_factory):
    """Generate a full public-only bundle; F07 and F12 must fail closed."""
    output = tmp_path_factory.mktemp("public-subfigures") / "run"
    manifest = generate(REPO, output)
    return output, manifest


def _records(manifest):
    return {record["figure_id"]: record for record in manifest["panels"]}


def _svg_text(path):
    root = ET.parse(path).getroot()
    return " ".join(node.text or "" for node in root.iter() if node.tag.endswith("text"))


def test_subfigure_inventory_and_public_generation_count(public_subfigures):
    output, manifest = public_subfigures
    inventory = json.loads((REPO / "visualization/configurations/subfigures.json").read_text())
    specs = inventory["panels"]
    split = [item for item in specs if item["panel_id"].split("_")[0] in {
        "F03", "F04", "F06", "F08", "F09", "F12", "F13"
    }]
    intact = [item for item in specs if item["panel_id"].startswith(("F01_", "F02_", "F05_", "F10_", "F11_"))]
    assert len(split) == 19 and len(intact) == 11
    assert len(specs) == 31  # 30 deliverable panels plus the blocked F07 inventory record.
    assert {item["parent_figure"] for item in specs} >= {"F01", "F02", "F03", "F04", "F05", "F06", "F08", "F09", "F10", "F11", "F12", "F13"}
    assert len({item["panel_id"] for item in specs}) == len(specs)
    for item in specs:
        assert item["scientific_source"]
        assert isinstance(item["restricted_inputs"], list)
        assert isinstance(item["scientific_source_artifacts"], list)
        assert all(not Path(path).is_absolute() for path in item["scientific_source_artifacts"])
        if item["filename"]:
            assert item["output_filenames"] == [f"{ext}/{item['filename']}.{ext}" for ext in ("pdf", "svg", "png")]
        else:
            assert item["generation_status"] == "blocked" and item["output_filenames"] == []
    generated = _records(manifest)
    assert len(generated) == 26  # Four restricted F12 panels are absent in a public run.
    assert not any(panel.startswith("F07_") or panel.startswith("F12_") for panel in generated)
    assert json.loads((output / "file_inventory.json").read_text())["generated_count"] == 26


def test_all_public_exports_are_nonempty_and_captions_are_absent(public_subfigures):
    output, manifest = public_subfigures
    records = _records(manifest)
    for stem, record in records.items():
        assert record["source_commit"] == "14d10980ddeef236b689370b33b0d53f4a9844f2"
        assert record["visualization_implementation_commit"] == manifest["visualization_implementation_commit"]
        assert record["subfigure_exporter_sha256"] == manifest["subfigure_exporter"]["sha256"]
        assert record["captions_present"] is False
        assert record["subfigure_captions_present"] is False
        assert record["panel_letters_present"] is False
        assert record["standalone_titles_present"] is False
        assert record["clipped_text_count"] == 0
        for extension in ("pdf", "svg", "png"):
            path = output / extension / f"{stem}.{extension}"
            assert path.is_file() and path.stat().st_size > 0
        text = _svg_text(output / "svg" / f"{stem}.svg")
        assert not re.search(r"\([a-d]\)", text)
        if stem == "F01_framework_architecture":
            assert "Layered architecture" not in text
        if stem == "F10_revision_outcome_matrix":
            assert "Consensus judgments" not in text


def test_heatmap_pairs_have_independent_identical_colorbars(public_subfigures):
    output, manifest = public_subfigures
    records = _records(manifest)
    pairs = [("F03_b_full_family_retrieval", "F03_c_common_channel_retrieval"),
             ("F08_a_model_only", "F08_b_rules_and_model")]
    for left, right in pairs:
        a, b = records[left], records[right]
        assert a["figure_inches"] == b["figure_inches"]
        assert a["colorbar"] == b["colorbar"]
        assert a["colorbar"]["norm"] == {"vmin": 0.0, "vmax": 1.0}
        assert a["colorbar"]["ticks"] == [0.0, 0.25, 0.5, 0.75, 1.0]
        assert a["colorbar"]["label"]
        assert a["colorbar"]["cmap"] == b["colorbar"]["cmap"]
        for stem in (left, right):
            assert a["colorbar"]["label"] in _svg_text(output / "svg" / f"{stem}.svg")
    assert records["F03_b_full_family_retrieval"]["n"] == 136
    assert records["F03_c_common_channel_retrieval"]["n"] == 72


def test_split_values_match_authoritative_parent_saved_results(public_subfigures, tmp_path):
    output, manifest = public_subfigures
    records = _records(manifest)
    parent_data = {}
    for parent in ("F03", "F04", "F06", "F06_combined", "F08", "F09"):
        status = render(parent, REPO, tmp_path / parent)
        assert status == "generated"
        parent_data[parent] = json.loads((tmp_path / parent / f"{parent}.data.json").read_text())

    historical = records["F03_a_historical_ranking"]["data"]
    assert historical == parent_data["F03"]["historical_relevance"]
    methods = ["exact", "lexical", "semantic", "field_single", "hybrid_single", "bundle"]
    for stem, key in (("F03_b_full_family_retrieval", "full_n136"),
                      ("F03_c_common_channel_retrieval", "common_n72")):
        expected = [[parent_data["F03"][key][method][j] for j in range(4)] for method in methods]
        assert np.array_equal(records[stem]["values"], expected)
    assert records["F04_a_retrieval_outcomes"]["outcomes"] == parent_data["F04"]["normal_replay"]
    assert records["F04_b_source_integrity"]["faults"] == parent_data["F04"]["fault_injection"]["by_type"]
    assert records["F06_a_confusion_matrix"]["counts"] == parent_data["F06"]["confusion_matrix"]
    assert records["F06_combined_b_transfer_coverage"]["same_task"]["numerator"] == 20
    assert records["F06_combined_b_transfer_coverage"]["changed_task"]["numerator"] == 0
    assert records["F08_a_model_only"]["values"] == parent_data["F08"]["model_only"]
    assert records["F08_b_rules_and_model"]["values"] == parent_data["F08"]["rules_plus_model"]
    tradeoff = records["F09_a_detection_false_positive_tradeoff"]
    correctness = records["F09_b_reference_correctness"]
    assert tradeoff["detection"] == parent_data["F09"]["detection"]
    assert tradeoff["false_positives"] == parent_data["F09"]["false_positives"]
    assert correctness["model_only"] == parent_data["F09"]["overall_model"]
    assert correctness["rules_plus_model"] == parent_data["F09"]["overall_rules_model"]


def test_axis_endpoints_legends_and_scientific_annotations(public_subfigures):
    output, manifest = public_subfigures
    records = _records(manifest)
    ranking = records["F03_a_historical_ranking"]
    assert ranking["axis_limits"] == [0, 1] and ranking["endpoint_markers_clip_on"] is False
    transfer = records["F06_combined_b_transfer_coverage"]
    assert transfer["axis_bounds"] == [0, 1] and transfer["endpoint_markers_clip_on"] is False
    assert transfer["same_task"]["numerator"] == transfer["same_task"]["denominator"] == 20
    assert transfer["changed_task"]["numerator"] == 0 and transfer["changed_task"]["denominator"] == 100
    outcomes = records["F04_a_retrieval_outcomes"]
    assert outcomes["grid_shape"] == [9, 24] and outcomes["cell_count"] == 216
    assert outcomes["legend_columns"] == 2 and outcomes["legend_fontsize"] >= 9
    assert outcomes["outcomes"] == {"Verified complete": 133, "Correct abstention": 71, "Evaluation unavailable": 12}
    for stem in ("F08_a_model_only", "F08_b_rules_and_model"):
        text = _svg_text(output / "svg" / f"{stem}.svg")
        assert "Checker-admission status" in text
        assert "C had no admitted physical Checker verdict" not in text
    for stem in ("F09_a_detection_false_positive_tradeoff", "F09_b_reference_correctness"):
        text = _svg_text(output / "svg" / f"{stem}.svg")
        assert "Checker-admission status" in text
        assert "C had no admitted physical Checker verdict" not in text
    assert records["F09_a_detection_false_positive_tradeoff"]["marker_clip_on"] is False
    assert records["F09_b_reference_correctness"]["axis_bounds"] == [0, 1]
    assert records["F06_combined_a_classification"]["counts"] == [[7, 1], [2, 8]]


def test_restricted_panels_block_without_authorized_inputs_and_leave_no_outputs(public_subfigures):
    output, manifest = public_subfigures
    assert len(_records(manifest)) == 26
    f07 = json.loads((output / "provenance/F07_blocked.json").read_text())
    f12 = json.loads((output / "provenance/F12_blocked.json").read_text())
    assert f07["generation_status"] == "blocked"
    assert f12["generation_status"] == "blocked"
    for stem in ("F07_controlled_fall_trajectory", "F12_a_original_argument",
                 "F12_b_critic_objection", "F12_c_template_repair", "F12_d_qwen_repair"):
        for extension in ("pdf", "svg", "png"):
            assert not (output / extension / f"{stem}.{extension}").exists()


def test_output_directory_is_fresh_only_and_blocked_retry_cannot_contaminate(public_subfigures):
    output, _ = public_subfigures
    manifest_path = output / "provenance/figure_manifest.json"
    before = manifest_path.read_bytes()
    with pytest.raises(FileExistsError, match="refusing to reuse non-empty output directory"):
        generate(REPO, output)
    assert manifest_path.read_bytes() == before
    assert not list(output.glob("pdf/*F07*"))
    assert not list(output.glob("pdf/*F12*"))

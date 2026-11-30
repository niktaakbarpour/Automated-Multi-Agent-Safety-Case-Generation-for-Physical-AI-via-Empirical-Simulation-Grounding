import json
from pathlib import Path

from visualization.generate_all import ALIASES, IDS


ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "visualization"
RESULTS_COMMIT = "14d10980ddeef236b689370b33b0d53f4a9844f2"


def test_figure_inventory_matches_cli_and_committed_metadata():
    config = json.loads((PACKAGE / "configurations/figures.json").read_text())
    manifest = json.loads((PACKAGE / "provenance/figure_manifest.json").read_text())
    assert config["figure_ids"] == IDS
    assert [entry["figure_id"] for entry in manifest["figures"]] == IDS
    assert manifest["source_commit"] == RESULTS_COMMIT
    assert all(entry["source_commit"] == RESULTS_COMMIT for entry in manifest["figures"])
    assert "F11_ALL" not in config["figure_ids"]
    assert "F11_ALL" in config["historical_figure_ids"]
    assert "superseded" in config["historical_figure_ids"]["F11_ALL"].lower()
    assert "F11_ALL" not in {entry["figure_id"] for entry in manifest["figures"]}


def test_every_cli_figure_has_current_provenance_and_permitted_data():
    data_dir = PACKAGE / "data/permitted_plot_data"
    provenance_dir = PACKAGE / "provenance"
    assert set(p.name for p in data_dir.glob("*.data.json")) == {
        f"{base}.data.json" for base in ALIASES.values()
    }
    for figure_id, base in ALIASES.items():
        record = json.loads((provenance_dir / f"{base}.provenance.json").read_text())
        data = json.loads((data_dir / f"{base}.data.json").read_text())
        assert record["figure_id"] == figure_id
        assert record["source_commit"] == RESULTS_COMMIT
        assert data


def test_restricted_records_contain_no_private_statements_or_measurements():
    data_dir = PACKAGE / "data/permitted_plot_data"
    f12 = json.loads((data_dir / "F12_GSN_revision_comparison.data.json").read_text())
    f07 = json.loads((data_dir / "F07_controlled_fall_trajectory.data.json").read_text())
    assert f12["status"] == "blocked"
    assert not any(key in f12 for key in ("original_statement", "template_statement", "qwen_statement", "reply"))
    assert f07["status"] == "blocked"
    assert not any(key in f07 for key in ("trajectory", "measurements", "frames", "rows"))


def test_source_index_and_standalone_f12_commit_are_reconciled():
    sources = json.loads((PACKAGE / "provenance/data_sources.json").read_text())
    f12 = json.loads((PACKAGE / "provenance/F12_GSN_revision_comparison.provenance.json").read_text())
    assert sources["source_commit"] == RESULTS_COMMIT
    assert f12["source_commit"] == RESULTS_COMMIT
    assert not any("F11_all_object" in str(entry) or entry.get("figure_id") == "F11_ALL"
                   for entry in sources["source_artifacts"])
    assert {"F11_OBJ1", "F11_OBJ2", "F11_OBJ3", "F11_OBJ4", "F11_OBJ5"} <= set(IDS)

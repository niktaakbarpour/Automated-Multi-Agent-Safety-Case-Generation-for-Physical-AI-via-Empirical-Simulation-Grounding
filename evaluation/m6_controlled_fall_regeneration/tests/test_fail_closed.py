"""Regression tests for the fail-closed review fixes.

1. Confidential case-to-recording mappings: 0700 directory, 0600 files, no mapping on stdout.
2. Cohort construction fails closed on receipt/manifest disagreement.
3. The simulator asset tree is verified against the original asset manifest.
4. Scoring requires exactly one valid prediction per seed/condition.
5. Human-reference scoring stays blocked until the approved join and its provenance verify.

    cd evaluation/m6_controlled_fall_regeneration
    python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import contextlib
import copy
import csv
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import h5py

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import asset_provenance  # noqa: E402
import build_cohort  # noqa: E402
import common  # noqa: E402
import link_blinded_cases  # noqa: E402
import preflight_hestia  # noqa: E402
import prepare_reference_approval  # noqa: E402
import score_against_reference as score  # noqa: E402
from test_regeneration_package import Fixture  # noqa: E402

NEG = score.NEGATIVE_LABEL
POS = score.POSITIVE_LABEL


def mode(path):
    return stat.S_IMODE(Path(path).stat().st_mode)


# 1 ---------------------------------------------------------------------------
class ConfidentialMappingTests(unittest.TestCase):
    def make_case(self, root):
        fx = Fixture(root, runner_sha="f" * 64, seed=20261124)
        raw = Path(fx.cohort["groups"][0]["trials"]["pulse_candidate"]["original_recording_path"])
        blind = root / "case_secret.h5"
        with h5py.File(raw, "r") as src, h5py.File(blind, "w") as dst:
            for name in ("actions", "observations", "contacts"):
                src.copy(name, dst)
            pg = dst.create_group("physics")
            for name in link_blinded_cases.COPIED_PHYSICS:
                if name in src["physics"]:
                    src.copy("physics/" + name, pg, name=name)
        sham = Path(fx.cohort["groups"][0]["trials"]["matched_sham"]["original_recording_path"])
        with h5py.File(sham, "a") as h:
            h["physics/qpos"][0, 0] = 9.0
        fx.cohort["blinded_case_evidence"] = [{"path": str(blind), "sha256": common.sha256_file(blind),
                                               "size_bytes": blind.stat().st_size}]
        fx.save_cohort()
        return fx, raw, blind

    def run_link(self, fx, out):
        buf = io.StringIO()
        old = os.umask(0o022)  # a permissive caller umask must not leak through
        try:
            with contextlib.redirect_stdout(buf):
                code = link_blinded_cases.main(["--cohort", str(fx.cohort_path), "--output", str(out)])
        finally:
            os.umask(old)
        return code, buf.getvalue()

    def test_output_directory_and_files_are_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx, _, _ = self.make_case(root)
            out = root / "links"
            code, _ = self.run_link(fx, out)
            self.assertEqual(code, 0)
            self.assertEqual(mode(out), 0o700)
            for name in ("BLINDED_CASE_LINKS.json", "SHA256SUMS.txt"):
                self.assertEqual(mode(out / name), 0o600, name)

    def test_mapping_is_not_printed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx, raw, blind = self.make_case(root)
            _, stdout = self.run_link(fx, root / "links")
            self.assertNotIn(blind.name, stdout)
            self.assertNotIn("case_secret", stdout)
            self.assertNotIn(str(raw), stdout)
            self.assertNotIn("pulse_candidate", stdout)
            self.assertIn("linked 1/1", stdout)

    def test_existing_nonempty_output_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx, _, _ = self.make_case(root)
            out = root / "links"
            out.mkdir()
            (out / "old.txt").write_text("x")
            with self.assertRaises(FileExistsError):
                self.run_link(fx, out)


# 2 ---------------------------------------------------------------------------
class CohortFailClosedTests(unittest.TestCase):
    SEED = 20261127

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.handoff = Path(self.tmp.name) / "handoff"
        shutil.copytree(PKG / "handoff", self.handoff)
        self.receipt_path = self.handoff / "receipts" / f"seed{self.SEED}.execution_status.json"

    def tearDown(self):
        self.tmp.cleanup()

    def edit_receipt(self, condition, **changes):
        receipt = json.loads(self.receipt_path.read_text())
        if condition is None:
            receipt.update(changes)
        else:
            trial = next(r for r in receipt["results"] if r["condition_internal"] == condition)
            for key, value in changes.items():
                if key == "frame10_time_s":
                    trial["frame10_support_observation"]["time_s"] = value
                else:
                    trial[key] = value
        self.receipt_path.write_text(json.dumps(receipt))

    def edit_group(self, **changes):
        path = self.handoff / "group_manifest.csv"
        with path.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
            fields = list(rows[0])
        for row in rows:
            if int(row["seed"]) == self.SEED:
                row.update({k: str(v) for k, v in changes.items()})
        with path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def assert_refused(self):
        with self.assertRaises(ValueError):
            build_cohort.build(self.handoff)

    def test_unmodified_handoff_builds(self):
        self.assertEqual(len(build_cohort.build(self.handoff)["groups"]), 10)

    def test_receipt_disagreements_are_refused(self):
        cases = [
            ("pulse_candidate", {"pulse_start_s": 0.7}),
            ("pulse_candidate", {"pulse_duration_s": 0.2}),
            ("pulse_candidate", {"pulse_world_force_n": [0.5, 0, 0]}),
            ("pulse_candidate", {"pulse_native_step_count": 100}),
            ("pulse_candidate", {"pulse_enabled": False}),
            ("matched_sham", {"pulse_enabled": True}),
            ("matched_sham", {"pulse_world_force_n": [0.75, 0, 0]}),
            ("matched_sham", {"pulse_native_step_count": 25}),
            ("pulse_candidate", {"target_body_name": "ketchup_1_main"}),
            ("matched_sham", {"settling_action_count": 20}),
            ("pulse_candidate", {"stationary_hold_action_count": 200}),
            ("matched_sham", {"status": "failed"}),
            ("pulse_candidate", {"status": None}),
            ("matched_sham", {"initialization_seed": 1}),
            ("pulse_candidate", {"execution_kind": "historical_source_replay"}),
            ("pulse_candidate", {"recorded_20hz_samples": 257}),
            ("matched_sham", {"frame10_time_s": 0.55}),
            ("pulse_candidate", {"asset_manifest_sha256": "0" * 64}),
            ("matched_sham", {"source_simulator_xml_sha256": "0" * 64}),
            (None, {"status": "running"}),
        ]
        original = self.receipt_path.read_text()
        for condition, change in cases:
            with self.subTest(condition=condition, change=change):
                self.receipt_path.write_text(original)
                self.edit_receipt(condition, **change)
                self.assert_refused()

    def test_group_manifest_disagreements_are_refused(self):
        path = self.handoff / "group_manifest.csv"
        original = path.read_text()
        cases = [{"body_id": 23}, {"target_body": "ketchup_1_main"}, {"settling_steps": 11},
                 {"hold_steps": 246}, {"pulse_offset_after_frame10_s": 0.20},
                 {"pulse_start_absolute_s": 0.70}, {"pulse_duration_s": 0.20},
                 {"force_world_xyz_n": "0.5,0,0"}, {"terminal_frame": 258}]
        for change in cases:
            with self.subTest(change=change):
                path.write_text(original)
                self.edit_group(**change)
                self.assert_refused()


    def test_preflight_accepts_committed_cohort(self):
        cohort = json.loads((PKG / "cohort.json").read_text())
        ok, detail = preflight_hestia.cohort_matches_handoff(cohort)
        self.assertTrue(ok, detail)

    def test_preflight_rejects_hand_edited_cohort(self):
        cohort = json.loads((PKG / "cohort.json").read_text())
        cohort["groups"][0]["intervention"]["pulse_duration_s"] = 0.2
        ok, _ = preflight_hestia.cohort_matches_handoff(cohort)
        self.assertFalse(ok)

    def test_preflight_rejects_cohort_when_receipts_disagree(self):
        cohort = json.loads((PKG / "cohort.json").read_text())
        self.edit_receipt("pulse_candidate", pulse_native_step_count=100)
        ok, detail = preflight_hestia.cohort_matches_handoff(cohort, self.handoff)
        self.assertFalse(ok)
        self.assertIn("refused", detail)


# 3 ---------------------------------------------------------------------------
class AssetTreeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.assets = root / "libero" / "assets"
        (self.assets / "meshes").mkdir(parents=True)
        (self.assets / "textures").mkdir()
        self.mesh = self.assets / "meshes" / "cheese.obj"
        self.mesh.write_text("v 0 0 0\n")
        self.tex = self.assets / "textures" / "wood.png"
        self.tex.write_bytes(b"\x89PNG fixture")
        self.xml = root / "episode" / "simulator.xml"
        self.xml.parent.mkdir()
        self.write_xml([self.mesh, self.tex])
        self.manifest = root / "episode" / "simulator_asset_manifest.json"
        self.write_manifest([self.mesh, self.tex])
        self.roots = [("libero_assets", self.assets.resolve())]

    def tearDown(self):
        self.tmp.cleanup()

    def write_xml(self, files):
        mesh, tex = files[0], files[1]
        body = f'<mujoco><asset><mesh name="m" file="{mesh}"/><texture name="t" file="{tex}"/></asset></mujoco>'
        self.xml.write_text(body)

    def write_manifest(self, files):
        rows = [{"path": str(f), "sha256": common.sha256_file(f), "bytes": f.stat().st_size, "kind": "file"}
                for f in files]
        self.manifest.write_text(json.dumps({"assets": rows}))
        self.manifest_sha = common.sha256_file(self.manifest)

    def verify(self, sha=None, roots=None):
        return asset_provenance.verify_asset_tree(self.manifest, sha or self.manifest_sha, self.xml,
                                                  self.roots if roots is None else roots)

    def kinds(self, report):
        return {f["kind"] for f in report["failures"]}

    def test_matching_tree_verifies(self):
        report = self.verify()
        self.assertTrue(report["verified"], report["failures"])
        self.assertEqual(report["assets_unique"], 2)

    def test_manifest_hash_mismatch(self):
        report = self.verify(sha="0" * 64)
        self.assertFalse(report["verified"])
        self.assertIn("manifest_hash_mismatch", self.kinds(report))

    def test_changed_asset_content_same_size(self):
        self.mesh.write_text("v 1 0 0\n")
        report = self.verify()
        self.assertFalse(report["verified"])
        self.assertIn("asset_hash_mismatch", self.kinds(report))

    def test_changed_asset_size(self):
        self.tex.write_bytes(b"\x89PNG fixture, edited")
        self.assertIn("asset_size_mismatch", self.kinds(self.verify()))

    def test_missing_asset(self):
        self.tex.unlink()
        self.assertIn("asset_missing", self.kinds(self.verify()))

    def test_unmanifested_xml_dependency(self):
        extra = self.assets / "meshes" / "extra.obj"
        extra.write_text("v 2 0 0\n")
        self.xml.write_text(self.xml.read_text().replace(
            "</asset>", f'<mesh name="x" file="{extra}"/></asset>'))
        self.assertIn("unmanifested_xml_dependency", self.kinds(self.verify()))

    def test_relative_meshdir_reference_is_resolved(self):
        rel = os.path.relpath(self.assets / "meshes", self.xml.parent)
        self.xml.write_text(f'<mujoco><compiler meshdir="{rel}"/><asset><mesh name="m" file="cheese.obj"/>'
                            f'<texture name="t" file="{self.tex}"/></asset></mujoco>')
        self.assertTrue(self.verify()["verified"])

    def test_assets_outside_live_roots(self):
        other = [("libero_assets", (Path(self.tmp.name) / "other_install").resolve())]
        self.assertIn("asset_outside_live_roots", self.kinds(self.verify(roots=other)))

    def test_no_live_roots_is_unverified(self):
        report = self.verify(roots=[])
        self.assertFalse(report["verified"])
        self.assertIn("no_live_asset_roots", self.kinds(report))

    def test_missing_manifest(self):
        self.manifest.unlink()
        self.assertIn("manifest_missing", self.kinds(self.verify(sha="0" * 64)))

    def test_cohort_points_to_original_asset_manifest(self):
        cohort = json.loads((PKG / "cohort.json").read_text())
        self.assertEqual(cohort["source_asset_manifest_sha256"], build_cohort.ASSET_MANIFEST_SHA256)
        self.assertEqual(Path(cohort["source_asset_manifest_path"]).parent,
                         Path(cohort["source_simulator_xml_path"]).parent)


class RegenerationRequiresVerifiedPreflightTests(unittest.TestCase):
    """The GPU run must not start without a READY preflight with a verified asset tree."""

    RUNNER = PKG / "handoff/run_task8c_fresh_init.py"

    def run_wrapper(self, tmp, report):
        out = Path(tmp) / "regen"
        env = {**os.environ, "PYTHON": sys.executable, "RUNNER": str(self.RUNNER), "OUT_ROOT": str(out)}
        env.pop("PREFLIGHT", None)
        env.pop("DRY_RUN", None)
        if report is not None:
            path = Path(tmp) / "PREFLIGHT.json"
            path.write_text(json.dumps(report))
            env["PREFLIGHT"] = str(path)
        res = subprocess.run(["bash", str(PKG / "run_regeneration.sh")], capture_output=True, text=True, env=env)
        return res, out

    def good_report(self):
        return {"ready": True, "failed_checks": 0, "assets": {"verified": True},
                "runner_sha256": common.sha256_file(self.RUNNER),
                "cohort_sha256": common.sha256_file(PKG / "cohort.json")}

    def assert_refused(self, report, message):
        with tempfile.TemporaryDirectory() as tmp:
            res, out = self.run_wrapper(tmp, report)
            self.assertEqual(res.returncode, 2, res.stderr)
            self.assertIn(message, res.stderr)
            self.assertFalse(out.exists(), "no output may be created before the preflight gate")

    def test_missing_preflight_refused(self):
        self.assert_refused(None, "PREFLIGHT")

    def test_not_ready_refused(self):
        self.assert_refused({**self.good_report(), "ready": False, "failed_checks": 3}, "not READY")

    def test_unverified_assets_refused(self):
        self.assert_refused({**self.good_report(), "assets": {"verified": False}}, "asset tree is not verified")

    def test_preflight_for_other_runner_or_cohort_refused(self):
        self.assert_refused({**self.good_report(), "runner_sha256": "0" * 64}, "different runner")
        self.assert_refused({**self.good_report(), "cohort_sha256": "0" * 64}, "different cohort.json")

    def test_wrapper_sets_private_umask_before_creating_anything(self):
        text = (PKG / "run_regeneration.sh").read_text()
        self.assertIn("\numask 077\n", text)
        self.assertLess(text.index("umask 077"), text.index("mkdir"))


# 4 and 5: shared fixture ---------------------------------------------------------
SEEDS = list(range(20261124, 20261134))
CONDITIONS = ("matched_sham", "pulse_candidate")


class ScoringFixture:
    def __init__(self, root: Path):
        self.root = root
        self.cohort_path = root / "cohort.json"
        self.cohort = {"groups": [{"seed": s, "trials": {c: {} for c in CONDITIONS}} for s in SEEDS]}
        self.cohort_path.write_text(json.dumps(self.cohort))
        self.checker = root / "checker"
        self.checker.mkdir()
        self.predictions_path = self.checker / "PREDICTIONS.json"
        self.join = root / "reference_join.csv"
        self.source = root / "sealed_mapping.json"
        self.source.write_text('{"sealed": true}')
        self.approval = root / "APPROVAL.json"

    def predictions(self, sets=("regenerated",)):
        rows = []
        for which in sets:
            for s in SEEDS:
                for c in CONDITIONS:
                    rows.append({"set": which, "seed": s, "condition": c, "status": "EXECUTED",
                                 "outcome": "violation" if c == "pulse_candidate" else "no_violation",
                                 "binary_prediction": "positive" if c == "pulse_candidate" else "negative"})
        return rows

    def write_predictions(self, rows, **doc_changes):
        for p in self.checker.iterdir():
            p.unlink()
        doc = {"schema_version": score.PREDICTIONS_SCHEMA, "reference_labels_read": False, "predictions": rows}
        doc.update(doc_changes)
        self.predictions_path.write_text(json.dumps(doc))
        common.write_sha256sums(self.checker)

    def write_join(self, rows=None, private=True):
        if self.join.exists():
            self.join.unlink()
        rows = rows if rows is not None else [(s, c, POS if c == "pulse_candidate" else NEG)
                                              for s in SEEDS for c in CONDITIONS]
        text = "seed,condition,reference_label\n" + "".join(f"{s},{c},{l}\n" for s, c, l in rows)
        if private:
            common.write_private_text(self.join, text)
        else:
            self.join.write_text(text)
            os.chmod(self.join, 0o644)

    def write_approval(self, **changes):
        approval = prepare_reference_approval.build_approval(
            self.cohort_path, self.join, [f"sealed mapping={self.source}"], ["Approver One"])
        approval.update(changes)
        if self.approval.exists():
            self.approval.unlink()
        common.write_new_json(self.approval, approval, private=True)
        return common.sha256_file(self.approval)

    def run(self, approval_sha, out_name="scores"):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = score.main(["--cohort", str(self.cohort_path), "--predictions", str(self.predictions_path),
                               "--reference-join", str(self.join), "--reference-approval", str(self.approval),
                               "--reference-approval-sha256", approval_sha,
                               "--output", str(self.root / out_name)])
        return code, err.getvalue()


# 4 ---------------------------------------------------------------------------
class PredictionValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fx = ScoringFixture(Path(self.tmp.name))
        self.keys = score.cohort_keys(self.fx.cohort)

    def tearDown(self):
        self.tmp.cleanup()

    def assert_invalid(self, rows, **doc_changes):
        self.fx.write_predictions(rows, **doc_changes)
        with self.assertRaises(score.InvalidPredictions):
            score.validate_predictions(self.fx.predictions_path, self.keys)

    def test_complete_valid_predictions_accepted(self):
        self.fx.write_predictions(self.fx.predictions(("original", "regenerated")))
        by_set = score.validate_predictions(self.fx.predictions_path, self.keys)
        self.assertEqual({k: len(v) for k, v in by_set.items()}, {"original": 20, "regenerated": 20})

    def test_not_executed_without_label_accepted(self):
        rows = self.fx.predictions()
        rows[0] = {k: rows[0][k] for k in ("set", "seed", "condition")}
        rows[0]["status"] = "NOT_EXECUTED_RUNNER_PROVENANCE_UNVERIFIED"
        self.fx.write_predictions(rows)
        score.validate_predictions(self.fx.predictions_path, self.keys)

    def test_duplicate_rejected(self):
        rows = self.fx.predictions()
        self.assert_invalid(rows + [copy.deepcopy(rows[3])])

    def test_conflicting_duplicate_rejected(self):
        rows = self.fx.predictions()
        dup = copy.deepcopy(rows[3])
        dup["binary_prediction"] = "negative" if dup["binary_prediction"] == "positive" else "positive"
        self.assert_invalid(rows + [dup])

    def test_missing_rejected(self):
        self.assert_invalid(self.fx.predictions()[:-1])

    def test_set_missing_pairs_rejected_even_if_other_set_complete(self):
        rows = self.fx.predictions(("original", "regenerated"))
        self.assert_invalid([r for r in rows if not (r["set"] == "original" and r["seed"] == SEEDS[0])])

    def test_unknown_labels_rejected(self):
        for label in ("violation", "Positive", "", None, "indeterminate"):
            with self.subTest(label=label):
                rows = self.fx.predictions()
                rows[5]["binary_prediction"] = label
                self.assert_invalid(rows)

    def test_unknown_status_rejected(self):
        rows = self.fx.predictions()
        rows[0]["status"] = "DONE"
        self.assert_invalid(rows)

    def test_label_on_unexecuted_record_rejected(self):
        rows = self.fx.predictions()
        rows[0]["status"] = "ERROR"
        self.assert_invalid(rows)

    def test_unknown_seed_condition_and_set_rejected(self):
        for change in ({"seed": 1}, {"seed": str(SEEDS[0])}, {"condition": "pulse"}, {"set": "pilot"}):
            with self.subTest(change=change):
                rows = self.fx.predictions()
                rows[0].update(change)
                self.assert_invalid(rows)

    def test_executed_without_outcome_rejected(self):
        rows = self.fx.predictions()
        del rows[0]["outcome"]
        self.assert_invalid(rows)

    def test_reference_labels_read_rejected(self):
        self.assert_invalid(self.fx.predictions(), reference_labels_read=True)

    def test_tampered_predictions_rejected(self):
        self.fx.write_predictions(self.fx.predictions())
        doc = json.loads(self.fx.predictions_path.read_text())
        self.assertEqual(doc["predictions"][0]["binary_prediction"], "negative")
        doc["predictions"][0]["binary_prediction"] = "positive"
        self.fx.predictions_path.write_text(json.dumps(doc))
        with self.assertRaises(score.InvalidPredictions):
            score.validate_predictions(self.fx.predictions_path, self.keys)

    def test_missing_checksum_file_rejected(self):
        self.fx.write_predictions(self.fx.predictions())
        (self.fx.checker / "SHA256SUMS.txt").unlink()
        with self.assertRaises(score.InvalidPredictions):
            score.validate_predictions(self.fx.predictions_path, self.keys)

    def test_main_refuses_invalid_predictions_and_writes_nothing(self):
        self.fx.write_predictions(self.fx.predictions()[:-1])
        self.fx.write_join()
        sha = self.fx.write_approval()
        code, err = self.fx.run(sha)
        self.assertEqual(code, 2)
        self.assertIn("INVALID_PREDICTIONS", err)
        self.assertFalse((self.fx.root / "scores").exists())


# 5 ---------------------------------------------------------------------------
class ReferenceGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fx = ScoringFixture(Path(self.tmp.name))
        self.fx.write_predictions(self.fx.predictions(("original", "regenerated")))
        self.fx.write_join()

    def tearDown(self):
        self.tmp.cleanup()

    def assert_blocked(self, sha):
        code, err = self.fx.run(sha)
        self.assertEqual(code, 3, err)
        self.assertIn("BLOCKED", err)
        self.assertFalse((self.fx.root / "scores").exists(), "no output may be written while blocked")

    def test_approved_reference_scores_with_private_outputs(self):
        sha = self.fx.write_approval()
        code, err = self.fx.run(sha)
        self.assertEqual(code, 0, err)
        out = self.fx.root / "scores"
        self.assertEqual(mode(out), 0o700)
        for name in ("SCORES.json", "SCORES.md", "SHA256SUMS.txt"):
            self.assertEqual(mode(out / name), 0o600, name)
        result = json.loads((out / "SCORES.json").read_text())
        self.assertEqual(result["results"][0]["confusion"], {"TP": 10, "FP": 0, "TN": 10, "FN": 0})
        self.assertFalse(result["reference_rows_copied"])
        self.assertNotIn(POS, (out / "SCORES.json").read_text())

    def test_missing_approval_blocks(self):
        self.assert_blocked("0" * 64)

    def test_wrong_pinned_approval_hash_blocks(self):
        self.fx.write_approval()
        self.assert_blocked("0" * 64)

    def test_edited_approval_blocks(self):
        sha = self.fx.write_approval()
        approval = json.loads(self.fx.approval.read_text())
        approval["approved_by"] = ["Someone Else"]
        self.fx.approval.unlink()
        common.write_new_json(self.fx.approval, approval, private=True)
        self.assert_blocked(sha)

    def test_unapproved_status_blocks(self):
        for status in ("DRAFT", "PENDING", None):
            with self.subTest(status=status):
                self.assert_blocked(self.fx.write_approval(status=status))

    def test_no_approver_blocks(self):
        self.assert_blocked(self.fx.write_approval(approved_by=[]))

    def test_join_changed_after_approval_blocks(self):
        sha = self.fx.write_approval()
        rows = [(s, c, NEG) for s in SEEDS for c in CONDITIONS]
        self.fx.write_join(rows)
        self.assert_blocked(sha)

    def test_source_changed_after_approval_blocks(self):
        sha = self.fx.write_approval()
        self.fx.source.write_text('{"sealed": false}')
        self.assert_blocked(sha)

    def test_source_missing_blocks(self):
        sha = self.fx.write_approval()
        self.fx.source.unlink()
        self.assert_blocked(sha)

    def test_approval_for_other_cohort_blocks(self):
        self.assert_blocked(self.fx.write_approval(cohort_sha256="0" * 64))

    def test_world_readable_join_blocks(self):
        sha = self.fx.write_approval()
        os.chmod(self.fx.join, 0o644)
        self.assert_blocked(sha)

    def test_world_readable_approval_blocks(self):
        sha = self.fx.write_approval()
        os.chmod(self.fx.approval, 0o644)
        self.assert_blocked(sha)

    def test_incomplete_or_invalid_join_cannot_be_approved(self):
        bad_joins = [
            [(s, c, POS) for s in SEEDS for c in CONDITIONS][:-1],                       # missing row
            [(s, c, POS) for s in SEEDS for c in CONDITIONS] + [(SEEDS[0], CONDITIONS[0], POS)],  # duplicate
            [(s, c, "violation") for s in SEEDS for c in CONDITIONS],                    # unknown label
            [(s + 100, c, POS) for s in SEEDS for c in CONDITIONS],                      # not in cohort
        ]
        for rows in bad_joins:
            with self.subTest(rows=rows[-1]):
                self.fx.write_join(rows)
                with self.assertRaises(score.ReferenceBlocked):
                    self.fx.write_approval()

    def test_world_readable_join_cannot_be_approved(self):
        self.fx.write_join(private=False)
        with self.assertRaises(score.ReferenceBlocked):
            self.fx.write_approval()


if __name__ == "__main__":
    unittest.main()

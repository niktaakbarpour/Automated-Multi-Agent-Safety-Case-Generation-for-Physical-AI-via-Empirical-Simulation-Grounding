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
from unittest import mock
from pathlib import Path

import h5py

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import asset_provenance  # noqa: E402
import build_cohort  # noqa: E402
import common  # noqa: E402
import compare_regeneration  # noqa: E402
import link_blinded_cases  # noqa: E402
import preflight_hestia  # noqa: E402
import prepare_reference_approval  # noqa: E402
import run_frozen_checker  # noqa: E402
import score_against_reference as score  # noqa: E402
import check_frame10  # noqa: E402
import cohort_pins  # noqa: E402
from test_regeneration_package import Fixture, pinned_to  # noqa: E402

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
            with contextlib.redirect_stdout(buf), pinned_to(fx.cohort_path):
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
            common.write_private_text(path, json.dumps(report))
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


IDENTITY = "approver@yorku.ca"


class ScoringFixture:
    """Synthetic cohort, predictions and reference, with real SSH keys for signing approvals."""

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
        self.signature = root / "APPROVAL.json.sig"
        self.keys = root / "keys"
        self.keys.mkdir(mode=0o700)
        for name in ("approver", "intruder", "colleague"):
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", name,
                            "-f", str(self.keys / name)], check=True)
        self.allowed = root / "allowed_signers"
        self.write_allowed({IDENTITY: "approver", "colleague@yorku.ca": "colleague"})
        self.patches = [pinned_to(self.cohort_path), mock.patch.object(score, "ALLOWED_SIGNERS", self.allowed),
                        mock.patch.object(prepare_reference_approval, "ALLOWED_SIGNERS", self.allowed)]
        for patch in self.patches:
            patch.start()

    def stop(self):
        for patch in reversed(self.patches):
            patch.stop()

    def write_allowed(self, signers):
        lines = []
        for identity, key in signers.items():
            pub = (self.keys / f"{key}.pub").read_text().split()
            lines.append(f'{identity} namespaces="{score.SIGNATURE_NAMESPACE}" {pub[0]} {pub[1]}')
        self.allowed.write_text("# test signers\n" + "\n".join(lines) + "\n")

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

    def write_record(self, identity=IDENTITY, **changes):
        approval = prepare_reference_approval.build_approval(
            self.cohort_path, self.join, [f"sealed mapping={self.source}"], identity)
        approval.update(changes)
        if self.approval.exists():
            self.approval.unlink()
        common.write_new_json(self.approval, approval, private=True)

    def sign(self, key="approver", namespace=None):
        if self.signature.exists():
            self.signature.unlink()
        subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", str(self.keys / key),
                        "-n", namespace or score.SIGNATURE_NAMESPACE, str(self.approval)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def write_approval(self, identity=IDENTITY, key="approver", **changes):
        self.write_record(identity, **changes)
        self.sign(key)

    def run(self, out_name="scores"):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = score.main(["--cohort", str(self.cohort_path), "--predictions", str(self.predictions_path),
                               "--reference-join", str(self.join), "--reference-approval", str(self.approval),
                               "--reference-approval-signature", str(self.signature),
                               "--output", str(self.root / out_name)])
        return code, err.getvalue()


# 4 ---------------------------------------------------------------------------
class PredictionValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fx = ScoringFixture(Path(self.tmp.name))
        self.keys = score.cohort_keys(self.fx.cohort)

    def tearDown(self):
        self.fx.stop()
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
        self.fx.write_approval()
        code, err = self.fx.run()
        self.assertEqual(code, 2)
        self.assertIn("INVALID_PREDICTIONS", err)
        self.assertFalse((self.fx.root / "scores").exists())


# 5 ---------------------------------------------------------------------------
class ReferenceGateTests(unittest.TestCase):
    """Scoring runs only with an approval signed by an authorized key; otherwise BLOCKED, nothing written."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fx = ScoringFixture(Path(self.tmp.name))
        self.fx.write_predictions(self.fx.predictions(("original", "regenerated")))
        self.fx.write_join()

    def tearDown(self):
        self.fx.stop()
        self.tmp.cleanup()

    def assert_blocked(self, expect=None):
        code, err = self.fx.run()
        self.assertEqual(code, 3, err)
        self.assertIn("BLOCKED", err)
        if expect:
            self.assertIn(expect, err)
        self.assertFalse((self.fx.root / "scores").exists(), "no output may be written while blocked")

    def test_signed_approval_scores_with_private_outputs(self):
        self.fx.write_approval()
        code, err = self.fx.run()
        self.assertEqual(code, 0, err)
        out = self.fx.root / "scores"
        self.assertEqual(mode(out), 0o700)
        for name in ("SCORES.json", "SCORES.md", "SHA256SUMS.txt"):
            self.assertEqual(mode(out / name), 0o600, name)
        result = json.loads((out / "SCORES.json").read_text())
        self.assertEqual(result["results"][0]["confusion"], {"TP": 10, "FP": 0, "TN": 10, "FN": 0})
        self.assertEqual(result["reference_approver_identity"], IDENTITY)
        self.assertIn("Good", result["reference_signature_verification"])
        self.assertNotIn(POS, (out / "SCORES.json").read_text())

    def test_committed_signers_file_lists_no_keys_so_scoring_is_blocked(self):
        self.assertEqual(score.authorized_principals(PKG / "reference_allowed_signers"), [])
        self.fx.write_approval()
        with mock.patch.object(score, "ALLOWED_SIGNERS", PKG / "reference_allowed_signers"):
            self.assert_blocked("no authorized reference approver")

    def test_self_supplied_name_without_signature_blocks(self):
        self.fx.write_record()
        self.assert_blocked("signature not found")

    def test_self_supplied_unlisted_name_blocks(self):
        self.fx.write_approval(identity="nikta@yorku.ca", key="intruder")
        self.assert_blocked("not an authorized signer")

    def test_listed_name_signed_with_unlisted_key_blocks(self):
        self.fx.write_approval(identity=IDENTITY, key="intruder")
        self.assert_blocked("does not verify")

    def test_listed_name_signed_with_another_approvers_key_blocks(self):
        self.fx.write_approval(identity=IDENTITY, key="colleague")
        self.assert_blocked("does not verify")

    def test_wrong_signature_namespace_blocks(self):
        self.fx.write_record()
        self.fx.sign(namespace="file")
        self.assert_blocked("does not verify")

    def test_record_edited_after_signing_blocks(self):
        self.fx.write_approval()
        approval = json.loads(self.fx.approval.read_text())
        approval["notes"] = "edited"
        self.fx.approval.unlink()
        common.write_new_json(self.fx.approval, approval, private=True)
        self.assert_blocked("does not verify")

    def test_missing_ssh_keygen_blocks(self):
        self.fx.write_approval()
        with mock.patch.object(score.shutil, "which", return_value=None):
            self.assert_blocked("ssh-keygen is not available")

    def test_missing_approval_blocks(self):
        self.assert_blocked("not found")

    def test_no_approver_identity_blocks(self):
        self.fx.write_approval(approver_identity="")
        self.assert_blocked("no approver identity")

    def test_join_changed_after_approval_blocks(self):
        self.fx.write_approval()
        self.fx.write_join([(s, c, NEG) for s in SEEDS for c in CONDITIONS])
        self.assert_blocked("join SHA-256")

    def test_source_changed_after_approval_blocks(self):
        self.fx.write_approval()
        self.fx.source.write_text('{"sealed": false}')
        self.assert_blocked("changed since approval")

    def test_source_missing_blocks(self):
        self.fx.write_approval()
        self.fx.source.unlink()
        self.assert_blocked("source missing")

    def test_approval_for_other_cohort_blocks(self):
        self.fx.write_approval(cohort_sha256="0" * 64)
        self.assert_blocked("different cohort")

    def test_unpinned_cohort_blocks(self):
        self.fx.write_approval()
        with mock.patch.object(cohort_pins, "COHORT_SHA256", "0" * 64):
            self.assert_blocked("pinned verified cohort")

    def test_world_readable_join_blocks(self):
        self.fx.write_approval()
        os.chmod(self.fx.join, 0o644)
        self.assert_blocked("0600")

    def test_world_readable_approval_blocks(self):
        self.fx.write_approval()
        os.chmod(self.fx.approval, 0o644)
        self.assert_blocked("0600")

    def test_incomplete_or_invalid_join_cannot_be_recorded(self):
        bad_joins = [
            [(s, c, POS) for s in SEEDS for c in CONDITIONS][:-1],
            [(s, c, POS) for s in SEEDS for c in CONDITIONS] + [(SEEDS[0], CONDITIONS[0], POS)],
            [(s, c, "violation") for s in SEEDS for c in CONDITIONS],
            [(s + 100, c, POS) for s in SEEDS for c in CONDITIONS],
        ]
        for rows in bad_joins:
            with self.subTest(rows=rows[-1]):
                self.fx.write_join(rows)
                with self.assertRaises(score.ReferenceBlocked):
                    self.fx.write_record()

    def test_world_readable_join_cannot_be_recorded(self):
        self.fx.write_join(private=False)
        with self.assertRaises(score.ReferenceBlocked):
            self.fx.write_record()


# Second review round ------------------------------------------------------------
REAL_COHORT = PKG / "cohort.json"
RUNNER = PKG / "handoff/run_task8c_fresh_init.py"


class PrivateWorkAreaTests(unittest.TestCase):
    """Preflight report and work directory: 0700 directories, 0600 files."""

    def run_preflight(self, report):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = preflight_hestia.main(["--cohort", str(REAL_COHORT), "--runner", str(RUNNER),
                                          "--output-root", str(report.parent / "regenerated"),
                                          "--report", str(report), "--skip-original-hashes"])
        return code, err.getvalue()

    def test_preflight_report_is_private_in_new_work_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "work" / "PREFLIGHT.json"
            old = os.umask(0o022)
            try:
                self.run_preflight(report)
            finally:
                os.umask(old)
            self.assertEqual(mode(report.parent), 0o700)
            self.assertEqual(mode(report), 0o600)

    def test_preflight_refuses_shared_work_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            work.mkdir()
            os.chmod(work, 0o755)
            code, err = self.run_preflight(work / "PREFLIGHT.json")
            self.assertEqual(code, 2)
            self.assertIn("0700", err)
            self.assertFalse((work / "PREFLIGHT.json").exists())

    def test_compare_outputs_are_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = Fixture(Path(tmp), runner_sha="f" * 64)
            out = Path(tmp) / "cmp"
            old = os.umask(0o022)
            try:
                with pinned_to(fx.cohort_path), contextlib.redirect_stdout(io.StringIO()):
                    compare_regeneration.main(["--cohort", str(fx.cohort_path), "--regen-root",
                                               str(fx.regen_root), "--output", str(out)])
            finally:
                os.umask(old)
            self.assertEqual(mode(out), 0o700)
            for f in out.iterdir():
                self.assertEqual(mode(f), 0o600, f.name)


class WrapperPrivateInputsTests(unittest.TestCase):
    def run_wrapper(self, tmp, preflight_mode=0o600, work_mode=0o700):
        work = Path(tmp) / "work"
        work.mkdir(mode=0o700)
        os.chmod(work, work_mode)
        report = work / "PREFLIGHT.json"
        common.write_private_text(report, json.dumps({
            "ready": True, "assets": {"verified": True}, "runner_sha256": common.sha256_file(RUNNER),
            "cohort_sha256": common.sha256_file(REAL_COHORT)}))
        os.chmod(report, preflight_mode)
        env = {**os.environ, "PYTHON": sys.executable, "RUNNER": str(RUNNER),
               "OUT_ROOT": str(work / "regenerated"), "PREFLIGHT": str(report)}
        env.pop("DRY_RUN", None)
        return subprocess.run(["bash", str(PKG / "run_regeneration.sh")], capture_output=True, text=True, env=env), work

    def test_world_readable_preflight_report_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            res, work = self.run_wrapper(tmp, preflight_mode=0o644)
            self.assertEqual(res.returncode, 2, res.stderr)
            self.assertIn("PREFLIGHT.json must", res.stderr)
            self.assertFalse((work / "regenerated").exists())

    def test_shared_work_directory_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            res, work = self.run_wrapper(tmp, work_mode=0o755)
            self.assertEqual(res.returncode, 2, res.stderr)
            self.assertIn("0700", res.stderr)
            self.assertFalse((work / "regenerated").exists())


class PinnedCohortTests(unittest.TestCase):
    def test_committed_cohort_matches_pin_and_constants(self):
        self.assertEqual(common.sha256_file(REAL_COHORT), cohort_pins.COHORT_SHA256)
        cohort = cohort_pins.load_verified_cohort(REAL_COHORT)
        self.assertEqual(tuple(g["seed"] for g in cohort["groups"]), cohort_pins.VERIFIED_SEEDS)
        self.assertEqual(cohort_pins.VERIFIED_SEEDS, tuple(range(20261124, 20261134)))
        self.assertEqual(cohort_pins.VERIFIED_FORCE_WORLD_N, (0.75, 0.0, 0.0))
        self.assertEqual((cohort_pins.VERIFIED_PULSE_OFFSET_AFTER_FRAME10_S, cohort_pins.VERIFIED_PULSE_START_S,
                          cohort_pins.VERIFIED_PULSE_DURATION_S, cohort_pins.VERIFIED_PULSE_NATIVE_STEPS),
                         (0.70, 1.20, 0.05, 25))

    def test_modified_cohort_file_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            changed = Path(tmp) / "cohort.json"
            changed.write_text(REAL_COHORT.read_text().replace('"pulse_duration_s": 0.05', '"pulse_duration_s": 0.1'))
            with self.assertRaises(cohort_pins.UnverifiedCohort):
                cohort_pins.load_verified_cohort(changed)

    def test_every_step_refuses_unpinned_cohort(self):
        with tempfile.TemporaryDirectory() as tmp:
            changed = Path(tmp) / "cohort.json"
            changed.write_text(REAL_COHORT.read_text() + " ")
            calls = [
                (compare_regeneration.main, ["--cohort", str(changed), "--regen-root", tmp, "--output", f"{tmp}/c"]),
                (link_blinded_cases.main, ["--cohort", str(changed), "--output", f"{tmp}/l"]),
                (run_frozen_checker.main, ["--cohort", str(changed), "--runner", str(RUNNER), "--set", "original",
                                           "--output", f"{tmp}/k"]),
                (check_frame10.main, ["--cohort", str(changed), "--seed", "20261124", "--seed-dir", tmp]),
                (preflight_hestia.main, ["--cohort", str(changed), "--runner", str(RUNNER), "--output-root",
                                         f"{tmp}/o", "--report", f"{tmp}/w/PREFLIGHT.json"]),
            ]
            for fn, argv in calls:
                with self.subTest(step=fn.__module__):
                    with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                        self.assertNotEqual(fn(argv), 0)
            for name in ("c", "l", "k"):
                self.assertFalse((Path(tmp) / name).exists())

    def test_wrapper_refuses_unpinned_cohort_even_for_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            changed = Path(tmp) / "cohort.json"
            changed.write_text(REAL_COHORT.read_text() + " ")
            env = {**os.environ, "PYTHON": sys.executable, "RUNNER": str(RUNNER), "OUT_ROOT": f"{tmp}/o",
                   "COHORT": str(changed), "DRY_RUN": "1"}
            res = subprocess.run(["bash", str(PKG / "run_regeneration.sh")], capture_output=True, text=True, env=env)
            self.assertEqual(res.returncode, 2)
            self.assertIn("not the pinned verified cohort", res.stderr)


class SelfConsistentHandoffChangeTests(CohortFailClosedTests):
    """A manifest and receipts changed together still cannot alter the experiment."""

    def change_both(self, group_changes, pulse_changes):
        self.edit_group(**group_changes)
        self.edit_receipt("pulse_candidate", **pulse_changes)
        self.assert_refused()

    def test_consistent_force_change_refused(self):
        self.change_both({"force_world_xyz_n": "0.5,0,0"}, {"pulse_world_force_n": [0.5, 0.0, 0.0]})

    def test_consistent_duration_change_refused(self):
        self.change_both({"pulse_duration_s": 0.1}, {"pulse_duration_s": 0.1, "pulse_native_step_count": 50})

    def test_consistent_timing_change_refused(self):
        self.change_both({"pulse_offset_after_frame10_s": 0.2, "pulse_start_absolute_s": 0.7},
                         {"pulse_start_s": 0.7})

    def test_seed_set_change_refused(self):
        for name in ("group_manifest.csv", "recordings_manifest.csv"):
            path = self.handoff / name
            path.write_text(path.read_text().replace(str(self.SEED), "20269999"))
        old = self.receipt_path
        receipt = json.loads(old.read_text().replace(str(self.SEED), "20269999"))
        old.unlink()
        (old.parent / "seed20269999.execution_status.json").write_text(json.dumps(receipt))
        self.assert_refused()

    def test_preflight_rejects_consistently_changed_handoff(self):
        self.edit_group(force_world_xyz_n="0.5,0,0")
        self.edit_receipt("pulse_candidate", pulse_world_force_n=[0.5, 0.0, 0.0])
        ok, detail = preflight_hestia.cohort_matches_handoff(json.loads(REAL_COHORT.read_text()), self.handoff)
        self.assertFalse(ok)
        self.assertIn("pinned", detail)


class Frame10CheckTests(unittest.TestCase):
    EXPECTED = None

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cohort = json.loads(REAL_COHORT.read_text())
        self.seed = self.cohort["groups"][0]["seed"]
        self.expected = self.cohort["groups"][0]["frame10_initial_state_sha256"]
        self.dir = Path(self.tmp.name) / f"seed{self.seed}"
        write_seed_output(self.dir, self.expected)

    def tearDown(self):
        self.tmp.cleanup()

    def test_matching_seed_passes(self):
        ok, problems = check_frame10.check_seed(self.cohort, self.seed, self.dir)
        self.assertTrue(ok, problems)

    def test_provenance_hash_mismatch_fails(self):
        prov = self.dir / "pulse_candidate_provenance.json"
        doc = json.loads(prov.read_text())
        doc["initial_state_sha256"] = "0" * 64
        prov.write_text(json.dumps(doc))
        self.assertFalse(check_frame10.check_seed(self.cohort, self.seed, self.dir)[0])

    def test_execution_status_hash_mismatch_fails(self):
        status = self.dir / "execution_status.json"
        doc = json.loads(status.read_text())
        doc["results"][0]["initial_state_sha256"] = "0" * 64
        status.write_text(json.dumps(doc))
        self.assertFalse(check_frame10.check_seed(self.cohort, self.seed, self.dir)[0])

    def test_provenance_for_other_recording_fails(self):
        (self.dir / "matched_sham.h5").write_bytes(b"different recording")
        self.assertFalse(check_frame10.check_seed(self.cohort, self.seed, self.dir)[0])

    def test_missing_output_fails(self):
        (self.dir / "matched_sham.h5").unlink()
        self.assertFalse(check_frame10.check_seed(self.cohort, self.seed, self.dir)[0])

    def test_cli_exit_status(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check_frame10.main(["--cohort", str(REAL_COHORT), "--seed", str(self.seed),
                                                 "--seed-dir", str(self.dir)]), 0)
        (self.dir / "execution_status.json").write_text("{}")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(check_frame10.main(["--cohort", str(REAL_COHORT), "--seed", str(self.seed),
                                                 "--seed-dir", str(self.dir)]), check_frame10.MISMATCH)


def write_seed_output(seed_dir, frame10_hash):
    seed_dir = Path(seed_dir)
    seed_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for condition in ("matched_sham", "pulse_candidate"):
        h5 = seed_dir / f"{condition}.h5"
        h5.write_bytes(f"stand-in recording {condition}".encode())
        (seed_dir / f"{condition}_provenance.json").write_text(json.dumps(
            {"artifact_sha256": common.sha256_file(h5), "initial_state_sha256": frame10_hash}))
        results.append({"condition_internal": condition, "initial_state_sha256": frame10_hash})
    (seed_dir / "execution_status.json").write_text(json.dumps({"results": results}))


STAND_IN_RECORDER = r"""
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from test_fail_closed import write_seed_output
args = sys.argv[3:]
seed = int(args[args.index("--fresh-seed") + 1])
out = Path(args[args.index("--output-dir") + 1])
cohort = json.loads(Path(sys.argv[2]).read_text())
expected = next(g for g in cohort["groups"] if g["seed"] == seed)["frame10_initial_state_sha256"]
bad_seed = int(Path(sys.argv[2]).parent.joinpath("BAD_SEED").read_text())
out.mkdir(mode=0o700)
write_seed_output(out, "0" * 64 if seed == bad_seed else expected)
"""


class WrapperStopsOnFrame10MismatchTests(unittest.TestCase):
    """End to end: the wrapper stops at the first seed whose frame-10 hash differs."""

    def run_with_bad_seed(self, bad_seed):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        work = root / "work"
        work.mkdir(mode=0o700)
        (root / "BAD_SEED").write_text(str(bad_seed))
        shutil.copy(REAL_COHORT, root / "cohort.json")
        (root / "recorder.py").write_text(STAND_IN_RECORDER)
        # PYTHON stand-in: the recorder invocation is replaced, everything else runs real Python.
        stub = root / "python"
        stub.write_text(f"""#!/bin/bash
if [[ "$1" == "{RUNNER}" ]]; then shift; exec "{sys.executable}" "{root}/recorder.py" "{PKG / 'tests'}" "{root}/cohort.json" "$@"; fi
exec "{sys.executable}" "$@"
""")
        stub.chmod(0o700)
        report = work / "PREFLIGHT.json"
        common.write_private_text(report, json.dumps({
            "ready": True, "assets": {"verified": True}, "runner_sha256": common.sha256_file(RUNNER),
            "cohort_sha256": common.sha256_file(REAL_COHORT)}))
        out = work / "regenerated"
        env = {**os.environ, "PYTHON": str(stub), "RUNNER": str(RUNNER), "OUT_ROOT": str(out),
               "PREFLIGHT": str(report), "SEEDS": "20261124 20261125 20261126"}
        env.pop("DRY_RUN", None)
        res = subprocess.run(["bash", str(PKG / "run_regeneration.sh")], capture_output=True, text=True, env=env)
        return res, out

    def test_stops_immediately_after_mismatching_seed(self):
        res, out = self.run_with_bad_seed(20261125)
        self.assertEqual(res.returncode, 4, res.stderr)
        self.assertIn("STOPPED: seed 20261125", res.stderr)
        self.assertTrue((out / "seed20261124").is_dir())
        self.assertTrue((out / "seed20261125").is_dir())
        self.assertFalse((out / "seed20261126").exists(), "no seed may run after a frame-10 mismatch")
        ledger = [json.loads(l) for l in (out / "RUN_LEDGER.jsonl").read_text().splitlines()]
        checks = [r for r in ledger if "frame10_check_exit_status" in r]
        self.assertEqual([(r["seed"], r["frame10_check_exit_status"]) for r in checks],
                         [(20261124, 0), (20261125, 4)])

    def test_completes_when_every_seed_matches(self):
        res, out = self.run_with_bad_seed(0)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue((out / "seed20261126").is_dir())
        self.assertEqual(mode(out), 0o700)


if __name__ == "__main__":
    unittest.main()

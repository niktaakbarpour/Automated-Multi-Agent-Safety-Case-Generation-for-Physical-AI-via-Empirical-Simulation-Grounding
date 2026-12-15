"""CPU tests for the M6 controlled-fall regeneration package.

Synthetic HDF5 recordings follow the recovered recorder's layout. No LIBERO,
MuJoCo, GPU or original recording is needed.

    cd evaluation/m6_controlled_fall_regeneration
    python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import copy
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import h5py
import numpy as np

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[1]
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO / "evaluation/r1_v4/task8c_r1v3_adapter"))
sys.path.insert(0, str(REPO / "evaluation/r1_v4/task8c_r1v3_adapter/tests"))
sys.path.insert(0, str(REPO / "evaluation/r1_v3"))

import build_cohort  # noqa: E402
import cohort_pins  # noqa: E402
import common  # noqa: E402
import compare_regeneration  # noqa: E402
import link_blinded_cases  # noqa: E402
import run_frozen_checker  # noqa: E402
import score_against_reference  # noqa: E402
import task8c_adapter  # noqa: E402
from test_task8c_adapter import fixture_geometry, write_h5  # noqa: E402


def pinned_to(cohort_path):
    """Treat a synthetic test cohort as the pinned cohort (the real pin is tested separately)."""
    return mock.patch.object(cohort_pins, "COHORT_SHA256", common.sha256_file(cohort_path))

SAMPLES = 6426


def write_recording(path, *, pulse, seed, qpos_shift=0.0, renderer="NVIDIA L40S/PCIe/SSE2",
                    pulse_steps=25):
    """Adapter-valid fixture plus the recorder's extra channels and attributes."""
    write_h5(path)
    with h5py.File(path, "a") as h:
        force = np.zeros((SAMPLES, 6))
        if pulse:
            first = 601  # native sample whose pre-step time is 1.20 s
            force[first:first + pulse_steps, 0] = 0.75
        h["physics"].create_dataset("pulse_force_world", data=force)
        qpos = np.full((SAMPLES, 4), 0.25)
        qpos[-1, 0] += qpos_shift
        h["physics"].create_dataset("qpos", data=qpos)
        h["physics"].create_dataset("qvel", data=np.full((SAMPLES, 3), 0.01))
        h["observations"].create_dataset("target_body_xipos", data=np.tile([0.1, 0.2, 0.3], (258, 1)))
        h["observations"].create_dataset("agentview_image", data=np.zeros((258, 2, 2, 3), dtype=np.uint8))
        h["observations"].create_dataset("wrist_image", data=np.zeros((258, 2, 2, 3), dtype=np.uint8))
        h.attrs["initialization_seed"] = seed
        h.attrs["pulse_enabled"] = pulse
        h.attrs["pulse_start_s"] = 1.2 if pulse else -1
        h.attrs["pulse_duration_s"] = 0.05 if pulse else 0.0
        h.attrs["pulse_world_force_n"] = np.array([0.75, 0, 0]) if pulse else np.zeros(3)
        h.attrs["gl_renderer"] = renderer
        h.attrs["target_body_id"] = 22


def trial_fields(pulse):
    return {
        "action_stream_sha256": "a" * 64, "settling_actions_sha256": "b" * 64,
        "initial_state_sha256": "c" * 64, "fresh_terminal_state_sha256": None if pulse else "d" * 64,
        "frame10_support_observation": {"direct_designated_table_contact_count": 4},
        "pulse_enabled": pulse, "pulse_start_s": 1.2 if pulse else None,
        "pulse_duration_s": 0.05 if pulse else 0.0, "pulse_world_force_n": [0.75, 0, 0] if pulse else [0, 0, 0],
        "pulse_native_step_count": 25 if pulse else 0, "physics_step_count": SAMPLES,
        "recorded_20hz_samples": 258, "terminal_time_s": 12.85,
    }


class Fixture:
    """One synthetic group: originals, a regenerated copy and a cohort file."""

    def __init__(self, root: Path, runner_sha: str, seed: int = 20261125):
        self.root = root
        orig_dir = root / "original"
        regen_dir = root / "regen" / f"seed{seed}"
        orig_dir.mkdir(parents=True)
        regen_dir.mkdir(parents=True)
        trials = {}
        for condition, pulse in (("matched_sham", False), ("pulse_candidate", True)):
            original = orig_dir / f"{condition}.h5"
            write_recording(original, pulse=pulse, seed=seed)
            regenerated = regen_dir / f"{condition}.h5"
            shutil.copyfile(original, regenerated)
            fields = trial_fields(pulse)
            trials[condition] = {**fields, "original_recording_path": str(original),
                                 "original_recording_size_bytes": original.stat().st_size,
                                 "original_recording_sha256": common.sha256_file(original),
                                 "original_runner_sha256": runner_sha,
                                 "source_id": f"src_{seed}"}
            self.write_provenance(regen_dir, condition, fields, runner_sha, seed)
        self.regen_root = root / "regen"
        self.regen_dir = regen_dir
        self.cohort = {
            "recovered_runner_sha256": runner_sha,
            "groups": [{"seed": seed, "frame10_initial_state_sha256": "c" * 64,
                        "original_runner_recovered": True, "original_runner_sha256": runner_sha,
                        "intervention": {"pulse_start_absolute_s": 1.2},
                        "trials": trials}],
        }
        self.cohort_path = root / "cohort.json"
        self.save_cohort()

    def write_provenance(self, regen_dir, condition, fields, runner_sha, seed):
        h5 = regen_dir / f"{condition}.h5"
        prov = {**fields, "seed": seed, "calibration_runner_sha256": runner_sha,
                "artifact_sha256": common.sha256_file(h5), "source_id": f"src_{seed}"}
        (regen_dir / f"{condition}_provenance.json").write_text(json.dumps(prov))

    def save_cohort(self):
        self.cohort_path.write_text(json.dumps(self.cohort))


class BuildCohortTests(unittest.TestCase):
    def test_real_handoff_manifests_are_consistent(self):
        cohort = build_cohort.build(PKG / "handoff")
        self.assertEqual([g["seed"] for g in cohort["groups"]], list(range(20261124, 20261134)))
        for g in cohort["groups"]:
            self.assertEqual(g["intervention"]["pulse_offset_after_frame10_s"], 0.70)
            self.assertEqual(g["intervention"]["pulse_start_absolute_s"], 1.20)
            self.assertEqual(g["intervention"]["force_world_xyz_n"], [0.75, 0.0, 0.0])
            self.assertEqual(g["trials"]["pulse_candidate"]["pulse_native_step_count"], 25)
            self.assertEqual(g["trials"]["matched_sham"]["pulse_native_step_count"], 0)
        recovered = [g["seed"] for g in cohort["groups"] if g["original_runner_recovered"]]
        self.assertEqual(recovered, list(range(20261125, 20261134)))
        self.assertNotIn("blinded_case_evidence", cohort)

    def test_committed_cohort_matches_handoff(self):
        committed = json.loads((PKG / "cohort.json").read_text())
        self.assertEqual(committed["groups"], build_cohort.build(PKG / "handoff")["groups"])

    def test_bundled_runner_is_the_recovered_runner(self):
        self.assertEqual(common.sha256_file(Path(os.environ["M6_PRIVATE_RUNNER"])),
                         build_cohort.RECOVERED_RUNNER_SHA256)


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.fx = Fixture(self.root, runner_sha="f" * 64)

    def tearDown(self):
        self.tmp.cleanup()

    def run_compare(self):
        out = self.root / "cmp"
        with pinned_to(self.fx.cohort_path):
            code = compare_regeneration.main(["--cohort", str(self.fx.cohort_path),
                                              "--regen-root", str(self.fx.regen_root), "--output", str(out)])
        return code, json.loads((out / "REGENERATION_COMPARISON.json").read_text())

    def test_identical_regeneration_passes(self):
        code, report = self.run_compare()
        self.assertEqual(code, 0)
        for rec in report["recordings"]:
            self.assertTrue(rec["all_checks_pass"], rec["checks"])
            self.assertEqual(rec["hdf5_comparison"]["state_verdict"], "EXACT_STATE_REPRODUCTION")
            self.assertTrue(rec["byte_identical_to_original"])
        pulse = next(r for r in report["recordings"] if r["condition"] == "pulse_candidate")
        self.assertEqual(pulse["recorded_intervention"]["native_steps_with_force"], 25)
        self.assertAlmostEqual(pulse["recorded_intervention"]["first_step_time_s"], 1.2, places=9)

    def test_environment_only_attribute_difference_still_passes(self):
        path = self.fx.regen_dir / "matched_sham.h5"
        with h5py.File(path, "a") as h:
            h.attrs["gl_renderer"] = "NVIDIA other"
        self.fx.write_provenance(self.fx.regen_dir, "matched_sham", trial_fields(False), "f" * 64, 20261125)
        code, report = self.run_compare()
        sham = next(r for r in report["recordings"] if r["condition"] == "matched_sham")
        self.assertTrue(sham["all_checks_pass"])
        self.assertFalse(sham["byte_identical_to_original"])
        self.assertIn("gl_renderer", sham["hdf5_comparison"]["attribute_differences"])

    def test_state_divergence_fails(self):
        path = self.fx.regen_dir / "matched_sham.h5"
        path.unlink()
        write_recording(path, pulse=False, seed=20261125, qpos_shift=1e-6)
        self.fx.write_provenance(self.fx.regen_dir, "matched_sham", trial_fields(False), "f" * 64, 20261125)
        code, report = self.run_compare()
        self.assertEqual(code, 1)
        sham = next(r for r in report["recordings"] if r["condition"] == "matched_sham")
        self.assertEqual(sham["hdf5_comparison"]["state_verdict"], "DIVERGED")
        self.assertEqual(sham["hdf5_comparison"]["datasets"]["physics/qpos"]["differing_elements"], 1)

    def test_wrong_pulse_length_fails_from_force_channel(self):
        path = self.fx.regen_dir / "pulse_candidate.h5"
        path.unlink()
        write_recording(path, pulse=True, seed=20261125, pulse_steps=24)
        self.fx.write_provenance(self.fx.regen_dir, "pulse_candidate", trial_fields(True), "f" * 64, 20261125)
        code, report = self.run_compare()
        pulse = next(r for r in report["recordings"] if r["condition"] == "pulse_candidate")
        failed = [c["check"] for c in pulse["checks"] if not c["pass"]]
        self.assertTrue(any("25 contiguous" in name for name in failed), failed)

    def test_mismatched_frame10_hash_fails(self):
        prov_path = self.fx.regen_dir / "matched_sham_provenance.json"
        prov = json.loads(prov_path.read_text())
        prov["initial_state_sha256"] = "0" * 64
        prov_path.write_text(json.dumps(prov))
        code, report = self.run_compare()
        self.assertEqual(code, 1)

    def test_missing_regeneration_reported(self):
        shutil.rmtree(self.fx.regen_dir)
        code, report = self.run_compare()
        self.assertEqual({r["status"] for r in report["recordings"]}, {"REGENERATED_OUTPUT_MISSING"})

    def test_refuses_existing_output(self):
        (self.root / "cmp").mkdir()
        (self.root / "cmp" / "x").write_text("x")
        with self.assertRaises(FileExistsError):
            self.run_compare()


class LinkTests(unittest.TestCase):
    def test_blinded_copy_links_to_exact_raw_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx = Fixture(root, runner_sha="f" * 64, seed=20261124)
            raw = Path(fx.cohort["groups"][0]["trials"]["pulse_candidate"]["original_recording_path"])
            blind = root / "case_test.h5"
            with h5py.File(raw, "r") as src, h5py.File(blind, "w") as dst:
                dst.attrs["blind_case_id"] = "case_test"
                for name in ("actions", "observations", "contacts"):
                    src.copy(name, dst)
                pg = dst.create_group("physics")
                for name in link_blinded_cases.COPIED_PHYSICS:
                    if name in src["physics"]:
                        src.copy("physics/" + name, pg, name=name)
            common.write_new_json(fx.cohort_path.with_name("private-evidence.json"), [{"path": str(blind), "sha256": common.sha256_file(blind),
                                                   "size_bytes": blind.stat().st_size}], private=True)
            # make the sham differ so the link is unambiguous
            sham = Path(fx.cohort["groups"][0]["trials"]["matched_sham"]["original_recording_path"])
            with h5py.File(sham, "a") as h:
                h["physics/qpos"][0, 0] = 9.0
            fx.save_cohort()
            with pinned_to(fx.cohort_path):
                code = link_blinded_cases.main(["--cohort", str(fx.cohort_path), "--private-evidence",
                                              str(fx.cohort_path.with_name("private-evidence.json")), "--output", str(root / "links")])
            report = json.loads((root / "links/BLINDED_CASE_LINKS.json").read_text())
            self.assertEqual(code, 0)
            self.assertEqual(report["links"][0]["exact_sources"], [str(raw)])
            self.assertNotEqual(common.sha256_file(blind), common.sha256_file(raw))


class CheckerDriverTests(unittest.TestCase):
    """Exercise the driver with the adapter's own synthetic geometry fixture."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.runner = self.root / "runner.py"
        self.runner.write_text("fixture runner bytes\n")
        self.runner_sha = common.sha256_file(self.runner)
        self.xml = self.root / "simulator.xml"
        self.xml.write_text("fixture XML bytes")
        self.old_xml = task8c_adapter.EXPECTED_XML_SHA256
        task8c_adapter.EXPECTED_XML_SHA256 = common.sha256_file(self.xml)
        index = fixture_geometry()
        index["source_xml_sha256"] = task8c_adapter.EXPECTED_XML_SHA256
        import r1_checker
        from cohort_execution_wrapper import execute_prepared_case
        checker_config = json.loads((REPO / "evaluation/r1_v3/config.json").read_text())
        checker_config["objects"] = ["cream_cheese_1"]  # the fixture inventory holds only the target
        self.frozen = {
            "adapter": task8c_adapter, "evaluate": r1_checker.evaluate, "execute": execute_prepared_case,
            "checker_config": checker_config, "geometry_index": index,
            "physical_config": dict(table_geom_ids=[10], floor_geom_ids=[8],
                                    gripper_left_ids=[76], gripper_right_ids=[79]),
            "entity_inventory": {"schema_version": "corrected-entity-inventory-v2", "records": [
                {"source_xml_sha256": task8c_adapter.EXPECTED_XML_SHA256, "entities": [
                    {"name": "cream_cheese_1", "root_body_name": "cream_cheese_1_main", "body_id": 22,
                     "native_geom_ids": [1]}]}]},
        }
        self.recording = self.root / "rec.h5"
        write_h5(self.recording)

    def tearDown(self):
        task8c_adapter.EXPECTED_XML_SHA256 = self.old_xml
        self.tmp.cleanup()

    def row(self, runner_sha):
        return dict(set="regenerated", seed=20261125, condition="matched_sham", path=self.recording,
                    expected_sha256=common.sha256_file(self.recording), runner_sha256=runner_sha,
                    source_id="src")

    def test_verified_runner_executes_frozen_checker(self):
        out = self.root / "out"
        out.mkdir()
        pred = run_frozen_checker.run_one(self.row(self.runner_sha), self.frozen, self.runner,
                                          self.runner_sha, self.xml, out)
        self.assertEqual(pred["status"], "EXECUTED", pred.get("error"))
        self.assertIn(pred["binary_prediction"], ("positive", "negative", "unresolved"))
        self.assertTrue((out / "checker_outputs" / pred["checker_output"]).is_file())

    def test_unverified_runner_is_fail_closed(self):
        pred = run_frozen_checker.run_one(self.row("e" * 64), self.frozen, self.runner,
                                          self.runner_sha, self.xml, self.root)
        self.assertEqual(pred["status"], "NOT_EXECUTED_RUNNER_PROVENANCE_UNVERIFIED")
        self.assertNotIn("outcome", pred)

    def test_recording_hash_mismatch_refused(self):
        row = self.row(self.runner_sha)
        row["expected_sha256"] = "0" * 64
        pred = run_frozen_checker.run_one(row, self.frozen, self.runner, self.runner_sha, self.xml, self.root)
        self.assertEqual(pred["status"], "RECORDING_HASH_MISMATCH")

    def test_repository_frozen_inputs_match_task7b_freeze(self):
        hashes = run_frozen_checker.verify_frozen_inputs(REPO)
        self.assertEqual(hashes, run_frozen_checker.FROZEN)

    def test_agreement_table(self):
        base = dict(seed=1, condition="matched_sham", status="EXECUTED", outcome="violation", events=[])
        rows = run_frozen_checker.agreement([{**base, "set": "original"}, {**base, "set": "regenerated"}])
        self.assertTrue(rows[0]["same_outcome"] and rows[0]["same_events"])


class ScoreTests(unittest.TestCase):
    def test_confusion_coverage_and_wilson(self):
        predictions, reference = [], {}
        for seed in range(10):
            for condition, label in (("pulse_candidate", "violation_observed"),
                                     ("matched_sham", "no_violation_observed_within_validated_coverage")):
                reference[(seed, condition)] = label
                status, pred = "EXECUTED", "positive" if condition == "pulse_candidate" else "negative"
                if seed == 0:
                    status = "NOT_EXECUTED_RUNNER_PROVENANCE_UNVERIFIED"
                if seed == 1 and condition == "matched_sham":
                    pred = "positive"
                predictions.append(dict(set="regenerated", seed=seed, condition=condition,
                                        status=status, binary_prediction=pred))
        result = score_against_reference.score(predictions, reference, "regenerated")
        self.assertEqual(result["confusion"], {"TP": 9, "FP": 1, "TN": 8, "FN": 0})
        self.assertEqual(result["execution_coverage"]["numerator"], 18)
        lo, hi = result["precision"]["wilson_95"]
        self.assertAlmostEqual(lo, 0.5958, places=3)
        self.assertAlmostEqual(hi, 0.9821, places=3)

    def test_wilson_matches_reported_paper_interval(self):
        lo, hi = common.wilson_interval(7, 9)
        self.assertEqual((round(100 * lo), round(100 * hi)), (45, 94))


class ShellWrapperTests(unittest.TestCase):
    def env(self, runner, out):
        return {**os.environ, "PYTHON": sys.executable, "RUNNER": str(runner), "OUT_ROOT": str(out)}

    def test_dry_run_prints_exact_commands_for_all_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "regen"
            res = subprocess.run(["bash", str(PKG / "run_regeneration.sh")], capture_output=True, text=True,
                                 env={**self.env(Path(os.environ["M6_PRIVATE_RUNNER"]), out), "DRY_RUN": "1"})
            self.assertEqual(res.returncode, 0, res.stderr)
            lines = res.stdout.strip().splitlines()
            self.assertEqual(len(lines), 10)
            self.assertIn("--fresh-seed 20261124", lines[0])
            self.assertIn("--body-id 22", lines[0])
            self.assertFalse(out.exists())

    def test_refuses_modified_runner(self):
        with tempfile.TemporaryDirectory() as tmp:
            runner = Path(tmp) / "runner.py"
            runner.write_text("modified\n")
            res = subprocess.run(["bash", str(PKG / "run_regeneration.sh")], capture_output=True, text=True,
                                 env=self.env(runner, Path(tmp) / "regen"))
            self.assertEqual(res.returncode, 2)
            self.assertIn("runner SHA-256", res.stderr)

    def test_refuses_existing_output_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = subprocess.run(["bash", str(PKG / "run_regeneration.sh")], capture_output=True, text=True,
                                 env=self.env(Path(os.environ["M6_PRIVATE_RUNNER"]), Path(tmp)))
            self.assertEqual(res.returncode, 2)


if __name__ == "__main__":
    unittest.main()

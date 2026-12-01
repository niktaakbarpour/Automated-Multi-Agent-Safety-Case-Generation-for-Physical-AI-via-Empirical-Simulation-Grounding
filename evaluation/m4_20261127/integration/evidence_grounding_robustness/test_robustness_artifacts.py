import csv
import hashlib
import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RESULTS = HERE / "results"


class FrozenRobustnessArtifacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol = json.loads((HERE / "PROTOCOL.json").read_text())
        cls.summary = json.loads((RESULTS / "ANALYSIS_SUMMARY.json").read_text())
        with (RESULTS / "PER_CASE_RESULTS.csv").open(newline="") as stream:
            cls.cases = list(csv.DictReader(stream))
        with (RESULTS / "MUTATION_FAMILY_SUMMARY.csv").open(newline="") as stream:
            cls.families = list(csv.DictReader(stream))
        with (RESULTS / "VALIDATOR_STAGE_SUMMARY.csv").open(newline="") as stream:
            cls.stages = list(csv.DictReader(stream))

    def test_frozen_source_and_runner_hashes(self):
        manifest = json.loads((HERE / "MUTATION_MANIFEST.json").read_text())
        self.assertEqual(manifest["frozen_protocol_sha256"], hashlib.sha256((HERE / "PROTOCOL.json").read_bytes()).hexdigest())
        self.assertEqual(self.protocol["runner_sha256"], hashlib.sha256((HERE / "run_evaluation.py").read_bytes()).hexdigest())
        for rel, expected in self.protocol["parent_and_validator_sha256"].items():
            self.assertEqual(expected, hashlib.sha256((ROOT / rel).read_bytes()).hexdigest(), rel)

    def test_case_denominators_and_decisions(self):
        self.assertEqual(len(self.cases), 58)
        mutations = [r for r in self.cases if r["family_id"] != "CTRL"]
        controls = [r for r in self.cases if r["family_id"] == "CTRL"]
        self.assertEqual((len(mutations), len(controls)), (52, 6))
        self.assertTrue(all(r["intended_defect_detected"] == "True" for r in mutations))
        self.assertTrue(all(r["actual_outcome"] == "accepted" for r in controls))
        self.assertTrue(all(r["unrelated_defect_caused_rejection"] == "False" for r in self.cases))
        self.assertEqual({r["execution_id"] for r in self.cases}, {self.protocol["parents"]["execution_id"]})

    def test_family_and_stage_counts(self):
        self.assertEqual(len(self.families), 12)
        self.assertTrue(all(int(r["detected"]) == int(r["cases"]) for r in self.families))
        stage_counts = {r["stage"]: int(r["intended_defects_detected"]) for r in self.stages}
        self.assertEqual(stage_counts["drafter_request"], 2)
        self.assertEqual(stage_counts["drafter_argument"], 45)
        self.assertEqual(stage_counts["critic_rules"], 5)
        self.assertEqual(sum(stage_counts.values()), 52)

    def test_aggregate_metrics_are_clustered_descriptive_counts(self):
        self.assertEqual(self.summary["mutation_detection"], {"detected": 52, "denominator": 52, "rate": 1.0})
        self.assertEqual(self.summary["valid_control_acceptance"], {"accepted": 6, "denominator": 6, "rate": 1.0})
        self.assertEqual(self.summary["false_rejection"]["rate"], 0.0)
        self.assertEqual(self.summary["undetected_mutation"]["rate"], 0.0)
        self.assertEqual(self.summary["effective_independent_n"], 1)


if __name__ == "__main__":
    unittest.main()

import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).with_name("failure_abstention_analysis.py")
SPEC = importlib.util.spec_from_file_location("failure_abstention_analysis", MODULE_PATH)
ANALYSIS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ANALYSIS)


class FailureAbstentionTests(unittest.TestCase):
    def test_frozen_join_and_counts(self):
        result = ANALYSIS.build()
        same = result["cohorts"]["same_task_reserved"]
        cross = result["cohorts"]["cross_task_same_scene"]
        self.assertEqual((same["executions"], same["applicable_units"], same["determinate_decisions"], same["abstentions"]), (10, 20, 20, 0))
        self.assertEqual((cross["executions"], cross["applicable_units"], cross["determinate_decisions"], cross["abstentions"]), (50, 100, 0, 100))
        self.assertEqual(cross["abstention_rate"], 1.0)
        self.assertEqual(result["exclusions"]["cross_scene_mapping_gate_rejected_executions"], 38)

    def test_artifact_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "results"
            ANALYSIS.write(out)
            self.assertTrue((out / "SUMMARY.json").is_file())
            self.assertTrue((out / "TABLE.csv").is_file())
            self.assertTrue((out / "TABLE.tex").is_file())


if __name__ == "__main__":
    unittest.main()

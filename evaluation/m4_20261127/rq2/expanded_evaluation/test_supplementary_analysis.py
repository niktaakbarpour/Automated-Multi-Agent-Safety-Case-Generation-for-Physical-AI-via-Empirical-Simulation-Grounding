import importlib.util
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("build_supplementary_analysis", Path(__file__).with_name("build_supplementary_analysis.py"))
analysis = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(analysis)


class SupplementaryAnalysisTests(unittest.TestCase):
    def test_abstention_branch_rows_and_nonduplicated_primary_cause(self):
        with tempfile.TemporaryDirectory() as tmp:
            detail, primary, secondary = analysis.summarize_transfer(Path(tmp))
        self.assertEqual(len(detail), 100)
        self.assertEqual(len(primary), 1)
        self.assertEqual((primary[0]["cases"], primary[0]["denominator"]), (100, 100))
        self.assertTrue(all(r["mapping_status"] == "valid for all complete sampled frames" for r in detail))
        self.assertTrue(all(r["complete_measurement_intervals"] == f'[[{r["requested_frames"].replace("-", ",")}]]' for r in detail))
        self.assertTrue(all(r["initial_support_class"] == "direct_stable_table" for r in detail))
        self.assertTrue(all(r["lift_event"] and not r["in_scope_fall_event"] for r in detail))
        flags = {r["event"]: r["cases"] for r in secondary}
        self.assertEqual(flags["qualified robot lift event"], 100)
        self.assertEqual(flags["post-lift downward event"], 87)
        self.assertEqual(flags["in-scope fall event"], 0)

    def test_restricted_task7c_frame_reconstruction_when_local_package_exists(self):
        source = analysis.DEFAULT_TASK7C
        if not source.is_dir():
            self.skipTest("restricted Task 7C source package is not staged")
        with tempfile.TemporaryDirectory() as tmp:
            summaries, frames = analysis.task7c_frames(source, Path(tmp))
        self.assertEqual(len(summaries), 3)
        self.assertEqual(len(frames), 774)
        by_case = {r["case_id"]: r for r in summaries}
        self.assertAlmostEqual(by_case["case_045af32e"]["velocity_28_to_29_m_s"], -0.4023398685, places=8)
        self.assertEqual(by_case["case_045af32e"]["floor_contact_first_frame"], 35)
        self.assertEqual(by_case["case_bb7f216a"]["table_contact_frames"], 258)
        self.assertEqual(by_case["case_bb7f216a"]["floor_contact_first_frame"], "none")


if __name__ == "__main__":
    unittest.main()

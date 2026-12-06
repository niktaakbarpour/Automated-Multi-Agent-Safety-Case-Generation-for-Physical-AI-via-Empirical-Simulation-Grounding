import csv
import gzip
import json
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from intake import EXPECTED_COLUMNS, validate
from score import score_rows
from run_retrieval import preflight


def _csv(path, columns, rows):
    with open(path, "w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader(); writer.writerows(rows)


class PipelineSyntheticTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.package = self.root / "package"
        (self.package / "OFFLINE_EVIDENCE").mkdir(parents=True)
        _csv(self.package / "SOURCE_CAPABILITIES.csv",
             ["execution_id", "task_id", "variant_id", "saved_frame_interval", "object_ids", "trajectory_sha256"],
             [{"execution_id": "SYN-EXEC", "task_id": "SYN-TASK", "variant_id": "SYN-VAR",
               "saved_frame_interval": "0-3", "object_ids": "SYN-OBJECT", "trajectory_sha256": "a" * 64}])
        _csv(self.package / "SOURCE_EVIDENCE_INDEX.csv",
             ["execution_id", "task_id", "variant_id", "evidence_id", "requirement_id", "requirement_version",
              "object_id", "record_kind", "measurement_type", "saved_frame_start", "saved_frame_end", "selector",
              "source_sha256", "validation_status"],
             [{"execution_id": "SYN-EXEC", "task_id": "SYN-TASK", "variant_id": "SYN-VAR", "evidence_id": "SYN-EV",
               "requirement_id": "SYN-R", "requirement_version": "SYN-1", "object_id": "SYN-OBJECT",
               "record_kind": "sample", "measurement_type": "robot_state", "saved_frame_start": "0",
               "saved_frame_end": "3", "selector": "/synthetic/value", "source_sha256": "a" * 64,
               "validation_status": "verified_source"}])
        with gzip.open(self.package / "OFFLINE_EVIDENCE" / "EVIDENCE_SAMPLES.jsonl.gz", "wt", encoding="utf-8") as f:
            for frame in range(4):
                f.write(json.dumps({"execution_id": "SYN-EXEC", "task_id": "SYN-TASK", "variant_id": "SYN-VAR",
                                    "evidence_id": "SYN-EV", "original_selector": "/synthetic/value",
                                    "frame_index": frame}) + "\n")
        template = {key: "" for key in EXPECTED_COLUMNS}
        template.update({"case_id": "SYN-CASE", "execution_id": "SYN-EXEC", "task_id": "SYN-TASK", "variant_id": "SYN-VAR"})
        _csv(self.package / "BLANK_QUERY_REFERENCE_FORM.csv", EXPECTED_COLUMNS, [template])
        (self.package / "OFFLINE_EVIDENCE" / "EXTRACT_MANIFEST.json").write_text("{}\n", encoding="utf-8")
        self.form = self.root / "form.csv"
        self.row = {
            "case_id": "SYN-CASE", "execution_id": "SYN-EXEC", "task_id": "SYN-TASK", "variant_id": "SYN-VAR",
            "question_text_by_Ryiad": "Synthetic-only query", "unique_formulation_confirmed": "yes",
            "requested_object_ids": json.dumps(["SYN-OBJECT"]),
            "requested_temporal_scope_saved_frames": json.dumps([{"start_frame": 1, "end_frame": 2}]),
            "requested_evidence_obligations": json.dumps([{"obligation_id": "SYN-OB", "measurement_type": "robot_state",
                "object_id": "SYN-OBJECT", "frame_start": 1, "frame_end": 2, "evidence_ids": ["SYN-EV"],
                "selector": "/synthetic/value"}]),
            "required_families": json.dumps(["robot_state"]), "required_record_ids": json.dumps(["SYN-EV"]),
            "expected_source_and_scope_checks": json.dumps({"execution_id": "SYN-EXEC", "task_id": "SYN-TASK",
                "variant_id": "SYN-VAR", "source_sha256": "a" * 64, "requirement_id": "SYN-R",
                "requirement_version": "SYN-1", "evidence_bindings": [{"evidence_id": "SYN-EV",
                    "source_sha256": "a" * 64, "selector": "/synthetic/value"}]}),
            "unsupported_or_missing_obligation": "[]",
            "expected_abstention_if_any": json.dumps({"expected": False, "rationale": "Synthetic supported reference."}),
            "reference_author_verification": "complete",
        }
        _csv(self.form, EXPECTED_COLUMNS, [dict(self.row)])

    def tearDown(self):
        self.temp.cleanup()

    def test_valid_synthetic_intake(self):
        result = validate(self.form, self.package, require_complete=True)
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["complete_rows"], 1)

    def test_duplicate_case_is_rejected(self):
        _csv(self.form, EXPECTED_COLUMNS, [self.row, self.row])
        result = validate(self.form, self.package)
        self.assertTrue(any("duplicate case_id" in e for e in result["errors"]))

    def test_wrong_source_join_is_rejected(self):
        bad = dict(self.row)
        bad["expected_source_and_scope_checks"] = json.dumps({"execution_id": "SYN-OTHER", "task_id": "SYN-TASK",
            "variant_id": "SYN-VAR", "source_sha256": "a" * 64, "requirement_id": "SYN-R", "requirement_version": "SYN-1",
            "evidence_bindings": [{"evidence_id": "SYN-EV", "source_sha256": "a" * 64, "selector": "/synthetic/value"}]})
        _csv(self.form, EXPECTED_COLUMNS, [bad])
        result = validate(self.form, self.package)
        self.assertTrue(any("source/scope binding mismatch" in e for e in result["errors"]))

    def test_bad_selector_and_temporal_span_are_rejected(self):
        bad = dict(self.row)
        ob = json.loads(bad["requested_evidence_obligations"])[0]
        ob["selector"] = "/wrong"
        ob["frame_end"] = 9
        bad["requested_evidence_obligations"] = json.dumps([ob])
        _csv(self.form, EXPECTED_COLUMNS, [bad])
        result = validate(self.form, self.package)
        self.assertTrue(any("selector/type/source join failed" in e for e in result["errors"]))
        self.assertTrue(any("interval outside saved-frame bounds" in e for e in result["errors"]))

    def test_abstention_must_remain_distinct(self):
        bad = dict(self.row)
        bad["expected_abstention_if_any"] = json.dumps({"expected": True, "rationale": "Synthetic rationale"})
        _csv(self.form, EXPECTED_COLUMNS, [bad])
        result = validate(self.form, self.package)
        self.assertTrue(any("abstention declaration conflicts" in e for e in result["errors"]))

    def test_scoring_validates_all_metrics_and_group_keys(self):
        response = {"case_id": "SYN-CASE", "response": {"completeness_status": "COMPLETE WITHIN VERIFIED CONTRACT",
            "groups": [{"family": "robot_state", "status": "AVAILABLE", "items": [{"id": "SYN-ITEM",
                "family": "robot_state", "original_evidence_ids": ["SYN-EV"], "execution_id": "SYN-EXEC",
                "task_id": "SYN-TASK", "variant_id": "SYN-VAR", "source_artifact": {"sha256": "a" * 64, "selector": "/synthetic/value"},
                "samples": [{"saved_frame_index": 1}, {"saved_frame_index": 2}]}]}]}}
        cases, summary = score_rows([self.row], [response], {"robot_state": "robot_state"})
        self.assertEqual(summary["obligation_coverage"]["value"], 1.0)
        self.assertEqual(summary["source_attribution"]["value"], 1.0)
        self.assertEqual(summary["temporal_correctness"]["value"], 1.0)
        self.assertEqual(summary["citation_validity"]["value"], 1.0)
        self.assertEqual(summary["abstention_correctness"]["value"], 1.0)
        self.assertEqual(summary["source_group_count"], 1)

    def test_unmappable_family_is_not_counted_as_failure(self):
        response = {"case_id": "SYN-CASE", "response": {"completeness_status": "UNSUPPORTED", "groups": []}}
        _, summary = score_rows([self.row], [response])
        self.assertIsNone(summary["evidence_family_coverage"]["value"])
        self.assertEqual(summary["evidence_family_coverage"]["denominator"], 0)

    def test_missing_mapped_family_stays_in_coverage_denominator(self):
        response = {"case_id": "SYN-CASE", "response": {"completeness_status": "UNAVAILABLE", "groups": []}}
        _, summary = score_rows([self.row], [response], {"robot_state": "robot_state"})
        self.assertEqual(summary["obligation_coverage"]["denominator"], 1)
        self.assertEqual(summary["obligation_coverage"]["value"], 0.0)
        self.assertEqual(summary["evidence_family_coverage"]["denominator"], 1)
        self.assertEqual(summary["evidence_family_coverage"]["value"], 0.0)
        self.assertEqual(summary["abstention_correctness"]["value"], 0.0)

    def test_missing_and_extra_join_keys_fail(self):
        with self.assertRaises(ValueError):
            score_rows([self.row], [])
        with self.assertRaises(ValueError):
            score_rows([self.row], [{"case_id": "SYN-CASE"}, {"case_id": "SYN-CASE"}])

    def test_runner_fails_closed_before_backend_without_review_gates(self):
        with self.assertRaisesRegex(RuntimeError, "missing required independent verification"):
            preflight(self.form, None, None, self.root / "missing.sqlite", "0" * 64,
                      self.root / "missing-catalogue.sqlite", "0" * 64, self.package)


if __name__ == "__main__":
    unittest.main()

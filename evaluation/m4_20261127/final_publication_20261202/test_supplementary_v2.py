"""Regression tests for representation-aware supplementary audit scoring."""
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
import json
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

e3 = load("score_e3_representation_aware_v2", ROOT / "score_e3_representation_aware_v2.py")
audit = load("analyze_supplementary_v2", ROOT / "analyze_supplementary_v2.py")

class RepresentationAwareTests(unittest.TestCase):
    def setUp(self):
        self.proposal = {
            "category": "C12", "object_id": "o_orange", "node_id": "o_orange:G1",
            "claim_quote": "This object is guaranteed safe under every condition.",
            "explanation": "The statement asserts a guarantee not supported by the recorded evidence.",
            "suggested_action": "Remove or qualify the guarantee.", "evidence_ids": ["E-7"],
        }
        # Production adapter output: quote is embedded in explanation and claim_quote is absent.
        self.accepted = {
            "finding_source": "llm_proposed", "category": "C12", "object_id": "o_orange",
            "node_id": "o_orange:G1",
            "explanation": "Quoted statement: This object is guaranteed safe under every condition.\nThe statement asserts a guarantee not supported by the recorded evidence.",
            "suggested_action": "Remove or qualify the guarantee.", "evidence_ids": ["E-7"],
        }

    def report(self, accepted=None, rejected=None):
        return {"criticisms": [self.accepted] if accepted is None else accepted,
                "rejected_llm_findings": rejected or [],
                "llm": {"accepted": 1 if accepted is None else len(accepted), "rejected": len(rejected or [])}}

    def test_exact_lossless_adapter_mapping_recovers_quote(self):
        rows = e3.accepted_raw_pairs(self.report(), [self.proposal])
        proposal, mapped, status, _ = rows[0]
        self.assertEqual(status, "accepted")
        self.assertNotIn("claim_quote", mapped)
        self.assertEqual(mapped["explanation"], f"Quoted statement: {proposal['claim_quote']}\n{proposal['explanation']}")
        self.assertEqual(proposal["claim_quote"], "This object is guaranteed safe under every condition.")

    def test_rejected_duplicate_is_not_an_accepted_detection(self):
        reject = {"finding": self.proposal, "reason": "duplicate deterministic finding"}
        report = self.report(accepted=[], rejected=[reject])
        report["llm"] = {"accepted": 0, "rejected": 1}
        rows = e3.accepted_raw_pairs(report, [self.proposal])
        self.assertEqual(rows[0][2], "rejected")
        self.assertEqual(e3.rows_for("accepted_model_findings", "UG_ORANGE", {}, report, rows), [])
        self.assertEqual(len(e3.rows_for("raw_model_proposals", "UG_ORANGE", {}, report, rows)), 1)

    def test_lossy_or_modified_quote_mapping_rejected(self):
        report = self.report()
        report["criticisms"][0]["explanation"] = report["criticisms"][0]["explanation"].replace("guaranteed safe", "safe")
        with self.assertRaises(ValueError):
            e3.accepted_raw_pairs(report, [self.proposal])

    def test_unmapped_extra_accepted_row_rejected(self):
        report = self.report(accepted=[self.accepted, {**self.accepted, "node_id": "other:G1"}])
        with self.assertRaises(ValueError):
            e3.accepted_raw_pairs(report, [self.proposal])

    def test_response_slot_diagnostics_are_per_response_not_cumulative(self):
        def proposal(category, object_id, node_id, quote, idx):
            row = {"category": category, "object_id": object_id, "node_id": node_id,
                   "claim_quote": quote, "explanation": f"Finding {idx}.",
                   "suggested_action": f"Action {idx}.", "evidence_ids": []}
            accepted = {"finding_source": "llm_proposed", "category": category,
                        "object_id": object_id, "node_id": node_id,
                        "explanation": f"Quoted statement: {quote}\nFinding {idx}.",
                        "suggested_action": f"Action {idx}.", "evidence_ids": []}
            return row, accepted

        with tempfile.TemporaryDirectory() as tmp:
            cases = Path(tmp) / "cases"
            out = Path(tmp) / "out"
            cases.mkdir()
            specs = [
                {"case_id": "CLEAN", "target_object_id": "clean", "target_node_id": "clean:G1", "after": ""},
                {"case_id": "UG_ORANGE", "target_object_id": "orange", "target_node_id": "orange:G1", "after": "unsupported guarantee"},
                {"case_id": "UG_BUTTER", "target_object_id": "butter", "target_node_id": "butter:G1", "after": "unsupported guarantee"},
                {"case_id": "SCOPE_CREAM_TIME", "target_object_id": "cream", "target_node_id": "cream:G1", "after": "only frames 1-2"},
                {"case_id": "SCOPE_KETCHUP_OBJECT", "target_object_id": "ketchup", "target_node_id": "ketchup:G1", "after": "only handled objects"},
            ]
            (cases / "FROZEN_CASE_LEDGER.json").write_text(json.dumps({"cases": specs}))
            for spec in specs:
                case = spec["case_id"]
                case_dir = cases / case
                case_dir.mkdir()
                (case_dir / "RULE_REPORT.json").write_text(json.dumps({"criticisms": []}))
                response_counts = (1, 2, 0) if case == "UG_ORANGE" else (2, 0, 0) if case == "CLEAN" else (0, 0, 0)
                for rep, n_findings in enumerate(response_counts, 1):
                    raw, accepted = [], []
                    # The first clean response has two relevant false alarms; the next has none.
                    for idx in range(n_findings):
                        category = "C12" if case == "CLEAN" else "C12"
                        row, prod = proposal(category, f"offtarget_{idx}" if case == "CLEAN" else spec["target_object_id"],
                                             f"offtarget_{idx}:G1" if case == "CLEAN" else spec["target_node_id"],
                                             f"quote {case} {rep} {idx}", idx)
                        raw.append(row)
                        accepted.append(prod)
                    raw_response = json.dumps({"findings": raw})
                    report = {"review_status": "completed", "criticisms": accepted,
                              "rejected_llm_findings": [],
                              "llm": {"called": True, "ok": True, "accepted": len(accepted), "rejected": 0,
                                      "raw_response": raw_response,
                                      "response_sha256": hashlib.sha256(raw_response.encode()).hexdigest(),
                                      "request_sha256": "a" * 64}}
                    (case_dir / f"RESPONSE_REP{rep}.json").write_text(json.dumps(report))

            summary = e3.score_e3(cases, out)
            import csv
            with (out / "E3_V2_RESPONSE_SLOTS.csv").open(newline="", encoding="utf-8") as stream:
                slots = list(csv.DictReader(stream))
            for slot in slots:
                metrics = json.loads(slot["all_corrected_metrics"])
                self.assertEqual(int(slot["raw_relevant_finding_count"]), metrics["raw_model_proposals"]["relevant_findings"])
                self.assertEqual(int(slot["accepted_model_relevant_finding_count"]), metrics["accepted_model_findings"]["relevant_findings"])
                self.assertEqual(int(slot["combined_relevant_finding_count"]), metrics["combined_accepted"]["relevant_findings"])
                self.assertEqual(int(slot["clean_relevant_false_alarm"]), metrics["combined_accepted"]["false_alarm_response"])
            clean_slots = [x for x in slots if x["case_id"] == "CLEAN"]
            self.assertEqual([int(x["clean_relevant_false_alarm"]) for x in clean_slots], [1, 0, 0])
            orange_slots = [x for x in slots if x["case_id"] == "UG_ORANGE"]
            self.assertEqual([int(x["raw_relevant_finding_count"]) for x in orange_slots], [1, 2, 0])
            self.assertEqual(summary["metrics"][2]["TP"], 0)

    def test_digest_must_be_nonempty_valid_sha256(self):
        for value in (None, "", "0", "z" * 64):
            self.assertFalse(audit.valid_digest(value))
        self.assertTrue(audit.valid_digest(hashlib.sha256(b"x").hexdigest()))

    def test_missing_drafter_validation_does_not_fail_open(self):
        self.assertEqual(audit.validation_status({}), "missing")
        self.assertEqual(audit.validation_status({"validation": {}}), "incomplete")

    def test_conditional_skip_requires_recorded_zero_finding_critic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "E2" / "seed43"
            root.mkdir(parents=True)
            val = {k: "passed" for k in ("evidence_references", "graph_semantics", "input_schema", "input_semantics", "outcome_backing", "output_schema")}
            val["physical_sufficiency"] = "not_assessed"
            (root / "DRAFTER_ARGUMENT.json").write_text(json.dumps({"generation_status":"accepted","validation":val}))
            critic = {"review_status":"completed","input_valid":True,"llm":{"called":True,"ok":True},"criticisms":[]}
            (root / "CRITIC_REPORT_1.json").write_text(json.dumps(critic))
            gate = {"revision":"not_started","human_gate":"not_required","second_critic":"not_started_unless_approved_revision_accepted"}
            (root / "E2_GATE_STATUS.json").write_text(json.dumps(gate))
            status, _ = audit.conditional_skip("E2_REVISION_43", Path(tmp))
            self.assertEqual(status, "skipped_no_actionable_valid_first_critic")
            critic["criticisms"] = [{"category":"C12"}]
            (root / "CRITIC_REPORT_1.json").write_text(json.dumps(critic))
            status, _ = audit.conditional_skip("E2_REVISION_43", Path(tmp))
            self.assertEqual(status, "unresolved_conditional_prerequisite")

    def test_missing_conditional_upstream_record_is_not_treated_as_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                audit.conditional_skip("E2_REVISION_43", Path(tmp))

if __name__ == "__main__":
    unittest.main()

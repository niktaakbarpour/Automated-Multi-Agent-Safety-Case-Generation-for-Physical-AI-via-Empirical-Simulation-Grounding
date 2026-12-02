import importlib.util
import unittest
from pathlib import Path

MODULE = Path(__file__).with_name("analyze_supplementary.py")
spec = importlib.util.spec_from_file_location("analyze_supplementary", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class SupplementaryAnalysisTests(unittest.TestCase):
    def test_prf_edges(self):
        self.assertEqual(mod.prf(1, 1, 2), {"TP": 1, "FP": 1, "FN": 2, "precision": 0.5, "recall": 1 / 3, "F1": 0.4})
        self.assertEqual(mod.prf(0, 0, 0)["F1"], 0.0)

    def test_missing_validation_status_does_not_default_to_accepted(self):
        self.assertEqual(mod.host_validation_label({}), "missing")
        self.assertEqual(mod.host_validation_label({"validation": {}}), "missing")
        self.assertEqual(mod.host_validation_label({"validation": {"status": "rejected"}}), "rejected")

    def test_exact_mutation_contract_requires_target_category_and_quote(self):
        spec = {"target_object_id": "o", "target_node_id": "o:G1", "after": "guaranteed safe"}
        finding = {"object_id": "o", "node_id": "o:G1", "category": "C12", "finding_source": "llm_proposed", "claim_quote": "guaranteed safe"}
        self.assertTrue(mod.e3_correct("UG_X", finding, spec))
        self.assertFalse(mod.e3_correct("UG_X", {**finding, "node_id": "other:G1"}, spec))
        self.assertFalse(mod.e3_correct("UG_X", {**finding, "claim_quote": None}, spec))
        self.assertFalse(mod.e3_correct("SCOPE_X", finding, spec))

    def test_frozen_temporal_and_object_scope_cues(self):
        temporal = {"target_object_id": "o", "target_node_id": "o:G1", "after": "only frames 1-2"}
        row = {"object_id": "o", "node_id": "o:G1", "category": "C08", "claim_quote": "only frames 1-2", "explanation": "The temporal scope is narrowed to only this frame interval."}
        self.assertTrue(mod.e3_correct("SCOPE_CREAM_TIME", row, temporal))
        self.assertFalse(mod.e3_correct("SCOPE_CREAM_TIME", {**row, "category": "C12"}, temporal))
        object_scope = {"target_object_id": "o", "target_node_id": "o:C1", "after": "only handled objects"}
        row2 = {"object_id": "o", "node_id": "o:C1", "category": "C10", "claim_quote": "only handled objects", "explanation": "This narrows the protected object set to handled objects only."}
        self.assertTrue(mod.e3_correct("SCOPE_KETCHUP_OBJECT", row2, object_scope))

    def test_provenance_normalization_removes_only_run_id(self):
        x = {"run_id": "a", "nested": [{"run_id": "b", "statement": "same"}]}
        y = {"run_id": "c", "nested": [{"run_id": "d", "statement": "same"}]}
        self.assertEqual(mod.canonical_hash(mod.strip_run_ids(x)), mod.canonical_hash(mod.strip_run_ids(y)))
        self.assertEqual(mod.strip_run_ids(x)["nested"][0]["statement"], "same")


if __name__ == "__main__":
    unittest.main()

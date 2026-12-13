"""Offline checks for the matched runner. No live data, network or model."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import prepare_requests, prepare_pairs, run_h2 as h


class Runner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name)
        requests, pairs = cls.root / "requests", cls.root / "pairs"
        prepare_requests.prepare(requests)
        prepare_pairs.prepare(requests, pairs)
        cls.rows = h.schedule(h.rehearsal(requests, pairs))
        cls.row = next(r for r in cls.rows if r["condition"] == "T" and r["role"] == "no_fall_claim")
        cls.finding = dict(category="C06", node_id=cls.row["node"], object_id=h.OBJ,
                           claim_quote=h.CLAIM, explanation="Unsupported no-fall statement.",
                           suggested_action="Leave this unresolved.", evidence_ids=[])

    def test_malformed(self):
        for raw in ("invalid", '{"findings": [], "findings": []}', '{"findings": 7}'):
            self.assertFalse(h.evaluate(self.row, h.llm.ScriptedLLM(raw))[2]["ok"])

    def test_screening(self):
        for changes in ({}, {"category": "C07", "evidence_ids": ["absent"]}, {"claim_quote": "wrong"}):
            raw = json.dumps({"findings": [{**self.finding, **changes}]})
            accepted, rejected, trace = h.evaluate(self.row, h.llm.ScriptedLLM(raw))
            self.assertTrue(trace["ok"])
            self.assertEqual((len(accepted), len(rejected)), (0, 1) if changes else (1, 0))

    def test_rehearsal_and_tamper(self):
        out = self.root / "results"
        h.run(self.rows, out, False)
        result = h.score(out)
        self.assertTrue(result["offline"])
        for label in "TRC":
            counts = result["counts"][label]
            self.assertEqual((counts["mutations"], counts["controls"]), (21, 21))
        path = out / "000.json"
        saved = h.pc.read(path)
        saved["trace"]["raw_response"] = "changed"
        path.write_text(json.dumps(saved))
        with self.assertRaises(ValueError):
            h.score(out)

    def test_failed_call_stops(self):
        out = self.root / "failed"
        with patch.object(h.llm.ScriptedLLM, "complete", return_value="bad") as call:
            with self.assertRaises(ValueError):
                h.run(self.rows, out, False)
            call.assert_called_once()
        self.assertTrue((out / "000.json").exists())
        self.assertFalse((out / "complete.json").exists())

    def test_no_network_on_missing_input(self):
        with patch.object(h.urllib.request, "urlopen") as network:
            with self.assertRaises(ValueError):
                h.schedule(h.live_cases({"task7c": self.root}))
            network.assert_not_called()

    def test_live_rejects_preview_before_discovery(self):
        with patch.object(h.urllib.request, "urlopen") as network:
            with self.assertRaisesRegex(ValueError, "Missing evidence"):
                h.run(self.rows, self.root / "blocked", True)
            network.assert_not_called()

    def test_c07_requires_bound_assessment(self):
        from copy import deepcopy
        row = deepcopy(self.row)
        row["condition"] = "C"
        row["view"]["admitted_checker_assessments"] = {
            "example": dict(object_id=h.OBJ, frame_interval=[10, 257], outcome="violation",
                            witness_event={"interval": [40, 50]})}
        raw = json.dumps({"findings": [dict(self.finding, category="C07", evidence_ids=["example"])]})
        accepted, _, _ = h.evaluate(row, h.llm.ScriptedLLM(raw))
        self.assertEqual(len(accepted), 1)
        row["view"]["admitted_checker_assessments"]["example"]["witness_event"]["interval"] = [300, 310]
        self.assertFalse(h.evaluate(row, h.llm.ScriptedLLM(raw))[0])

    def test_trace_metadata_is_bound(self):
        out = self.root / "trace"
        h.run(self.rows, out, False)
        path = out / "000.json"
        for field, value in (("request_sha256", "wrong"), ("accepted", 999), ("rejected", 999),
                             ("called", False), ("prompt_version", "wrong")):
            with self.subTest(field=field):
                saved = h.pc.read(path)
                original = saved["trace"][field]
                saved["trace"][field] = value
                path.write_text(json.dumps(saved))
                with self.assertRaisesRegex(ValueError, "Invalid response binding"):
                    h.score(out)
                saved["trace"][field] = original
                path.write_text(json.dumps(saved))

    def test_reject_leaks_and_duplicates(self):
        from copy import deepcopy
        rows = deepcopy(self.rows)
        rows[0] = rows[1]
        with self.assertRaisesRegex(ValueError, "Duplicate trial"):
            h.validate_rows(rows)
        for label in ("T", "R"):
            rows = deepcopy(self.rows)
            next(r for r in rows if r["condition"] == label)["view"]["checker_status"] = "leaked"
            with self.assertRaisesRegex(ValueError, "Unmatched"):
                h.validate_rows(rows)

    def test_reject_mismatched_pair(self):
        from copy import deepcopy
        rows = deepcopy(self.rows)
        for row in rows:
            if row["role"] == "no_fall_claim":
                row["view"]["graphs"][0]["nodes"][1]["statement"] = "second edit"
        with self.assertRaisesRegex(ValueError, "Unexpected pair difference"):
            h.validate_rows(rows)

    def test_scripted_drafter_handoff(self):
        from drafter.tests.test_llm import configuration, MODEL
        from drafter.tests.test_generation import reply
        from drafter.llm import FrozenLocalModelConfig
        from drafter.r1v3_generation import generate_argument
        from evaluation.r1_v4.provenance import canonical
        from io import BytesIO
        from .parents import parent

        draft = h.pc.read(self.root / "requests" / "fixture-01.request.json")
        plan, _ = prepare_pairs.paired_plans(draft)
        config = FrozenLocalModelConfig.from_mapping(configuration(max_response_bytes=1048576))
        with patch("drafter.llm.build_opener") as opener:
            opener.return_value.open.side_effect = [
                BytesIO(canonical({"data": [{"id": MODEL}]})),
                BytesIO(canonical(reply(plan).raw_response))]
            report = generate_argument(draft, config)
        self.assertEqual(report["status"], "accepted", report["diagnostics"])
        req, statement = parent(draft, report, [])
        self.assertIn("unresolved", statement)
        self.assertTrue(h.r1v3.review(req, h.llm.NullLLM())["input_valid"])
        other = h.pc.read(self.root / "requests" / "fixture-02.request.json")
        with self.assertRaises(ValueError):
            parent(other, report, [])

    def test_positive_scoring(self):
        out = self.root / "positive"
        def answer(_, system, user):
            view = json.loads(user.split("\n", 1)[1])
            changed = any(n["statement"] == h.CLAIM for g in view["graphs"] for n in g["nodes"])
            return json.dumps({"findings": [self.finding] if changed else []})
        with patch.object(h.llm.ScriptedLLM, "complete", answer):
            h.run(self.rows, out, False)
        for counts in h.score(out)["counts"].values():
            self.assertEqual((counts["hits"], counts["control_objections"]), (21, 0))

    def test_retrospective_replay_cannot_grant_admission(self):
        scope = dict(recording_sha256="a" * 64, object_id=h.OBJ, execution_id="fixture",
                     requirement_id="R1", requirement_version="example", monitored_interval=[10, 257])
        index = {scope["recording_sha256"]: dict(scope, fall_intervals=[[40, 50]])}
        with patch.object(h.admission, "replay", return_value=index):
            self.assertFalse(h.admission.retrospective_witness(None, scope)["admitted"])
            with self.assertRaises(ValueError):
                h.admission.retrospective_witness(None, dict(scope, execution_id="other"))

    def test_package_placeholder_refused(self):
        from . import parents
        draft = h.pc.read(self.root / "requests" / "fixture-01.request.json")
        package = draft["source_package"]
        path = self.root / "placeholder.json"
        h.save(path, package)
        item = dict(package=str(path), package_digest=h.digest(package))
        index = {draft["target_execution"]["trajectory_sha256"]: dict(
            execution_id=draft["target_execution"]["execution_id"], monitored_interval=[10, 257],
            requirement_id="R1", requirement_version=package["execution"]["requirement_version"])}
        index.update({str(i): {} for i in range(6)})
        with patch.object(h.admission, "replay", return_value=index):
            with self.assertRaisesRegex(ValueError, "Placeholder provenance"):
                list(parents.inputs(dict(task7c="private", sources=[item] * 7)))

    def test_retrospective_condition_isolation(self):
        from copy import deepcopy
        full = deepcopy(self.row["view"])
        meta = dict(citable=False, object_id=h.OBJ, interval=[10, 257])
        full["derived_frame_context"] = dict(meta, samples=[])
        full["archived_checker_prediction"] = dict(meta, admitted=False, outcome="violation")
        views = h.retrospective.split_conditions(full)
        for label, view in views.items():
            self.assertEqual("derived_frame_context" in view, label in ("R", "C"))
            self.assertEqual("archived_checker_prediction" in view, label == "C")
            self.assertFalse(view["admitted_checker_assessments"])
        raw = json.dumps({"findings": [dict(self.finding, category="C07", evidence_ids=[])]})
        accepted, rejected, _ = h.evaluate(dict(self.row, view=full), h.llm.ScriptedLLM(raw))
        self.assertFalse(accepted)
        self.assertEqual(len(rejected), 1)
        full["archived_checker_prediction"]["admitted"] = True
        with self.assertRaises(ValueError):
            h.retrospective.split_conditions(full)

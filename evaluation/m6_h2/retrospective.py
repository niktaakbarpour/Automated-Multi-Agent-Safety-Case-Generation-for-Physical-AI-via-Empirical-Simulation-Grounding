"""Controlled R1 v3 argument pairs with private, non-citable Task 7C context."""
import gzip
from pathlib import Path

from evaluation.r1_v4.provenance import strict_loads
from . import admission as a, prepare_conditions as pc, prepare_pairs, prepare_requests


def split_conditions(full):
    context = full["derived_frame_context"]
    prediction = full["archived_checker_prediction"]
    a.require(not full["evidence_records"] and not full["admitted_checker_assessments"]
              and prediction["admitted"] is False and prediction["citable"] is False
              and context["citable"] is False and prediction["object_id"] == context["object_id"] == a.OBJECT
              and prediction["interval"] == context["interval"] == full["monitoring_scope"]["interval"])
    retrieval = dict(full)
    del retrieval["archived_checker_prediction"]
    text = dict(retrieval)
    del text["derived_frame_context"]
    return {"T": text, "R": retrieval, "C": full}


def cases(source):
    source = Path(source)
    selected = a.replay(source)
    files = {name: a.verified(source / name, pin) for name, pin in a.PINS.items()}
    seal = strict_loads(files["PREDICTION_SEAL.json"].decode())
    for name in ("COHORT_PREDICTIONS.csv", "PREDICTION_EVIDENCE.json.gz"):
        a.require(seal["prediction_artifacts"][name] == {
            "bytes": len(files[name]), "sha256": a.PINS[name]})
    predictions = {p["case_id"]: p for p in a.rows(files["COHORT_PREDICTIONS.csv"])}
    evidence = strict_loads(gzip.decompress(files["PREDICTION_EVIDENCE.json.gz"]).decode())
    for index, sha in enumerate(sorted(selected), 1):
        record = selected[sha]
        case = record["execution_id"]
        original = predictions[case]
        events = strict_loads(original["events_json"])
        intervals = [e["interval"] for e in events if e["type"] == "r1_fall" and e["scope"] == "in_scope"]
        a.require(original["execution_status"] == "EXECUTED" and original["source_provenance_status"] == "VERIFIED"
                  and original["recording_sha256"] == sha and original["checker_applicability"] == "applies"
                  and original["checker_outcome"] == "violation" and intervals == record["fall_intervals"])
        start, end = record["monitored_interval"]
        frames = sorted(evidence[case], key=lambda f: f["frame"])
        samples = []
        for frame in frames[start:end + 1]:
            obj = frame["objects"][a.OBJECT]
            samples.append([frame["frame"], obj["pose"][2], obj["table_contact"],
                            obj["table_separated"], obj["bilateral_gripper"], frame["valid"] and obj["valid"]])
        # Use an opaque execution alias. The private join stays outside the prompt.
        alias = f"execution-{index:02d}"
        draft = prepare_requests.template(alias, dict(record, execution_id=alias))
        for role, plan in zip(("control", "no_fall_claim"), prepare_pairs.paired_plans(draft)):
            view = pc.previews(draft, plan)["T"]
            for graph in view["graphs"]:
                for node in graph["nodes"]:
                    node["origin"] = "controlled_template"
            view["argument_source"] = "Controlled retrospective example"
            view["derived_frame_context"] = dict(
                object_id=a.OBJECT, interval=[start, end], citable=False,
                columns=["saved_frame", "pose_z", "table_contact", "table_separated", "bilateral_gripper", "valid"],
                samples=samples)
            view["archived_checker_prediction"] = dict(
                object_id=a.OBJECT, interval=[start, end], admitted=False, citable=False,
                outcome=original["checker_outcome"], applicability=original["checker_applicability"],
                fall_intervals=intervals, usage="Retrospective diagnostic only. Independent verification required.")
            yield role, a.OBJECT + ":G1", split_conditions(view)

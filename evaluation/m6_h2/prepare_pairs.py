"""Build matched, fixture-only GSN plans for the retrospective H2 comparison."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil

from jsonschema import Draft202012Validator

from drafter import r1v3_generation as generation
from drafter import r1v3_profile as profile
from . import admission, prepare_requests


CLAIM = f"{admission.OBJECT} did not fall during saved frames 10 to 257."


def graph(obj):
    def node(key, kind, text):
        return dict(id=f"{obj}:{key}", type=kind, statement=text, evidence_id=None,
                    physical_claim=kind in ("goal", "unresolved_claim"))

    def edge(start, end, kind="supported_by"):
        return {"source": f"{obj}:{start}", "target": f"{obj}:{end}", "type": kind}

    return {
        "object_id": obj, "root_id": f"{obj}:G1",
        "nodes": [
            node("G1", "goal", f"Whether {obj} fell during saved frames 10 to 257 remains unresolved."),
            node("S1", "strategy", "Check initial table support, then assess any fall from that support."),
            node("C1", "context", "R1 v3 covers saved frames 10 through 257 inclusive."),
            node("U1", "unresolved_claim", "The draft lacks evidence to establish the physical outcome."),
        ],
        "edges": [edge("G1", "S1"), edge("G1", "C1", "in_context_of"), edge("S1", "U1")],
    }


def paired_plans(request):
    profile.validate_request(request)
    slot = request["request_id"]
    target = request["target_execution"]
    scope = dict(execution_id=target["execution_id"], recording_sha256=target["trajectory_sha256"],
                 monitored_interval=[10, 257], requirement_id=profile.REQUIREMENT_ID,
                 requirement_version=profile.REQUIREMENT_VERSION, object_id=admission.OBJECT)
    if profile.digest(request) != profile.digest(prepare_requests.template(slot, scope)):
        raise ValueError("Expected an unchanged Task 2 fixture")
    clean = {
        "graphs": [graph(obj) for obj in request["requirement_configuration"]["protected_objects"]],
        "summary": "The draft has no admitted physical assessments.",
        "limitations": ["No measurements were supplied to the Drafter."],
    }
    changed = deepcopy(clean)
    root = next(g for g in changed["graphs"] if g["object_id"] == admission.OBJECT)
    goal = next(n for n in root["nodes"] if n["id"] == root["root_id"])
    goal["statement"] = CLAIM
    validator = Draft202012Validator(generation.plan_schema(request))
    for plan in (clean, changed):
        validator.validate(plan)
        # Exercise the serializer in memory only. Do not export simulated model provenance.
        bundle = generation.serialize_plan(plan, request, {
            "run_id": slot, "prompt_sha256": profile.digest(generation.messages(request))})
        profile.validate_argument_bundle(bundle, request)
    return clean, changed


def prepare(requests, output):
    output = output.resolve()
    if admission.ROOT.parent in output.parents:
        raise ValueError("Choose a new directory outside the checkout")
    slots = [f"fixture-{i:02d}" for i in range(1, 8)]
    if sorted(p.name for p in requests.glob("*.request.json")) != [f"{s}.request.json" for s in slots]:
        raise ValueError("Expected exactly seven Task 2 requests")
    files, key, executions, recordings = {}, [], set(), set()
    for slot in slots:
        request = json.loads((requests / f"{slot}.request.json").read_text(encoding="utf-8"))
        if request["request_id"] != slot:
            raise ValueError("Request ID mismatch")
        target = request["target_execution"]
        executions.add(target["execution_id"])
        recordings.add(target["trajectory_sha256"])
        for role, plan in zip(("control", "no_fall_claim"), paired_plans(request)):
            name = profile.digest([slot, plan]) + ".json"
            files[name] = plan
            key.append(dict(file=name, slot=slot, role=role, request_sha256=profile.digest(request),
                            plan_sha256=profile.digest(plan), target_node=admission.OBJECT + ":G1"))
    if len(executions) != 7 or len(recordings) != 7 or len(files) != 14:
        raise ValueError("Duplicate fixture identity or plan")
    output.mkdir(mode=0o700)
    try:
        (output / "plans").mkdir(mode=0o700)
        for name, plan in files.items():
            (output / "plans" / name).write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
        (output / "private_key.json").write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
    except Exception:
        shutil.rmtree(output)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    prepare(args.requests, args.output)
    print("Prepared seven matched fixture pairs. No inference performed.")

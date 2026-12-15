"""Offline M6 condition previews. Never admit assessments or submit inference."""
import argparse
from hashlib import sha256
from copy import deepcopy
import json
from pathlib import Path
import shutil

from critic import contract, r1v3_llm
from drafter import r1v3_generation as generation
from evaluation.r1_v4.provenance import digest, strict_loads
from . import admission, prepare_pairs

PREFIX = "Review this argument. Input JSON:\n"


def read(path):
    return strict_loads(path.read_text(encoding="utf-8"))


def cases(requests, pairs):
    """Reconstruct the expected private index without trusting supplied roles or paths."""
    expected, batch = [], []
    executions, recordings = set(), set()
    for i in range(1, 8):
        slot = f"fixture-{i:02d}"
        draft = read(requests / f"{slot}.request.json")
        if draft["request_id"] != slot:
            raise ValueError("Wrong request slot")
        executions.add(draft["target_execution"]["execution_id"])
        recordings.add(draft["target_execution"]["trajectory_sha256"])
        for role, plan in zip(("control", "no_fall_claim"), prepare_pairs.paired_plans(draft)):
            name = digest([slot, plan]) + ".json"
            if digest(read(pairs / "plans" / name)) != digest(plan):
                raise ValueError("Changed Task 3 plan")
            expected.append(dict(file=name, slot=slot, role=role, request_sha256=digest(draft),
                                 plan_sha256=digest(plan), target_node=admission.OBJECT + ":G1"))
            batch.append((draft, plan, name))
    if len(executions) != 7 or len(recordings) != 7 or read(pairs / "private_key.json") != expected:
        raise ValueError("Duplicate identity or incorrect Task 3 bindings")
    return batch


def previews(draft, plan):
    bundle = generation.serialize_plan(plan, draft, {
        "run_id": draft["request_id"], "prompt_sha256": digest(generation.messages(draft))})
    # Withhold object reviews as well as deterministic findings: either can disclose verdicts.
    full = r1v3_llm._prompt_view(draft, bundle, [], [], [])
    return conditions(full, preview=True)


def conditions(full, *, preview):
    if not preview:
        if not full["evidence_records"] or not full["admitted_checker_assessments"]:
            raise ValueError("Missing evidence for live comparison")
        r = dict(full, admitted_checker_assessments={})
        return dict(T=dict(r, evidence_records={}, evidence_gaps=[]), R=r, C=full)
    if full["admitted_checker_assessments"] or full["evidence_records"]:
        raise ValueError("This preview accepts empty evidence fixtures only")
    retrieval = deepcopy(full)
    retrieval.pop("checker_status", None)
    retrieval["evidence_gaps"] = [g for g in full["evidence_gaps"] if g["gap"] == "no_v3_citable_evidence"]
    text = dict(retrieval, evidence_records={}, evidence_gaps=[])
    checked = dict(full, checker_status="No independently admitted Checker assessment is available.")
    return {"T": text, "R": retrieval, "C": checked}


def prepare(requests, pairs, output):
    output = output.resolve()
    if admission.ROOT.parent in output.parents:
        raise ValueError("Choose a new directory outside the repository")
    system = r1v3_llm.PROMPT_PATH.read_text(encoding="utf-8")
    rows = []
    for draft, plan, name in cases(requests, pairs):
        for condition, view in previews(draft, plan).items():
            user = PREFIX + contract.canonical(view).decode()
            rows.append(dict(condition=condition, plan_file=name, request_sha256=digest(draft),
                             user_sha256=sha256(user.encode()).hexdigest(), user=user))
    output.mkdir(mode=0o700)
    try:
        (output / "system.txt").write_text(system, encoding="utf-8")
        (output / "preview.json").write_text(json.dumps({
            "fixture_only": True, "inference_ready": False, "retrieval": "not_run",
            "checker": "status_only", "prompt_version": r1v3_llm.PROMPT_VERSION,
            "system_sha256": sha256(system.encode()).hexdigest(), "rows": rows}, indent=2) + "\n", encoding="utf-8")
    except Exception:
        shutil.rmtree(output)
        raise
    print(f"{len(rows)} previews. No retrieved records, admitted verdicts or model calls.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("requests", "pairs", "output"):
        parser.add_argument("--" + flag, required=True, type=Path)
    args = parser.parse_args()
    prepare(args.requests, args.pairs, args.output)

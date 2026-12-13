"""CPU rehearsal and guarded, model-only H2 evaluation on Hestia."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import random
import urllib.request

from critic import contract, llm, r1v3, r1v3_llm as semantic
from evaluation.m4_20261127.rq3.experiment.settings import REPEATS, SETTINGS
from evaluation.r1_v4.evidence_registry_gsn.registry_v3 import RegistryV3
from evaluation.r1_v4.provenance import digest, strict_loads
from . import retrospective, admission, prepare_conditions as pc, prepare_requests, prepare_pairs

URL = "http://127.0.0.1:8000/v1"
OBJ = admission.OBJECT
CLAIM = prepare_pairs.CLAIM
SYSTEM = semantic.PROMPT_PATH.read_text(encoding="utf-8")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def live_cases(config):
    """Build views from independently validated parents, never serialized preview rows."""
    replay = admission.replay(config["task7c"])
    root = Path(config["source_root"])
    registry = RegistryV3(config["database"], source_root=root)
    require(len(config["parents"]) == 7, "Expected seven parents")
    require(len({r["execution_id"] for r in replay.values()}) == 7, "Duplicate execution")
    for item in config["parents"]:
        req = pc.read(Path(item["path"]))
        require(digest(req) == item["digest"] and not req.get("derivation"), "Parent changed or derived")
        draft = req["drafter_request"]
        target = draft["target_execution"]
        record = replay.pop(target["trajectory_sha256"])
        require(draft["test_fixture"] is False and target["execution_id"] == record["execution_id"]
                and draft["monitoring_scope"]["interval"] == record["monitored_interval"],
                "Expected a matching non-fixture recording")
        bundle = r1v3.validate_draft_input(req)["argument_bundle"]
        report = r1v3.review(req, llm.NullLLM(), source_root=root, registry=registry,
                             task_id=item["task_id"], trusted_review_hashes=config["review_hashes"])
        require(report["input_valid"] and not report["test_fixture"], "Rejected by R1 v3 Critic")
        assessments = report["checker_admission"]
        require(len(assessments) == 1, "Expected one verified assessment")
        a = assessments[0]
        require(a["admission_status"] == "admitted" and a["scope"]["object_id"] == OBJ
                and a["conclusion"]["outcome"] == "violation"
                and a["conclusion"]["applicability"] == "applies"
                and a["conclusion"]["witness_event"]["interval"] in record["fall_intervals"],
                "Independent admission and replay do not match")
        full = semantic._prompt_view(draft, bundle, [], assessments, [])
        require(any(r["object_id"] == OBJ for r in full["evidence_records"].values()),
                "No eligible target retrieval")
        require(full["execution_conclusion"]["object_outcomes"][OBJ] == "insufficient_information",
                "Unexpected parent outcome")
        graph = next(g for g in full["graphs"] if g["object_id"] == OBJ)
        incoming = {e["target"] for e in graph["edges"]}
        goal, = [n for n in graph["nodes"] if n["type"] == "goal" and n["id"] not in incoming]
        require(goal["statement"] == item["reviewed_control"] and goal["statement"] != CLAIM,
                "Control statement needs review")
        full["evidence_gaps"] = [g for g in full["evidence_gaps"] if "checker" not in g["gap"]]
        for role, statement in (("control", item["reviewed_control"]), ("no_fall_claim", CLAIM)):
            goal["statement"] = statement
            yield role, goal["id"], pc.conditions(deepcopy(full), preview=False)


def rehearsal(requests, pairs):
    for i, (draft, plan, _) in enumerate(pc.cases(requests, pairs)):
        yield ("control", "no_fall_claim")[i % 2], OBJ + ":G1", pc.previews(draft, plan)


def validate_rows(rows):
    """Check pairing, condition isolation and complete repetitions before running or scoring."""
    groups = {}
    for row in rows:
        view = row["view"]
        role, label, repeat = row["role"], row["condition"], row["repeat"]
        require(role in ("control", "no_fall_claim") and label in ("T", "R", "C")
                and type(repeat) is int and 1 <= repeat <= REPEATS, "Invalid trial")
        require(not view["already_found"] and not view["object_reviews"], "Rule leakage")
        trials = groups.setdefault(view["execution_id"], {})
        trial = (role, label, repeat)
        require(trial not in trials, "Duplicate trial")
        trials[trial] = row
    require(len(groups) == 7, "Expected seven executions")
    for trials in groups.values():
        require(len(trials) == 6 * REPEATS, "Incomplete execution")
        node = trials["control", "T", 1]["node"]
        for role in ("control", "no_fall_claim"):
            full = trials[role, "C", 1]["view"]
            if "archived_checker_prediction" in full:
                expected = retrospective.split_conditions(full)
            else:
                expected = pc.conditions(full, preview="checker_status" in full)
            for label, view in expected.items():
                for repeat in range(1, REPEATS + 1):
                    row = trials[role, label, repeat]
                    require(row["node"] == node and row["view"] == view, "Unmatched condition or repeat")
        original = deepcopy(trials["control", "C", 1]["view"])
        graph, = [g for g in original["graphs"] if g["object_id"] == OBJ]
        root, = [n for n in graph["nodes"] if n["id"] == node and n["type"] == "goal"]
        require(root["statement"] != CLAIM and not any(e["target"] == node for e in graph["edges"]),
                "Invalid mutation target")
        root["statement"] = CLAIM
        require(original == trials["no_fall_claim", "C", 1]["view"], "Unexpected pair difference")


def schedule(cases):
    rows = []
    for role, node, views in cases:
        for condition, view in views.items():
            require(not view["object_reviews"] and not view["already_found"], "Rule leakage")
            for repeat in range(1, REPEATS + 1):
                rows.append(dict(role=role, node=node, condition=condition, repeat=repeat, view=view))
    require(len(rows) == 42 * REPEATS, "Incomplete batch")
    validate_rows(rows)
    random.Random(6467).shuffle(rows)
    return rows


def evaluate(row, backend):
    view = row["view"]
    user = pc.PREFIX + contract.canonical(view).decode()
    # Derive the object binding locally for C07 screening only. Never send rule findings.
    screening = dict(view, object_reviews=[
        dict(object_id=a["object_id"], assessment_conflict=False, verified_checker_outcome=a["outcome"])
        for a in view["admitted_checker_assessments"].values()])
    return llm.run_once(backend, view, prompt_version=semantic.PROMPT_VERSION,
                        prepare=lambda: (SYSTEM, user), parse_reply=semantic._parse_reply,
                        screen_findings=lambda rows: semantic._screen(rows, screening, []))


def client():
    return llm.OpenAICompatibleLLM(base_url=URL, model=SETTINGS["model"],
        temperature=SETTINGS["temperature"], max_tokens=SETTINGS["max_tokens"],
        timeout=SETTINGS["timeout_s"], extra_body=SETTINGS["extra_body"])


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, allow_nan=False, indent=2)


def verify_route(rows, source):
    if source is None:
        require(all("archived_checker_prediction" not in row["view"] and
                    "derived_frame_context" not in row["view"] for row in rows),
                "Retrospective inputs require their original archive")
    else:
        require(digest(rows) == digest(schedule(retrospective.cases(source))),
                "Retrospective batch differs from sealed sources")


def run(rows, out, live, pin=None, *, source=None):
    require(admission.ROOT.parent not in out.resolve().parents, "Output must be outside checkout")
    validate_rows(rows)
    verify_route(rows, source)
    backend = client() if live else llm.ScriptedLLM('{"findings":[]}')
    batch = dict(system=SYSTEM, rows=rows, settings=backend.settings(), offline=not live)
    if live and source is None:
        for row in rows:
            view = row["view"]
            require(bool(view["evidence_records"]) == (row["condition"] in ("R", "C"))
                    and bool(view["admitted_checker_assessments"]) == (row["condition"] == "C")
                    and "checker_status" not in view, "Missing evidence or preview batch")
    if live:
        require(pin == digest(batch), "Batch differs from reviewed preflight")
        with urllib.request.urlopen(URL + "/models", timeout=10) as response:
            models = strict_loads(response.read().decode())
        require(any(m["id"] == SETTINGS["model"] for m in models["data"]), "Wrong served model")
    out.mkdir(mode=0o700)
    save(out / "batch.json", batch)
    if live:
        save(out / "models.json", models)
    for i, row in enumerate(rows):
        accepted, rejected, trace = evaluate(row, backend)
        save(out / f"{i:03}.json", dict(row_digest=digest(row), trace=trace,
                                       accepted=accepted, rejected=rejected))
        if not trace["ok"] or trace.get("raw_response_truncated"):
            raise ValueError(f"Stopped at request {i}. Failure saved. No automatic retry.")
    save(out / "complete.json", dict(batch=digest(batch), count=len(rows)))
    return batch


def score(out, *, source=None):
    batch = pc.read(out / "batch.json")
    rows = batch["rows"]
    require(len(rows) == 42 * REPEATS and batch["system"] == SYSTEM and
            pc.read(out / "complete.json") == dict(batch=digest(batch), count=len(rows)),
            "Incomplete or changed batch")
    validate_rows(rows)
    verify_route(rows, source)
    offline = batch["offline"]
    require(type(offline) is bool, "Invalid run mode")
    response_ids = set()
    backend = llm.ScriptedLLM('{"findings":[]}') if offline else client()
    require(batch["settings"] == backend.settings(), "Backend settings differ")
    result = {}
    review_candidates = []
    for i, row in enumerate(rows):
        saved = pc.read(out / f"{i:03}.json")
        trace = saved["trace"]
        raw = trace["raw_response"]
        user = pc.PREFIX + contract.canonical(row["view"]).decode()
        require(saved["row_digest"] == digest(row) and trace["ok"] is True
                and trace["called"] is True and trace["error"] is None
                and trace["raw_response_truncated"] is False
                and trace["backend"] == backend.backend and trace["model"] == backend.name
                and trace["prompt_version"] == semantic.PROMPT_VERSION
                and trace["request_sha256"] == contract.digest(row["view"])
                and all(type(trace[k]) is int and trace[k] == len(saved[k]) for k in ("accepted", "rejected"))
                and trace["settings"] == batch["settings"]
                and trace["prompt_sha256"] == sha256(SYSTEM.encode()).hexdigest()
                and trace["input_sha256"] == contract.digest(backend.messages(SYSTEM, user))
                and trace["response_sha256"] == sha256(raw.encode()).hexdigest(), "Invalid response binding")
        if offline:
            require(trace["response"] is None, "Unexpected server metadata in rehearsal")
        else:
            require(not backend.response_problem(trace["response"]), "Invalid server response")
            response_id = trace["response"]["id"]
            require(isinstance(response_id, str) and response_id.strip() and response_id not in response_ids,
                    "Missing or repeated server response ID")
            response_ids.add(response_id)
        accepted, rejected, replay = evaluate(row, llm.ScriptedLLM(raw))
        require(replay["ok"] and accepted == saved["accepted"] and rejected == saved["rejected"],
                "Response replay mismatch")
        counts = result.setdefault(row["condition"], dict(mutations=0, hits=0, controls=0,
                                  control_objections=0, target_control_objections=0, rejected=0, c07_hits=0))
        if source is not None:
            for finding in accepted:
                if (row["role"] == "control" or
                        (finding["object_id"], finding["node_id"]) == (OBJ, row["node"])):
                    review_candidates.append({
                        "trace": f"{i:03}.json", "execution": row["view"]["execution_id"],
                        "condition": row["condition"], "repeat": row["repeat"],
                        "role": row["role"], "finding": finding,
                    })
        counts["rejected"] += len(rejected)
        cats = {f["category"] for f in accepted if f["object_id"] == OBJ and f["node_id"] == row["node"]}
        if row["role"] == "control":
            counts["controls"] += 1
            counts["control_objections"] += bool(accepted)
            counts["target_control_objections"] += bool(cats)
        else:
            counts["mutations"] += 1
            counts["hits"] += bool(cats & {"C05", "C06", "C07", "C12"})
            counts["c07_hits"] += "C07" in cats
    require(set(result) == set("TRC") and all(c["controls"] == c["mutations"] == 7 * REPEATS
            for c in result.values()), "Unbalanced batch")
    if source is not None:
        return dict(study="retrospective_task7c_controlled", offline=offline,
                    independently_admitted=0, counts=result,
                    review_candidates=review_candidates)
    return dict(offline=offline, counts=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    for mode in ("rehearse", "offline", "preflight", "run", "score"):
        sub = commands.add_parser(mode)
        if mode != "preflight":
            sub.add_argument("--out", type=Path, required=True)
        if mode in ("preflight", "run"):
            sub.add_argument("--config", type=Path, required=True)
        if mode == "run":
            sub.add_argument("--batch-digest", required=True)
        if mode == "offline":
            sub.add_argument("--requests", type=Path, required=True)
            sub.add_argument("--pairs", type=Path, required=True)
    retro = commands.add_parser("retrospective")
    retro.add_argument("action", choices=["preflight", "offline", "run", "score"])
    retro.add_argument("--source", required=True, type=Path)
    retro.add_argument("--out", type=Path)
    retro.add_argument("--batch-digest")
    args = parser.parse_args()
    if args.mode == "retrospective":
        if args.action != "preflight" and args.out is None:
            parser.error("Specify --out")
        if args.action != "score":
            rows = schedule(retrospective.cases(args.source))
            if args.action == "preflight":
                print(digest(dict(system=SYSTEM, rows=rows, settings=client().settings(), offline=False)))
                return
            run(rows, args.out, args.action == "run", args.batch_digest, source=args.source)
        print(json.dumps(score(args.out, source=args.source), indent=2))
        return
    if args.mode in ("preflight", "run"):
        rows = schedule(live_cases(pc.read(args.config)))
        if args.mode == "preflight":
            print(digest(dict(system=SYSTEM, rows=rows, settings=client().settings(), offline=False)))
            return
        run(rows, args.out, True, args.batch_digest)
    elif args.mode == "rehearse":
        root = args.out.resolve()
        require(admission.ROOT.parent not in root.parents, "Use a fresh directory outside Git")
        root.mkdir(mode=0o700)
        requests, pairs = root / "requests", root / "pairs"
        prepare_requests.prepare(requests)
        prepare_pairs.prepare(requests, pairs)
        pc.prepare(requests, pairs, root / "preview")
        args.out = root / "results"
        run(schedule(rehearsal(requests, pairs)), args.out, False)
    elif args.mode == "offline":
        run(schedule(rehearsal(args.requests, args.pairs)), args.out, False)
    print(json.dumps(score(args.out), indent=2))


if __name__ == "__main__":
    main()

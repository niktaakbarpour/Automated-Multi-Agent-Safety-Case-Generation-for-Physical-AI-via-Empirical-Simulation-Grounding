"""Prepare source-bound requests, then assemble accepted Drafter runs without model calls."""
import argparse
from pathlib import Path

from critic import r1v3_llm
from drafter import r1v3_profile as profile
from evaluation.r1_v4.provenance import digest
from integration.handoff import build_critic_request
from . import admission
from .prepare_conditions import read
from .run_h2 import CLAIM, require, save


def inputs(config):
    records = admission.replay(config["task7c"])
    require(len(config["sources"]) == len(records) == 7, "Expected seven source packages")
    for item in config["sources"]:
        package = read(Path(item["package"]))
        require(digest(package) == item["package_digest"], "Source package changed")
        execution = package["execution"]
        sha = execution["trajectory_sha256"]
        record = records.pop(sha, None)
        require(record is not None and execution["execution_id"] == record["execution_id"]
                and execution["monitoring_interval_saved_frames_inclusive"] == record["monitored_interval"]
                and execution["requirement_id"] == record["requirement_id"]
                and execution["requirement_version"] == record["requirement_version"],
                "Wrong, duplicate or out-of-scope source")
        checker = package["checker_assessment"]
        require(all(a["classification"] == profile.INSUFFICIENT
                    and a["applicability"] in ("unknown", profile.INSUFFICIENT)
                    and not a.get("checker_support_class") and not a.get("measurement_complete")
                    for a in checker["object_assessments"]), "Withhold verdicts from generation")
        require(not any(str(h) == "0" * len(str(h)) for h in (
            checker["predictions_sha256"], checker["seal_sha256"],
            package["rag_source"]["database_sha256"], package["rag_source"]["source_commit"])),
            "Placeholder provenance")
        draft = profile.build_request(package, request_id="draft-" + digest(sha)[:16])
        eligible = draft["evidence"]["graph_eligible_evidence_ids"]
        require(any(row["id"] in eligible and row["object_id"] == admission.OBJECT
                    for row in package["rag_source"]["records"]), "Missing target evidence")
        yield item, draft


def parent(draft, report, assessments):
    request, _ = build_critic_request(draft, report, checker_assessments=assessments)
    bundle = report["argument"]["argument_bundle"]
    view = r1v3_llm._prompt_view(draft, bundle, [], [], [])
    graph, = [g for g in view["graphs"] if g["object_id"] == admission.OBJECT]
    incoming = {e["target"] for e in graph["edges"]}
    root, = [n for n in graph["nodes"] if n["type"] == "goal" and n["id"] not in incoming]
    require(root["statement"] != CLAIM, "Parent already contains the planted claim")
    return request, root["statement"]


def prepare(config, out, assemble=False):
    out = out.resolve()
    require(admission.ROOT.parent not in out.parents, "Output must be outside Git")
    files, parents = {}, []
    for item, draft in inputs(config):
        name = draft["request_id"] + ".json"
        if not assemble:
            files[name] = draft
            continue
        report = read(Path(item["report"]))
        assessments = read(Path(item["assessments"]))
        require(isinstance(assessments, list) and len(assessments) == 1, "Expected one assessment pair")
        request, statement = parent(draft, report, assessments)
        require(statement == item["reviewed_control"], "Unreviewed root statement")
        files[name] = request
        parents.append(dict(path=str(out / name), task_id=item["task_id"],
                            digest=digest(request), reviewed_control=statement))
    require(len(files) == 7, "Duplicate parent")
    if assemble:
        runtime = {k: config[k] for k in ("task7c", "source_root", "database", "review_hashes")}
        files["config.json"] = dict(runtime, parents=parents)
    out.mkdir(mode=0o700)
    for name, value in files.items():
        save(out / name, value)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["requests", "assemble"])
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    prepare(read(args.config), args.out, args.mode == "assemble")

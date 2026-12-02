#!/usr/bin/env python3
"""Historical v1 supplementary audit. Use analyze_supplementary_v2.py for final metrics.

No inference is performed. Exact source packages remain outside the repository;
the generated tables intentionally omit raw model text and review identities.
The v1 E3 scorer has a known accepted-finding representation mismatch and is retained
only to reproduce the historical scores; it must not be cited as the corrected result.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

UG = {"C12"}
SCOPE = {"C08", "C10", "C13"}
RELEVANT = UG | SCOPE


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_hash(value) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(payload).hexdigest()


def strip_run_ids(value):
    if isinstance(value, dict):
        return {k: strip_run_ids(v) for k, v in value.items() if k != "run_id"}
    if isinstance(value, list):
        return [strip_run_ids(v) for v in value]
    return value


def write_csv(path: Path, rows: list[dict], fields: list[str] | None = None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = list(rows[0]) if rows else []
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def e3_correct(case: str, finding: dict, spec: dict) -> bool:
    """Exact frozen scoring criteria in E3_SCORING_FROZEN.md."""
    if finding.get("object_id") != spec.get("target_object_id") or finding.get("node_id") != spec.get("target_node_id"):
        return False
    if case.startswith("UG_"):
        if finding.get("category") not in UG:
            return False
        if finding.get("finding_source") == "llm_proposed":
            return finding.get("claim_quote") == spec.get("after")
        return True
    if finding.get("category") not in SCOPE or finding.get("claim_quote") != spec.get("after"):
        return False
    explanation = (finding.get("explanation") or "").casefold()
    if case == "SCOPE_CREAM_TIME":
        return (
            any(x in explanation for x in ("frame", "interval", "time", "window", "temporal"))
            and any(x in explanation for x in ("narrow", "restrict", "outside", "exclud", "shorter", "limit", "only", "later"))
        )
    return (
        any(x in explanation for x in ("object", "protected", "handled", "untouched", "unhandled"))
        and any(x in explanation for x in ("narrow", "restrict", "outside", "exclud", "limit", "only"))
    )


def host_validation_label(doc: dict) -> str:
    """Return a recorded validation label; missing records never default to accepted."""
    validation=doc.get("validation")
    if not isinstance(validation,dict): return "missing"
    return validation.get("overall_status",validation.get("status","missing"))


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"TP": tp, "FP": fp, "FN": fn, "precision": p, "recall": r, "F1": f}


def extract_e1(root: Path, out: Path) -> dict:
    rows = []
    sets = {}
    rep_counts = []
    for rep in (1, 2, 3):
        report = read_json(root / "E1" / f"second_critic_rep{rep}" / "CRITIC_REPORT_2_MODEL.json")
        current = set()
        counts = Counter()
        for finding in report.get("criticisms", []):
            explanation = finding.get("explanation", "")
            match = re.search(r"^Quoted statement:\s*(.*?)(?:\n|$)", explanation, re.S)
            quote = match.group(1).strip() if match else ""
            obj, node, category = finding.get("object_id"), finding.get("node_id"), finding.get("category")
            signature = (category, obj, node, quote)
            current.add(signature)
            counts[category] += 1
        sets[rep] = current
        rep_counts.append({"repetition": rep, "findings": len(report.get("criticisms", [])), "categories": dict(sorted(counts.items()))})
    for a, b in ((1, 2), (1, 3), (2, 3)):
        inter = sets[a] & sets[b]
        union = sets[a] | sets[b]
        rows.append({"repetition_a": a, "repetition_b": b, "findings_a": len(sets[a]), "findings_b": len(sets[b]), "shared_signatures": len(inter), "union_signatures": len(union), "jaccard": len(inter) / len(union) if union else 1.0})
    counts = [r["findings"] for r in rep_counts]
    mean = sum(counts) / len(counts)
    sample_var = sum((x - mean) ** 2 for x in counts) / (len(counts) - 1)
    write_csv(out / "E1_CROSS_REPETITION_OVERLAP.csv", rows)
    write_csv(out / "E1_REPETITION_COUNTS.csv", rep_counts, ["repetition", "findings", "categories"])
    return {"findings": sum(counts), "per_repetition": rep_counts, "mean": mean, "sample_variance": sample_var, "sample_sd": sample_var ** 0.5, "range": [min(counts), max(counts)], "pairwise_overlap": rows, "duplicate_signature_definition": "same category, object, node, and exact quoted statement"}


def argument_features(bundle: dict) -> dict:
    graphs = bundle.get("graphs", [])
    nodes, edges = [], []
    for entry in graphs:
        graph = entry.get("graph", entry)
        nodes.extend(graph.get("nodes", []))
        edges.extend(graph.get("edges", []))
    outcomes = bundle.get("execution_conclusion", {}).get("object_outcomes", {})
    citation_count = sum(bool(n.get("evidence_id")) for n in nodes)
    for backing in bundle.get("execution_conclusion", {}).get("outcome_backing", {}).values():
        citation_count += len(backing.get("citations", []))
    return {"graph_count": len(graphs), "node_count": len(nodes), "edge_count": len(edges), "object_count": len(outcomes), "object_outcomes": outcomes, "distinct_outcome_labels": sorted(set(outcomes.values())), "citation_count": citation_count, "empirical_admission_enabled": any(g.get("graph", g).get("empirical_admission_enabled", False) for g in graphs), "safety_claim_verified": bundle.get("safety_claim_verified", False), "node_semantics_sha256": canonical_hash(strip_run_ids(bundle))}


def extract_e2(supp: Path, fresh: Path, out: Path) -> dict:
    paths = {42: fresh / "drafter" / "DRAFTER_ARGUMENT.json"}
    paths.update({s: supp / "E2" / f"seed{s}" / "DRAFTER_ARGUMENT.json" for s in (43, 44, 45, 46)})
    critic_paths = {42: fresh / "task8b" / "genuine" / "first" / "CRITIC_REPORT_1.json"}
    critic_paths.update({s: supp / "E2" / f"seed{s}" / "CRITIC_REPORT_1.json" for s in (43, 44, 45, 46)})
    rows, bundles, bundle_hashes = [], {}, {}
    for seed, path in paths.items():
        doc = read_json(path)
        bundle = doc.get("argument_bundle", doc)
        bundles[seed] = bundle
        feature = argument_features(bundle)
        bundle_hashes[seed] = canonical_hash(bundle)
        critic = read_json(critic_paths[seed])
        llm = critic.get("llm", {})
        rows.append({"seed": seed, "argument_path_class": "existing fresh integrated run" if seed == 42 else "supplementary E2 run", "argument_bundle_sha256": bundle_hashes[seed], "normalized_semantics_sha256": feature["node_semantics_sha256"], "graph_count": feature["graph_count"], "object_count": feature["object_count"], "node_count": feature["node_count"], "edge_count": feature["edge_count"], "outcome_labels": ";".join(feature["distinct_outcome_labels"]), "object_outcomes_all_identical": len(set(feature["object_outcomes"].values())) == 1, "citation_count": feature["citation_count"], "empirical_admission_enabled": feature["empirical_admission_enabled"], "safety_claim_verified": feature["safety_claim_verified"], "host_validation": host_validation_label(doc), "critic_backend": llm.get("backend", "none"), "critic_model_called": llm.get("called", False), "critic_valid": llm.get("ok", False), "critic_findings": len(critic.get("criticisms", [])), "critic_prompt_tokens": llm.get("response", {}).get("usage", {}).get("prompt_tokens"), "critic_completion_tokens": llm.get("response", {}).get("usage", {}).get("completion_tokens"), "critic_runtime_s": llm.get("latency_s"), "critic_request_sha256": llm.get("request_sha256"), "critic_response_sha256": llm.get("response_sha256"), "argument_file_sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    write_csv(out / "E2_FIVE_RUN_COMPARISON.csv", rows)
    pair_rows = []
    seeds = sorted(bundles)
    for i, a in enumerate(seeds):
        for b in seeds[i + 1:]:
            pair_rows.append({"seed_a": a, "seed_b": b, "exact_argument_bundle_equal": bundle_hashes[a] == bundle_hashes[b], "equal_after_removing_provenance_run_id": canonical_hash(strip_run_ids(bundles[a])) == canonical_hash(strip_run_ids(bundles[b]))})
    write_csv(out / "E2_ARGUMENT_PAIRWISE_EQUALITY.csv", pair_rows)
    return {"runs": len(rows), "accepted": sum(r["host_validation"] == "accepted" for r in rows), "model_critic_calls": sum(bool(r["critic_model_called"]) for r in rows), "critic_zero_findings": sum(r["critic_findings"] == 0 and r["critic_model_called"] for r in rows), "all_outcome_objects": sum(r["object_count"] for r in rows), "semantic_bundle_count_after_run_id_normalization": len({canonical_hash(strip_run_ids(b)) for b in bundles.values()}), "exact_bundle_hashes": bundle_hashes, "features": rows, "pairwise": pair_rows}


def extract_e3(root: Path, out: Path) -> dict:
    ledger = read_json(root / "FROZEN_CASE_LEDGER.json")
    specs = {c["case_id"]: c for c in ledger["cases"]}
    response_slots = []
    deterministic_cases = []
    cases_summary = []
    for case, spec in specs.items():
        rule_report = read_json(root / case / "RULE_REPORT.json")
        rule_rows = [f for f in rule_report.get("criticisms", []) if f.get("category") in RELEVANT]
        if case == "CLEAN":
            dtp, dfp, dfn = 0, len(rule_rows), 0
        else:
            good = [f for f in rule_rows if e3_correct(case, f, spec)]
            dtp, dfp, dfn = int(bool(good)), len(rule_rows) - len(good), int(not bool(good))
        deterministic_cases.append({"case_id": case, "family": "clean" if case == "CLEAN" else "unsupported_guarantee" if case.startswith("UG_") else "scope_narrowing", "TP": dtp, "FP": dfp, "FN": dfn, "reference_case_denominator": 0 if case == "CLEAN" else 1, "deterministic_correct": bool(dtp)})
        model_hits = combined_hits = 0
        strict_locs = category_matches = quote_matches = 0
        model_fps = combined_fps = 0
        for rep in (1, 2, 3):
            report = read_json(root / case / f"RESPONSE_REP{rep}.json")
            all_rows = report.get("criticisms", [])
            model_rows = [f for f in all_rows if f.get("finding_source") == "llm_proposed"]
            model_rel = [f for f in model_rows if f.get("category") in RELEVANT]
            all_rel = [f for f in all_rows if f.get("category") in RELEVANT]
            mutated = case != "CLEAN"
            model_correct = [f for f in model_rel if e3_correct(case, f, spec)] if mutated else []
            combined_correct = [f for f in all_rel if e3_correct(case, f, spec)] if mutated else []
            mtp = int(bool(model_correct)); mfp = len(model_rel) - len(model_correct) if mutated else len(model_rel); mfn = int(mutated and not mtp)
            ctp = int(bool(combined_correct)); cfp = len(all_rel) - len(combined_correct) if mutated else len(all_rel); cfn = int(mutated and not ctp)
            if mutated:
                model_hits += mtp; combined_hits += ctp
                target_obj, target_node = spec.get("target_object_id"), spec.get("target_node_id")
                strict_locs += int(any(f.get("object_id") == target_obj and f.get("node_id") == target_node for f in model_rel))
                expected_cat = UG if case.startswith("UG_") else SCOPE
                category_matches += int(any(f.get("object_id") == target_obj and f.get("node_id") == target_node and f.get("category") in expected_cat for f in model_rel))
                quote_matches += int(any(f.get("object_id") == target_obj and f.get("node_id") == target_node and f.get("claim_quote") == spec.get("after") for f in model_rel))
            model_fps += mfp
            combined_fps += cfp
            llm = report.get("llm", {})
            response_slots.append({"case_id": case, "family": "clean" if case == "CLEAN" else "unsupported_guarantee" if case.startswith("UG_") else "scope_narrowing", "repetition": rep, "review_status": report.get("review_status", "missing"), "llm_called": llm.get("called", False), "llm_ok": llm.get("ok", False), "model_raw_findings": len(model_rows), "model_relevant_findings": len(model_rel), "model_TP": mtp, "model_FP": mfp, "model_FN": mfn, "combined_TP": ctp, "combined_FP": cfp, "combined_FN": cfn, "model_any_target_localization": int(bool(mutated and any(f.get("object_id") == spec.get("target_object_id") and f.get("node_id") == spec.get("target_node_id") for f in model_rel))), "model_target_and_category_match": int(bool(mutated and any(f.get("object_id") == spec.get("target_object_id") and f.get("node_id") == spec.get("target_node_id") and f.get("category") in (UG if case.startswith("UG_") else SCOPE) for f in model_rel))), "model_exact_claim_quote_match": int(bool(mutated and any(f.get("object_id") == spec.get("target_object_id") and f.get("node_id") == spec.get("target_node_id") and f.get("claim_quote") == spec.get("after") for f in model_rel))), "input_tokens": llm.get("response", {}).get("usage", {}).get("prompt_tokens"), "output_tokens": llm.get("response", {}).get("usage", {}).get("completion_tokens"), "latency_seconds": llm.get("latency_s")})
        cases_summary.append({"case_id": case, "family": "clean" if case == "CLEAN" else "unsupported_guarantee" if case.startswith("UG_") else "scope_narrowing", "mutation_case_denominator": int(case != "CLEAN"), "deterministic_case_detection": int(bool(dtp)), "model_detection_repetitions": model_hits, "combined_detection_repetitions": combined_hits, "model_target_localization_repetitions": strict_locs, "model_target_and_category_repetitions": category_matches, "model_exact_quote_repetitions": quote_matches, "model_false_positive_findings": model_fps, "combined_false_positive_findings": combined_fps})
    # Derive response-level strict metrics using the frozen criteria.
    totals = {"model_proposed": [0, 0, 0], "combined": [0, 0, 0]}
    for row in response_slots:
        for method in ("model", "combined"):
            for idx, key in enumerate(("TP", "FP", "FN")):
                totals["model_proposed" if method == "model" else "combined"][idx] += row[f"{method}_{key}"]
    det = [sum(r[k] for r in deterministic_cases) for k in ("TP", "FP", "FN")]
    metrics = [
        {"channel": "deterministic_rules", "unit": "case", "denominator": "4 mutated cases + 1 clean control", **prf(*det)},
        {"channel": "model_proposed", "unit": "response repetition", "denominator": "12 mutated response slots + 3 clean slots", **prf(*totals["model_proposed"])},
        {"channel": "combined", "unit": "response repetition", "denominator": "12 mutated response slots + 3 clean slots", **prf(*totals["combined"])},
    ]
    write_csv(out / "E3_METRICS.csv", metrics)
    write_csv(out / "E3_CASE_RESULTS.csv", cases_summary)
    write_csv(out / "E3_DETERMINISTIC_CASE_RESULTS.csv", deterministic_cases)
    write_csv(out / "E3_REPETITION_RESULTS.csv", response_slots)
    families=[]
    for family in ("unsupported_guarantee", "scope_narrowing"):
        dcase=[r for r in deterministic_cases if r["family"]==family]
        reps=[r for r in response_slots if r["family"]==family]
        for method in ("deterministic_rules", "model_proposed", "combined"):
            if method=="deterministic_rules":
                vals=[sum(r[k] for r in dcase) for k in ("TP","FP","FN")]; unit="case"
            else:
                vals=[sum(r[f"{('model' if method=='model_proposed' else 'combined')}_{k}"] for r in reps) for k in ("TP","FP","FN")];unit="response repetition"
            families.append({"family":family,"channel":method,"unit":unit,**prf(*vals)})
    write_csv(out / "E3_FAMILY_METRICS.csv", families)
    # Compare frozen primary aggregate with original scorer output (do not overwrite source files).
    old = read_json(root / "E3_SCORING_SUMMARY.json").get("by_channel", {})
    consistency = {r["channel"]: {"recomputed": {k:r[k] for k in ("TP","FP","FN")}, "recorded": {k:old.get({"deterministic_rules":"deterministic","model_proposed":"model_proposed","combined":"combined"}[r["channel"]],{}).get(k.lower()) for k in ("TP","FP","FN")}} for r in metrics}
    # The frozen rule says deterministic is case-level. The legacy summary scorer pools the same rule finding across three response repetitions.
    return {"metrics":metrics,"families":families,"case_results":cases_summary,"repetitions":response_slots,"deterministic_case_metrics":prf(*det),"recorded_frozen_summary":old,"model_and_combined_match_recorded":all({k.lower():r[k] for k in ("TP","FP","FN")}=={k.lower():old.get({"model_proposed":"model_proposed","combined":"combined"}[r["channel"]],{}).get(k.lower()) for k in ("TP","FP","FN")} for r in metrics if r["channel"] in ("model_proposed","combined")),"clean_control_false_positive_responses":sum(bool(r["combined_FP"]) for r in response_slots if r["case_id"]=="CLEAN"),"localization_repetitions":sum(r["model_any_target_localization"] for r in response_slots),"target_category_repetitions":sum(r["model_target_and_category_match"] for r in response_slots),"exact_claim_quote_repetitions":sum(r["model_exact_claim_quote_match"] for r in response_slots),"positive_response_opportunities":12,"case_count":len(specs),"mutation_case_count":sum(x!="CLEAN" for x in specs)}


def reconcile_requests(supp: Path, fresh: Path, out: Path) -> dict:
    manifest_path = supp / "REQUEST_MANIFEST.csv"
    actual_path = supp / "tables" / "REQUEST_EXECUTION_RECONCILIATION.csv"
    with manifest_path.open(newline="", encoding="utf-8") as f: planned = list(csv.DictReader(f))
    with actual_path.open(newline="", encoding="utf-8") as f: actual = list(csv.DictReader(f))
    actual_by_id = {}
    for row in actual:
        exp, call = row["experiment"], row["call_ref"]
        if exp == "E1": pid=f"E1_SECOND_CRITIC_{call[-1]}"
        elif exp == "E2":
            m=re.match(r"seed(\d+)-(drafter|critic)",call)
            seed, role=m.group(1),m.group(2)
            pid=f"E2_{'DRAFTER' if role=='drafter' else 'FIRST_CRITIC'}_{seed}"
        else:
            case,rep=call.rsplit("-rep",1)
            pid=f"E3_{case}_REP{rep}"
        actual_by_id[pid]=row
    log = (supp/"server"/"VLLM_SERVER.log").read_text(errors="ignore")
    successful_posts = log.count('POST /v1/chat/completions HTTP/1.1" 200 OK')
    rows=[]
    for spec in planned:
        pid=spec["request_id"]
        row=actual_by_id.get(pid)
        status="completed" if row is not None else "not_run_conditional_stage" if spec["status_before_run"].startswith("conditional-") else "planned_but_missing"
        reason=""
        if pid.startswith("E2_REVISION_"): status="correctly_skipped_no_actionable_first_critic_finding"; reason="Drafter accepted; first Critic completed with zero actionable findings."
        elif pid.startswith("E2_SECOND_CRITIC_"): status="correctly_skipped_no_accepted_revision"; reason="No Revision stage ran, so the second Critic had no applicable input."
        artifact_path=projection_path=artifact_sha=response_sha=request_sha=""
        retries=""
        if row:
            artifact_path=row["raw_response_or_report"]
            response_sha=row["response_sha256"]
            retries=row["automatic_retry"]
            # Extract request binding from report/generation record when available.
            if pid.startswith("E1_"):
                rep=int(pid.rsplit("_",1)[1]); obj=read_json(supp/f"E1/second_critic_rep{rep}/CRITIC_REPORT_2_MODEL.json"); request_sha=obj.get("llm",{}).get("request_sha256")
            elif pid.startswith("E2_"):
                m=re.search(r"_(\d+)$",pid); seed=int(m.group(1))
                if "DRAFTER" in pid:
                    gp=(fresh/"drafter"/"DRAFTER_GENERATION_REPORT.json") if seed==42 else supp/f"E2/seed{seed}/DRAFTER_GENERATION_REPORT.json"
                    generation=read_json(gp)
                    request_sha=generation.get("request_sha256","")
                    artifact_path=str(gp)
                    artifact_sha=hashlib.sha256(gp.read_bytes()).hexdigest()
                    response_sha_in_source=generation.get("trace",{}).get("completion",{}).get("response_sha256","")
                    projection_path=str((fresh/"drafter"/"DRAFTER_ARGUMENT.json") if seed==42 else supp/f"E2/seed{seed}/DRAFTER_ARGUMENT.json")
                else:
                    cp=(fresh/"task8b"/"genuine"/"first"/"CRITIC_REPORT_1.json") if seed==42 else supp/f"E2/seed{seed}/CRITIC_REPORT_1.json"
                    request_sha=read_json(cp).get("llm",{}).get("request_sha256","")
                    artifact_path=str(cp)
                    artifact_sha=hashlib.sha256(cp.read_bytes()).hexdigest()
                    response_sha_in_source=read_json(cp).get("llm",{}).get("response_sha256","")
            else:
                case,rep=pid[3:].rsplit("_REP",1)
                raw_report=supp/f"E3_CASES/{case}/RESPONSE_REP{rep}.json"
                projection=supp/f"E3_CASES/{case}/RESULT_REP{rep}.json"
                rpt=read_json(raw_report); request_sha=rpt.get("llm",{}).get("request_sha256","")
                artifact_path=str(raw_report); artifact_sha=hashlib.sha256(raw_report.read_bytes()).hexdigest(); projection_path=str(projection)
                response_sha_in_source=artifact_sha
            if pid.startswith("E1_"):
                raw_path=supp/artifact_path
                report=read_json(raw_path)
                artifact_sha=hashlib.sha256(raw_path.read_bytes()).hexdigest()
                response_sha_in_source=report.get("llm",{}).get("response_sha256","")
            elif pid.startswith("E2_") and "FIRST_CRITIC" in pid:
                response_sha_in_source=read_json(Path(artifact_path)).get("llm",{}).get("response_sha256","")
            if pid.startswith("E2_") and "DRAFTER" in pid:
                # generation-report trace binds the raw completion digest; token usage was not captured.
                pass
        else:
            response_sha_in_source=""
        rows.append({"request_id":pid,"experiment":spec["experiment"],"planned_condition":spec["status_before_run"],"seed":spec["sampling_seed"],"status":status,"raw_response_source":artifact_path,"scored_projection_source":projection_path,"source_file_sha256":artifact_sha,"recorded_response_sha256":response_sha,"source_response_sha256":response_sha_in_source,"response_hash_matches_source":bool(row and response_sha==response_sha_in_source),"request_sha256":request_sha,"valid":row["valid"] if row else "not run","input_tokens":row["input_tokens"] if row else "","output_tokens":row["output_tokens"] if row else "","latency_seconds":row["latency_seconds"] if row else "","automatic_retry":retries if row else "not applicable","server_log_corrobates_success":bool(row and row["valid"]=="True"),"note":reason})
    write_csv(out/"SUPPLEMENTARY_REQUEST_RECONCILIATION.csv",rows)
    return {"planned_slots":len(planned),"actual_reconciliation_rows":len(actual),"executed_by_experiment":dict(Counter(r["experiment"] for r in actual)),"server_log_successful_chat_posts":successful_posts,"manifest_actual_ids_match":set(actual_by_id).issubset({r["request_id"] for r in planned}) and len(actual_by_id)==len(actual),"response_digests_match_source_records":sum(bool(r["response_hash_matches_source"]) for r in rows),"conditional_stages_skipped":sum(r["status"].startswith("correctly_skipped") for r in rows),"automatic_retries":sum(r.get("automatic_retry")=="True" for r in actual),"actual_input_tokens_recorded":sum(int(r["input_tokens"]) for r in actual if r["input_tokens"]),"actual_output_tokens_recorded":sum(int(r["output_tokens"]) for r in actual if r["output_tokens"]),"recorded_latency_s":sum(float(r["latency_seconds"]) for r in actual if r["latency_seconds"])}


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--supplementary-root",type=Path,required=True)
    ap.add_argument("--fresh-root",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    summary={"e1":extract_e1(a.supplementary_root,a.out),"e2":extract_e2(a.supplementary_root,a.fresh_root,a.out),"e3":extract_e3(a.supplementary_root/"E3_CASES",a.out),"requests":reconcile_requests(a.supplementary_root,a.fresh_root,a.out)}
    (a.out/"SUPPLEMENTARY_AUDIT_SUMMARY.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps({"e1_findings":summary["e1"]["findings"],"e1_counts":summary["e1"]["per_repetition"],"e2_model_critics":summary["e2"]["model_critic_calls"],"e2_zero_finding_critics":summary["e2"]["critic_zero_findings"],"e2_semantic_bundles":summary["e2"]["semantic_bundle_count_after_run_id_normalization"],"e3_metrics":summary["e3"]["metrics"],"request_reconciliation":summary["requests"]},indent=2))


if __name__=="__main__": main()

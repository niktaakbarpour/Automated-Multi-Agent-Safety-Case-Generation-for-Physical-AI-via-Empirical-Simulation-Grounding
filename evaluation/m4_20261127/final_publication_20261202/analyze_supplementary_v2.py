#!/usr/bin/env python3
"""Hardened CPU-only supplementary provenance/scoring audit, evaluator version 2."""
from __future__ import annotations
import argparse,csv,hashlib,json,re,sys
from collections import Counter
from pathlib import Path
PROJECT_ROOT=Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path: sys.path.insert(0,str(PROJECT_ROOT))
import analyze_supplementary as v1
import score_e3_representation_aware_v2 as e3v2
from critic.r1v3 import provenance_for as critic_provenance_for

HEX64=re.compile(r"^[0-9a-f]{64}$")
def valid_digest(x): return isinstance(x,str) and HEX64.fullmatch(x) is not None
def file_sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canonical_hash(x): return v1.canonical_hash(x)
def read(path): return json.loads(Path(path).read_text(encoding="utf-8"))
def safe_path(path):
    value=Path(path).as_posix()
    for root in ("supplementary_gpu_20261201","task8b-execution-retrieved-20261201"):
        marker=root+"/"
        idx=value.find(marker)
        if idx>=0:return value[idx:]
    return Path(path).name
def write_csv(path,rows,fields=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    if fields is None: fields=list(rows[0]) if rows else []
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");w.writeheader();w.writerows(rows)

def validation_status(arg):
    val=arg.get("validation")
    if not isinstance(val,dict): return "missing"
    required={"evidence_references","graph_semantics","input_schema","input_semantics","outcome_backing","output_schema"}
    if not required.issubset(val): return "incomplete"
    if any(val[k]!="passed" for k in required): return "failed"
    if val.get("physical_sufficiency")!="not_assessed": return "unexpected_physical_validation_state"
    return "passed_contract_checks_physical_sufficiency_not_assessed"

def _source_paths(seed,supp,fresh):
    if seed==42:
        return {"argument":fresh/"drafter/DRAFTER_ARGUMENT.json","generation":fresh/"drafter/DRAFTER_GENERATION_REPORT.json","drafter_run":fresh/"drafter/RUN_MANIFEST.json","critic":fresh/"task8b/genuine/first/CRITIC_REPORT_1.json","critic_request":fresh/"task8b/genuine/first/CRITIC_REQUEST_1.json","handoff":None,"run":None,"gate":None}
    d=supp/f"E2/seed{seed}"
    return {"argument":d/"DRAFTER_ARGUMENT.json","generation":d/"DRAFTER_GENERATION_REPORT.json","drafter_run":d/"DRAFTER_REQUEST_REBUILT.json","critic":d/"CRITIC_REPORT_1.json","critic_request":d/"CRITIC_REQUEST_1.json","handoff":d/"HANDOFF_PROVENANCE.json","run":d/"E2_RUN_MANIFEST.json","gate":d/"E2_GATE_STATUS.json"}

def validate_e2_seed(seed,supp,fresh):
    p=_source_paths(seed,supp,fresh)
    arg=read(p["argument"]); gen=read(p["generation"]); critic=read(p["critic"]); creq=read(p["critic_request"])
    bundle=arg.get("argument_bundle")
    if not isinstance(bundle,dict): raise ValueError(f"E2 seed {seed}: missing argument bundle")
    if gen.get("status")!="accepted" or gen.get("model_called") is not True or gen.get("argument_generated") is not True:
        raise ValueError(f"E2 seed {seed}: generation report is not explicitly accepted")
    if arg.get("generation_status")!="accepted": raise ValueError(f"E2 seed {seed}: argument envelope not accepted")
    if not isinstance(gen.get("argument"),dict) or canonical_hash(gen["argument"])!=canonical_hash(arg):
        raise ValueError(f"E2 seed {seed}: argument envelope does not exactly match the saved generation report")
    val=validation_status(arg)
    if not val.startswith("passed_"): raise ValueError(f"E2 seed {seed}: production validation {val}")
    gsha=gen.get("request_sha256"); asha=arg.get("request_sha256")
    if not valid_digest(gsha) or gsha!=asha: raise ValueError(f"E2 seed {seed}: generation/argument request digest mismatch")
    if seed!=42 and canonical_hash(read(p["drafter_run"]))!=gsha:
        raise ValueError(f"E2 seed {seed}: rebuilt Drafter request object does not match request digest")
    comp=gen.get("trace",{}).get("completion",{})
    if comp.get("status")!="ok" or not valid_digest(comp.get("response_sha256")):
        raise ValueError(f"E2 seed {seed}: incomplete raw generation response record")
    raw_text=comp.get("text")
    raw_output_sha=arg.get("generation_provenance",{}).get("raw_output_sha256")
    if not isinstance(raw_text,str) or not valid_digest(raw_output_sha) or hashlib.sha256(raw_text.encode()).hexdigest()!=raw_output_sha:
        raise ValueError(f"E2 seed {seed}: raw Drafter output does not bind to argument provenance")
    bundle_sha=canonical_hash(bundle)
    envelope_sha=canonical_hash(arg)
    run_sha="";run_bundle_sha="";handoff_bundle_sha="";gen_file_match=False;arg_file_match=False
    if p["run"]:
        run=read(p["run"]); hand=read(p["handoff"]);gate=read(p["gate"])
        run_sha=run.get("request_sha256","");run_bundle_sha=run.get("argument_sha256","")
        handoff_bundle_sha=hand.get("original_argument_bundle_sha256","")
        if run.get("status")!="accepted" or run_sha!=gsha: raise ValueError(f"E2 seed {seed}: run manifest status/request binding mismatch")
        if run_bundle_sha!=envelope_sha or handoff_bundle_sha!=bundle_sha: raise ValueError(f"E2 seed {seed}: argument/run/handoff hash binding mismatch")
        if not valid_digest(run.get("generation_report_sha256")) or run.get("generation_report_sha256")!=file_sha(p["generation"]): raise ValueError(f"E2 seed {seed}: generation report manifest digest mismatch")
        if gate.get("critic_report_sha256")!=canonical_hash(critic): raise ValueError(f"E2 seed {seed}: gate critic report digest mismatch")
        if gate.get("review_status")!=critic.get("review_status") or gate.get("criticism_count")!=len(critic.get("criticisms",[])):
            raise ValueError(f"E2 seed {seed}: gate/report outcome mismatch")
        if gate.get("revision")!="not_started" or gate.get("second_critic")!="not_started_unless_approved_revision_accepted":
            raise ValueError(f"E2 seed {seed}: unexpected downstream stage state")
        if canonical_hash(hand.get("drafter_argument"))!=envelope_sha:
            raise ValueError(f"E2 seed {seed}: handoff does not contain exact argument envelope")
    else:
        run=read(p["drafter_run"])
        if run.get("generation_status")!="accepted" or run.get("request_sha256")!=gsha:
            raise ValueError(f"E2 seed {seed}: fresh seed-42 run manifest mismatch")
        artifacts=run.get("artifacts",{})
        gen_file_match=(valid_digest(artifacts.get("generation_report_sha256")) and artifacts.get("generation_report_sha256")==file_sha(p["generation"]))
        arg_file_match=(valid_digest(artifacts.get("argument_sha256")) and artifacts.get("argument_sha256")==file_sha(p["argument"]))
        if not gen_file_match or not arg_file_match:
            raise ValueError(f"E2 seed {seed}: fresh Drafter artifact digests do not bind to files")
        if run.get("raw_output_sha256")!=raw_output_sha or run.get("response_sha256")!=comp.get("response_sha256"):
            raise ValueError(f"E2 seed {seed}: fresh Drafter run response binding mismatch")
        handoff_bundle_sha=bundle_sha
    c_llm=critic.get("llm",{}); c_prov=critic.get("provenance",{})
    c_req_sha=c_llm.get("request_sha256")
    if (critic.get("review_status")!="completed" or critic.get("input_valid") is not True or
        c_llm.get("called") is not True or c_llm.get("ok") is not True):
        raise ValueError(f"E2 seed {seed}: Critic execution not completed/valid/model-backed")
    if not valid_digest(c_req_sha) or c_req_sha!=canonical_hash(creq):
        raise ValueError(f"E2 seed {seed}: exact Critic request hash binding mismatch")
    if c_prov.get("critic_request_sha256")!=c_req_sha or c_prov.get("critic_argument_bundle_sha256")!=bundle_sha:
        raise ValueError(f"E2 seed {seed}: Critic report not bound to exact request and argument")
    if c_prov.get("drafter_request_sha256")!=gsha:
        raise ValueError(f"E2 seed {seed}: Critic's Drafter request provenance mismatch")
    raw_critic=c_llm.get("raw_response"); raw_critic_sha=c_llm.get("response_sha256")
    if not isinstance(raw_critic,str) or not valid_digest(raw_critic_sha) or hashlib.sha256(raw_critic.encode()).hexdigest()!=raw_critic_sha:
        raise ValueError(f"E2 seed {seed}: Critic raw response digest invalid")
    report_gate_sha=canonical_hash(critic)
    critic_report_file_sha=file_sha(p["critic"])
    chain_match=None
    if seed==42:
        chain=read(fresh/"task8b/genuine/CHAIN_SUMMARY_qwen-v2.json")
        chain_match=(chain.get("first_critic",{}).get("report_sha256")==report_gate_sha and
                     chain.get("drafter_generation_report_sha256")==canonical_hash(gen))
    gen_manifest_match=(gen_file_match if seed==42 else valid_digest(run.get("generation_report_sha256")) and run.get("generation_report_sha256")==file_sha(p["generation"]))
    arg_manifest_match=(arg_file_match if seed==42 else valid_digest(run.get("argument_sha256")) and run.get("argument_sha256")==envelope_sha)
    return {"seed":seed,"generation_status":gen["status"],"argument_matches_generation_report":True,"validation_status":val,"generation_report_file_sha256":file_sha(p["generation"]),"generation_report_hash_matches_manifest":gen_manifest_match,"argument_file_sha256":file_sha(p["argument"]),"argument_file_hash_matches_manifest":arg_manifest_match,"argument_envelope_sha256":envelope_sha,"argument_bundle_sha256":bundle_sha,"request_sha256":gsha,"raw_drafter_text_sha256":raw_output_sha,"argument_artifact_matches_run_manifest":arg_manifest_match,"argument_bundle_matches_critic":c_prov.get("critic_argument_bundle_sha256")==bundle_sha,"critic_request_sha256":c_req_sha,"critic_report_canonical_sha256":report_gate_sha,"critic_report_file_sha256":critic_report_file_sha,"critic_report_hash_matches_gate":(gate.get("critic_report_sha256")==report_gate_sha if p["gate"] else None),"critic_report_hash_matches_fresh_chain":chain_match,"critic_model_called":True,"critic_valid":True,"critic_findings":len(critic.get("criticisms",[])),"critic_response_sha256":raw_critic_sha,"argument_source":safe_path(p["argument"]),"generation_source":safe_path(p["generation"]),"critic_source":safe_path(p["critic"])}

def extract_e2_strict(supp,fresh,out):
    rows=[validate_e2_seed(seed,supp,fresh) for seed in (42,43,44,45,46)]
    # Enforce comparable outcome structure but do not treat acceptance as semantic correctness.
    features=[]; bundles=[]
    for row,seed in zip(rows,(42,43,44,45,46)):
        p=_source_paths(seed,supp,fresh);arg=read(p["argument"]);bundle=arg["argument_bundle"]
        f=v1.argument_features(bundle)
        bundles.append(bundle)
        c=read(p["critic"]);llm=c["llm"]
        features.append({**row,"graph_count":f["graph_count"],"object_count":f["object_count"],"node_count":f["node_count"],"edge_count":f["edge_count"],"outcome_labels":";".join(f["distinct_outcome_labels"]),"object_outcomes_all_identical":len(set(f["object_outcomes"].values()))==1,"citation_count":f["citation_count"],"empirical_admission_enabled":f["empirical_admission_enabled"],"safety_claim_verified":f["safety_claim_verified"],"critic_prompt_tokens":llm.get("response",{}).get("usage",{}).get("prompt_tokens"),"critic_completion_tokens":llm.get("response",{}).get("usage",{}).get("completion_tokens"),"critic_runtime_s":llm.get("latency_s"),"argument_file_sha256":file_sha(p["argument"])})
    write_csv(out/"E2_V2_FIVE_RUN_VERIFIED.csv",features)
    pairs=[]
    for i,a in enumerate(range(42,47)):
        for b in range(a+1,47):
            pairs.append({"seed_a":a,"seed_b":b,"exact_argument_bundle_equal":canonical_hash(bundles[a-42])==canonical_hash(bundles[b-42]),"equal_after_removing_provenance_run_id":canonical_hash(v1.strip_run_ids(bundles[a-42]))==canonical_hash(v1.strip_run_ids(bundles[b-42]))})
    write_csv(out/"E2_V2_ARGUMENT_PAIRWISE_EQUALITY.csv",pairs)
    return {"runs":5,"accepted_generations":sum(x["generation_status"]=="accepted" and x["validation_status"].startswith("passed_") for x in features),"model_critic_calls":sum(x["critic_model_called"] for x in features),"critic_valid":sum(x["critic_valid"] for x in features),"all_artifact_bindings_verified":True,"semantic_correctness_not_inferred":True,"features":features,"pairwise":pairs}

def slot_id(row):
    exp,call=row["experiment"],row["call_ref"]
    if exp=="E1":
        m=re.fullmatch(r"rep([1-3])",call)
        if not m: raise ValueError("unexpected E1 call reference")
        return f"E1_SECOND_CRITIC_{m.group(1)}"
    if exp=="E2":
        m=re.fullmatch(r"seed(4[3-6])-(drafter|critic)",call)
        if not m: raise ValueError("unexpected E2 call reference")
        return f"E2_{'DRAFTER' if m.group(2)=='drafter' else 'FIRST_CRITIC'}_{m.group(1)}"
    if exp=="E3":
        m=re.fullmatch(r"([A-Z_]+)-rep([1-3])",call)
        if not m: raise ValueError("unexpected E3 call reference")
        return f"E3_{m.group(1)}_REP{m.group(2)}"
    raise ValueError("unexpected experiment")

def actual_record(pid,supp,fresh):
    if pid.startswith("E1_"):
        i=pid.rsplit("_",1)[1];p=supp/f"E1/second_critic_rep{i}/CRITIC_REPORT_2_MODEL.json";d=read(p);llm=d.get("llm",{});raw=llm.get("raw_response");completion_sha=llm.get("response_sha256");req_sha=llm.get("request_sha256");source_path=safe_path(p)
        return p,d,raw,completion_sha,req_sha,source_path,"critic_raw_text"
    if pid.startswith("E2_DRAFTER_"):
        seed=int(pid.rsplit("_",1)[1]);p=(fresh/"drafter/DRAFTER_GENERATION_REPORT.json") if seed==42 else supp/f"E2/seed{seed}/DRAFTER_GENERATION_REPORT.json";d=read(p);c=d.get("trace",{}).get("completion",{});raw=c.get("text");completion_sha=c.get("response_sha256");req_sha=d.get("request_sha256");source_path=safe_path(p)
        return p,d,raw,completion_sha,req_sha,source_path,"drafter_completion_trace"
    if pid.startswith("E2_FIRST_CRITIC_"):
        seed=int(pid.rsplit("_",1)[1]);p=(fresh/"task8b/genuine/first/CRITIC_REPORT_1.json") if seed==42 else supp/f"E2/seed{seed}/CRITIC_REPORT_1.json";d=read(p);llm=d["llm"];raw=llm.get("raw_response");completion_sha=llm.get("response_sha256");req_sha=llm.get("request_sha256");source_path=safe_path(p)
        return p,d,raw,completion_sha,req_sha,source_path,"critic_raw_text"
    m=re.fullmatch(r"E3_(.+)_REP([1-3])",pid)
    if m:
        p=supp/f"E3_CASES/{m.group(1)}/RESPONSE_REP{m.group(2)}.json";d=read(p);llm=d["llm"];raw=llm.get("raw_response");completion_sha=llm.get("response_sha256");req_sha=llm.get("request_sha256");source_path=safe_path(p)
        return p,d,raw,completion_sha,req_sha,source_path,"critic_raw_text"
    raise ValueError("unknown actual request ID")

def verify_conditional_execution(pid, plan, supp, fresh, request_sha):
    """Verify that an executed conditional slot met its recorded prerequisite."""
    planned=plan.get("status_before_run","")
    if pid.startswith("E1_"):
        if not planned.startswith("eligible-if-deterministic-revision-accepted"):
            raise ValueError(f"unexpected E1 planned condition for {pid}: {planned}")
        d=supp/"E1/deterministic-template"
        run=read(d/"RUN_MANIFEST.json"); rev=read(d/"REVISION_RESULT.json")
        first=read(d/"CRITIC_REPORT_1.json"); approvals=read(supp/"E1/APPROVALS.json")
        first_hash=canonical_hash(first)
        approved=[x for x in approvals if x.get("decision")=="approved" and x.get("critic_report_sha256")==first_hash]
        if rev.get("status")!="revised" or not approved or first.get("review_status")!="completed" or first.get("llm",{}).get("called") is not True or first.get("llm",{}).get("ok") is not True:
            raise ValueError(f"E1 conditional request prerequisite not verified: {pid}")
        bundle=read(d/"REVISED_ARGUMENT.json")
        bundle_obj=bundle.get("argument_bundle",bundle)
        expected_bundle=canonical_hash(bundle_obj)
        rep=int(pid.rsplit("_",1)[1]);report=read(supp/f"E1/second_critic_rep{rep}/CRITIC_REPORT_2_MODEL.json")
        if report.get("provenance",{}).get("critic_argument_bundle_sha256")!=expected_bundle:
            raise ValueError(f"E1 second Critic argument binding mismatch: {pid}")
        # The per-repetition serialized request object was not retained. Keep this limitation explicit.
        return {"upstream_condition_verified":True,"exact_request_object_retained":False,"request_binding_level":"report request hash + exact revised-argument bundle hash; request object not retained"}
    if pid.startswith("E2_FIRST_CRITIC_"):
        seed=int(pid.rsplit("_",1)[1])
        if planned!="conditional-on-Drafter-accepted": raise ValueError(f"unexpected E2 Critic plan for {pid}")
        row=validate_e2_seed(seed,supp,fresh)
        if row["generation_status"]!="accepted" or not row["critic_valid"]:
            raise ValueError(f"E2 Critic conditional prerequisite not verified: {pid}")
        req=read(supp/f"E2/seed{seed}/CRITIC_REQUEST_1.json")
        if canonical_hash(req)!=request_sha: raise ValueError(f"E2 exact request object mismatch: {pid}")
        return {"upstream_condition_verified":True,"exact_request_object_retained":True,"request_binding_level":"exact request object, argument bundle, and response"}
    if pid.startswith("E3_"):
        if planned!="eligible-after-CPU-validation": raise ValueError(f"unexpected E3 planned condition for {pid}: {planned}")
        m=re.fullmatch(r"E3_(.+)_REP([1-3])",pid);case=m.group(1)
        d=supp/f"E3_CASES/{case}"
        manifest=read(d/"CASE_MANIFEST.json");req=read(d/"CRITIC_REQUEST.json")
        if manifest.get("cpu_input_valid") is not True or canonical_hash(req)!=request_sha or manifest.get("critic_request_sha256")!=request_sha:
            raise ValueError(f"E3 CPU/request prerequisite mismatch: {pid}")
        report=read(d/f"RESPONSE_REP{m.group(2)}.json")
        expected_provenance=critic_provenance_for(req)
        if report.get("provenance")!=expected_provenance or report.get("llm",{}).get("request_sha256")!=request_sha:
            raise ValueError(f"E3 exact Critic request/argument provenance mismatch: {pid}")
        return {"upstream_condition_verified":True,"exact_request_object_retained":True,"request_binding_level":"exact saved request object and case CPU validation"}
    raise ValueError(f"unrecognized conditional execution: {pid}")

def conditional_skip(pid,supp):
    m=re.fullmatch(r"E2_(REVISION|SECOND_CRITIC)_(4[3-6])",pid)
    if not m:return None
    stage,seed=m.group(1),m.group(2);d=supp/f"E2/seed{seed}"
    arg=read(d/"DRAFTER_ARGUMENT.json"); critic=read(d/"CRITIC_REPORT_1.json");gate=read(d/"E2_GATE_STATUS.json")
    if stage=="REVISION":
        valid=(arg.get("generation_status")=="accepted" and validation_status(arg).startswith("passed_") and critic.get("review_status")=="completed" and critic.get("input_valid") is True and critic.get("llm",{}).get("called") is True and critic.get("llm",{}).get("ok") is True and len(critic.get("criticisms",[]))==0 and gate.get("revision")=="not_started" and gate.get("human_gate")=="not_required")
        return ("skipped_no_actionable_valid_first_critic" if valid else "unresolved_conditional_prerequisite", "actual validated first-Critic report and E2 gate" if valid else "first Critic/gate did not prove skip")
    valid=(gate.get("revision")=="not_started" and not (d/"REVISION_RESULT.json").exists() and gate.get("second_critic")=="not_started_unless_approved_revision_accepted")
    return ("skipped_no_accepted_revision" if valid else "unresolved_conditional_prerequisite", "actual E2 gate and absence of accepted revision output" if valid else "second-Critic precondition not verified")

def reconcile_v2(supp,fresh,out):
    with (supp/"REQUEST_MANIFEST.csv").open(newline="",encoding="utf-8") as f:planned=list(csv.DictReader(f))
    with (supp/"tables/REQUEST_EXECUTION_RECONCILIATION.csv").open(newline="",encoding="utf-8") as f:actual=list(csv.DictReader(f))
    planned_ids=[x["request_id"] for x in planned]
    if len(planned_ids)!=len(set(planned_ids)): raise ValueError("duplicate request IDs in plan")
    actual_ids=[]; actual_map={}; mapping_errors=[]
    for row in actual:
        pid=slot_id(row);actual_ids.append(pid)
        if pid in actual_map: mapping_errors.append("duplicate_actual:"+pid)
        actual_map[pid]=row
    if mapping_errors: raise ValueError(";".join(mapping_errors))
    unexpected=sorted(set(actual_ids)-set(planned_ids)); missing=[x for x in planned_ids if x not in actual_map]
    if unexpected: raise ValueError("unexpected executed request IDs:"+repr(unexpected))
    log=(supp/"server/VLLM_SERVER.log").read_text(errors="ignore")
    log_posts=log.count('POST /v1/chat/completions HTTP/1.1" 200 OK')
    rows=[]; errors=[]
    for plan in planned:
        pid=plan["request_id"]; act=actual_map.get(pid); status="not_executed"
        reason=""; raw_src=report_src=projection_src="";recorded_completion_sha="";actual_completion_sha="";request_sha="";artifact_sha="";source_sha="";digest_match=False; valid=False; raw_text_sha=""; raw_completion_sha_match=False;upstream="";server_agg=False;path_match=None
        if act:
            p,doc,raw,actual_completion_sha,request_sha,report_src,kind=actual_record(pid,supp,fresh)
            recorded_completion_sha=act.get("response_sha256","")
            recorded_request_sha=act.get("request_sha256","")
            request_ok=valid_digest(request_sha) and (not recorded_request_sha or (valid_digest(recorded_request_sha) and recorded_request_sha==request_sha))
            if pid.startswith("E2_DRAFTER_"):
                seed=int(pid.rsplit("_",1)[1])
                if plan.get("status_before_run")!="planned": raise ValueError(f"unexpected E2 Drafter plan for {pid}")
                if seed==42:
                    conditional_audit={"upstream_condition_verified":True,"exact_request_object_retained":False,"request_binding_level":"report/run request digest; serialized request object not retained"}
                else:
                    req=read(supp/f"E2/seed{seed}/DRAFTER_REQUEST_REBUILT.json")
                    if canonical_hash(req)!=request_sha: raise ValueError(f"E2 Drafter request object mismatch: {pid}")
                    conditional_audit={"upstream_condition_verified":True,"exact_request_object_retained":True,"request_binding_level":"exact saved Drafter request object"}
            elif plan.get("status_before_run","").startswith(("eligible-","conditional-")):
                conditional_audit=verify_conditional_execution(pid,plan,supp,fresh,request_sha)
            else:
                conditional_audit={"upstream_condition_verified":True,"exact_request_object_retained":None,"request_binding_level":"unconditional planned request"}
            # E3's execution table stores the canonical report-artifact SHA in its response_sha256 column,
            # not the model completion digest; expose those levels separately.
            if pid.startswith("E3_"):
                exsum=read(supp/"E3_CASES/E3_EXECUTION_SUMMARY.json")
                case=re.fullmatch(r"E3_(.+)_REP([1-3])",pid).group(1);rep=int(re.fullmatch(r"E3_(.+)_REP([1-3])",pid).group(2))
                result=next((x for x in exsum["results"] if x["case_id"]==case and x["repetition"]==rep),None)
                if result is None: raise ValueError("E3 request missing from execution summary")
                artifact_sha=file_sha(p);source_sha=result.get("response_sha256","");digest_match=valid_digest(source_sha) and artifact_sha==source_sha
                recorded_artifact_sha=recorded_completion_sha
                path_field=act.get("raw_response_or_report","");path_match=(path_field==str(Path("E3_CASES")/case/f"RESPONSE_REP{rep}.json"))
                projection_src=safe_path(supp/"E3_CASES"/case/f"RESULT_REP{rep}.json")
                report_recorded_as_completion=False
                raw_text_sha=hashlib.sha256(raw.encode()).hexdigest() if isinstance(raw,str) else ""
                raw_completion_sha_match=valid_digest(actual_completion_sha) and raw_text_sha==actual_completion_sha
                if result.get("request_sha256")!=request_sha or (recorded_request_sha and recorded_request_sha!=request_sha): request_ok=False
                valid=(act.get("valid")=="True" and doc.get("review_status")=="completed" and doc.get("llm",{}).get("ok") is True and raw_completion_sha_match and request_ok and digest_match)
                status="completed_verified" if valid else "integrity_mismatch"
                note="Execution record response_sha256 is RESPONSE_REP artifact hash, not model completion hash; RESULT_REP path field is a derived projection. Raw model completion digest is independently checked from report.llm.raw_response. Server log corroborates aggregate request count only."
            else:
                raw_text_sha=hashlib.sha256(raw.encode()).hexdigest() if isinstance(raw,str) else ""
                if pid.startswith("E2_DRAFTER_"):
                    # completion.response_sha is bound by saved generation trace; raw Drafter output text has its own digest.
                    seed=int(pid.rsplit("_",1)[1]);argp=(fresh/"drafter/DRAFTER_ARGUMENT.json") if seed==42 else supp/f"E2/seed{seed}/DRAFTER_ARGUMENT.json";arg=read(argp)
                    source_sha=doc.get("trace",{}).get("completion",{}).get("response_sha256","")
                    artifact_sha=file_sha(p);digest_match=valid_digest(source_sha) and recorded_completion_sha==source_sha
                    raw_output_sha=arg.get("generation_provenance",{}).get("raw_output_sha256","")
                    raw_completion_sha_match=valid_digest(raw_output_sha) and raw_text_sha==raw_output_sha
                    projection_src=safe_path(argp)
                    report_recorded_as_completion=True
                    valid=(act.get("valid")=="True" and doc.get("status")=="accepted" and doc.get("model_called") is True and doc.get("argument_generated") is True and digest_match and raw_completion_sha_match and request_ok)
                    note="Completion trace response digest reconciled; raw generated text separately binds to argument generation_provenance. Token usage unavailable."
                else:
                    llm=doc["llm"];artifact_sha=file_sha(p);source_sha=llm.get("response_sha256","")
                    digest_match=valid_digest(source_sha) and valid_digest(recorded_completion_sha) and source_sha==recorded_completion_sha and raw_text_sha==source_sha
                    raw_completion_sha_match=valid_digest(source_sha) and raw_text_sha==source_sha
                    request_ok=request_ok and valid_digest(llm.get("request_sha256")) and llm.get("request_sha256")==request_sha
                    valid=(act.get("valid")=="True" and llm.get("called") is True and llm.get("ok") is True and digest_match and request_ok)
                    report_recorded_as_completion=True
                    note="Raw model completion string hash, report digest and request hash verified; server log corroborates aggregate request count only."
                status="completed_verified" if valid else "integrity_mismatch"
                path_match=(act.get("raw_response_or_report")==str(Path(report_src.replace("supplementary_gpu_20261201/", ""))))
                if pid.startswith("E1_"):
                    path_match=(act.get("raw_response_or_report")==str(Path(report_src).relative_to("supplementary_gpu_20261201")))
                    projection_src=""
                elif pid.startswith("E2_"):
                    path_match=None # reconciliation rows vary between CLI log and report source; corrected source path is recorded explicitly.
                    if "FIRST_CRITIC" in pid: projection_src=""
            if not request_ok: raise ValueError(f"invalid request digest for {pid}")
            if not digest_match: errors.append("response_artifact_digest_mismatch:"+pid)
            if not valid: errors.append("request_record_invalid:"+pid)
            server_agg=True # one aggregate-log success is not used as request identity evidence
            completion_verified=digest_match if pid.startswith("E2_DRAFTER_") else raw_completion_sha_match
            # E2 Drafter transport-response digest is checked against the generation report/run record;
            # the extracted text has a separate request-bound raw_output digest.
            rows.append({"request_id":pid,"experiment":plan["experiment"],"planned_condition":plan["status_before_run"],"seed":plan.get("sampling_seed"),"status":status,**conditional_audit,"raw_response_report_source":safe_path(p),"scored_projection_source":projection_src,"request_sha256":request_sha,"actual_model_completion_sha256":actual_completion_sha,"recorded_execution_sha256":recorded_completion_sha,"raw_text_sha256":raw_text_sha,"model_completion_digest_verified":completion_verified,"raw_text_digest_verified":raw_completion_sha_match,"execution_record_artifact_digest":source_sha,"source_artifact_sha256":artifact_sha,"execution_artifact_digest_verified":digest_match,"planned_path_field_matches_correct_source":path_match,"execution_row_path_field":act.get("raw_response_or_report"),"valid_call_record":valid,"input_tokens":act.get("input_tokens"),"output_tokens":act.get("output_tokens"),"latency_seconds":act.get("latency_seconds"),"automatic_retry":act.get("automatic_retry"),"server_log_aggregate_corroboration":True,"note":note})
        else:
            skip=conditional_skip(pid,supp)
            if skip:
                status,reason=skip
            else:
                status="missing_unconditional_request" if not plan["status_before_run"].startswith("conditional-") else "conditional_state_unresolved"
                if status=="missing_unconditional_request": errors.append("missing_unconditional:"+pid)
                if status=="conditional_state_unresolved": errors.append("conditional_unresolved:"+pid)
            rows.append({"request_id":pid,"experiment":plan["experiment"],"planned_condition":plan["status_before_run"],"seed":plan.get("sampling_seed"),"status":status,"skip_reason_from_recorded_upstream":reason,"server_log_aggregate_corroboration":False,"note":"No request was executed for this slot."})
    if missing and any(not conditional_skip(pid,supp) for pid in missing): errors.append("missing_ids_unresolved")
    if log_posts!=len(actual): errors.append("server_aggregate_post_count_mismatch")
    write_csv(out/"SUPPLEMENTARY_REQUEST_RECONCILIATION_V2.csv",rows)
    counts=Counter(r["experiment"] for r in actual)
    completed=[r for r in rows if r.get("status")=="completed_verified"]
    summary={"planned_slots":len(planned),"actual_rows":len(actual),"actual_unique_mapped_request_ids":len(set(actual_ids)),"duplicate_actual_ids":0,"unexpected_ids":unexpected,"missing_planned_ids":missing,"actual_by_experiment":dict(counts),"conditional_skips_derived_from_recorded_outcomes":sum(r["status"].startswith("skipped_") for r in rows),"actual_post_count_in_server_log":log_posts,"server_log_role":"aggregate successful POST count only; not per-request identity verification","all_executed_model_completions_have_valid_recorded_response_digest":all(r.get("model_completion_digest_verified",False) for r in completed),"all_execution_artifact_digests_match_correct_artifact_level":all(r.get("execution_artifact_digest_verified",False) for r in completed),"exact_request_object_retained_count":sum(r.get("exact_request_object_retained") is True for r in completed),"request_object_binding_gaps":[r["request_id"] for r in completed if r.get("exact_request_object_retained") is False],"e1_argument_binding_checked_against_exact_revised_bundle":all(r.get("upstream_condition_verified") for r in completed if r["experiment"]=="E1"),"errors":errors}
    (out/"SUPPLEMENTARY_REQUEST_AUDIT_V2.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    if errors: raise ValueError("request reconciliation integrity errors: "+";".join(errors))
    return summary

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--supplementary-root',type=Path,required=True);ap.add_argument('--fresh-root',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    e1=v1.extract_e1(a.supplementary_root,a.out)
    e2=extract_e2_strict(a.supplementary_root,a.fresh_root,a.out)
    e3=e3v2.score_e3(a.supplementary_root/'E3_CASES',a.out)
    requests=reconcile_v2(a.supplementary_root,a.fresh_root,a.out)
    summary={"evaluator":"supplementary audit evaluator v2","E1":e1,"E2":e2,"E3":e3,"requests":requests}
    (a.out/"SUPPLEMENTARY_AUDIT_SUMMARY_V2.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps({"E2_verified":e2["accepted_generations"],"E3":e3["metrics"],"request_audit":requests},indent=2))
if __name__=='__main__':main()

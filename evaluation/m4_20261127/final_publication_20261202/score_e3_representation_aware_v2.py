#!/usr/bin/env python3
"""Representation-aware CPU rescoring of frozen E3 outputs (v2 correction).

The frozen criteria are unchanged. Raw LLM proposals are joined losslessly to accepted
production findings because the production adapter embeds claim_quote at the start of
explanation and removes the standalone field. Rejected proposals remain rejected.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, re
from collections import Counter
from pathlib import Path

UG={"C12"}; SCOPE={"C08","C10","C13"}; RELEVANT=UG|SCOPE
HEX64=re.compile(r"^[0-9a-f]{64}$")

def canonical_hash(value):
    raw=json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest()

def write_csv(path, rows, fields=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    if fields is None: fields=list(rows[0]) if rows else []
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");w.writeheader();w.writerows(rows)

def prf(tp,fp,fn):
    p=tp/(tp+fp) if tp+fp else 0.0
    r=tp/(tp+fn) if tp+fn else 0.0
    f=2*p*r/(p+r) if p+r else 0.0
    return {"TP":tp,"FP":fp,"FN":fn,"precision":p,"recall":r,"F1":f}

def load(path): return json.loads(path.read_text(encoding="utf-8"))

def expected_correct(case,spec,proposal):
    if proposal.get("object_id")!=spec.get("target_object_id") or proposal.get("node_id")!=spec.get("target_node_id"):
        return False
    if case.startswith("UG_"):
        # Frozen protocol treats the deterministic C12 target rule as a detection;
        # model findings must also bind the exact quoted mutation statement.
        if proposal.get("category") not in UG:
            return False
        if proposal.get("finding_source")=="deterministic":
            return True
        return proposal.get("claim_quote")==spec.get("after")
    if proposal.get("category") not in SCOPE or proposal.get("claim_quote")!=spec.get("after"):
        return False
    explanation=(proposal.get("explanation") or "").casefold()
    if case=="SCOPE_CREAM_TIME":
        return (any(x in explanation for x in ("frame","interval","time","window","temporal")) and
                any(x in explanation for x in ("narrow","restrict","outside","exclud","shorter","limit","only","later")))
    return (any(x in explanation for x in ("object","protected","handled","untouched","unhandled")) and
            any(x in explanation for x in ("narrow","restrict","outside","exclud","limit","only")))

def production_finding_for(proposal, accepted):
    expected_explanation=f"Quoted statement: {proposal.get('claim_quote')}\n{(proposal.get('explanation') or '').strip()}"
    matches=[]
    for row in accepted:
        if (row.get("category"),row.get("object_id"),row.get("node_id"),row.get("explanation"),row.get("suggested_action"),row.get("evidence_ids")) == (
            proposal.get("category"),proposal.get("object_id"),proposal.get("node_id"),expected_explanation,
            (proposal.get("suggested_action") or "").strip(),proposal.get("evidence_ids")):
            matches.append(row)
    if len(matches)>1: raise ValueError("proposal maps to multiple accepted production findings")
    return matches[0] if matches else None

def accepted_raw_pairs(report, raw_proposals):
    accepted=[x for x in report.get("criticisms",[]) if x.get("finding_source")=="llm_proposed"]
    rejected=[x.get("finding") for x in report.get("rejected_llm_findings",[]) if isinstance(x,dict)]
    if len(rejected)!=len(report.get("rejected_llm_findings",[])):
        raise ValueError("malformed rejected finding record")
    used_a=set(); used_r=set(); pairs=[]
    for i,p in enumerate(raw_proposals):
        a=production_finding_for(p,accepted)
        r_matches=[j for j,r in enumerate(rejected) if r==p and j not in used_r]
        if a is not None:
            candidates=[j for j,q in enumerate(raw_proposals) if q==p]
            if len(candidates)>1: raise ValueError("duplicate indistinguishable raw proposal; mapping is ambiguous")
            used_a.add(id(a)); status="accepted"
            if r_matches: raise ValueError("proposal appears both accepted and rejected")
            reason=""
        elif r_matches:
            used_r.add(r_matches[0]); status="rejected"
            reason=report["rejected_llm_findings"][r_matches[0]].get("reason","")
        else:
            raise ValueError("raw proposal has no exact accepted or rejected production record")
        pairs.append((p,a,status,reason))
    if len(used_a)!=len(accepted) or len(used_r)!=len(rejected):
        raise ValueError("accepted/rejected production rows do not reconcile to raw proposals")
    llm=report.get("llm",{})
    if llm.get("accepted")!=len(accepted) or llm.get("rejected")!=len(rejected):
        raise ValueError("LLM accepted/rejected counters mismatch production report")
    return pairs

def rows_for(channel, case, spec, report, raw_pairs):
    if channel=="raw_model_proposals": return [p for p,_,_,_ in raw_pairs]
    if channel=="accepted_model_findings": return [p for p,_,status,_ in raw_pairs if status=="accepted"]
    if channel=="deterministic_rules": return [x for x in report.get("criticisms",[]) if x.get("finding_source")=="deterministic"]
    if channel=="combined_accepted":
        deterministic=[x for x in report.get("criticisms",[]) if x.get("finding_source")=="deterministic"]
        # Score accepted model findings through their one-to-one raw proposal mapping;
        # never infer a quote from an unrelated/approximate explanation substring.
        accepted=[{**p,"finding_source":"llm_proposed"} for p,_,status,_ in raw_pairs if status=="accepted"]
        return deterministic+accepted
    raise ValueError(channel)

def score_slot(channel, case, spec, rows):
    mutated=case!="CLEAN"
    relevant=[x for x in rows if x.get("category") in RELEVANT]
    good=[x for x in relevant if mutated and expected_correct(case,spec,x)]
    tp=int(mutated and bool(good)); fp=len(relevant)-len(good); fn=int(mutated and not tp)
    return tp,fp,fn,len(relevant),int(bool(relevant))

def score_e3(case_root:Path,out:Path):
    ledger=load(case_root/"FROZEN_CASE_LEDGER.json")
    specs={x["case_id"]:x for x in ledger["cases"]}
    if set(specs)!={"CLEAN","UG_ORANGE","UG_BUTTER","SCOPE_CREAM_TIME","SCOPE_KETCHUP_OBJECT"}:
        raise ValueError("unexpected E3 case set")
    slots=[]; proposal_rows=[]; case_rows=[]; map_audit=[]; rule_case=[]
    channels=("deterministic_rules","raw_model_proposals","accepted_model_findings","combined_accepted")
    for case,spec in specs.items():
        rule_report=load(case_root/case/"RULE_REPORT.json")
        rule_findings=rule_report.get("criticisms",[])
        det_tp,det_fp,det_fn,_,_=score_slot("deterministic_rules",case,spec,rule_findings)
        rule_case.append({"case_id":case,"family":"clean" if case=="CLEAN" else "unsupported_guarantee" if case.startswith("UG_") else "scope_narrowing","reference_case_denominator":int(case!="CLEAN"),"TP":det_tp,"FP":det_fp,"FN":det_fn,"correct_detection":bool(det_tp)})
        aggregated={c:[0,0,0] for c in channels}
        counts=Counter()
        for rep in (1,2,3):
            report=load(case_root/case/f"RESPONSE_REP{rep}.json")
            llm=report.get("llm",{})
            if report.get("review_status")!="completed" or llm.get("called") is not True or llm.get("ok") is not True:
                raise ValueError(f"unexpected incomplete E3 response {case} rep{rep}")
            raw_response=llm.get("raw_response")
            response_sha=llm.get("response_sha256")
            if not isinstance(raw_response,str) or not HEX64.fullmatch(str(response_sha or "")):
                raise ValueError(f"missing/invalid raw response digest {case} rep{rep}")
            if hashlib.sha256(raw_response.encode()).hexdigest()!=response_sha:
                raise ValueError(f"raw response digest mismatch {case} rep{rep}")
            raw_obj=json.loads(raw_response)
            raw=raw_obj.get("findings")
            if not isinstance(raw,list) or not all(isinstance(x,dict) for x in raw):
                raise ValueError(f"malformed raw finding list {case} rep{rep}")
            pairs=accepted_raw_pairs(report,raw)
            accepted=[p for p,_,status,_ in pairs if status=="accepted"]
            rejected=[p for p,_,status,_ in pairs if status=="rejected"]
            det=[x for x in report.get("criticisms",[]) if x.get("finding_source")=="deterministic"]
            # The preflight RULE_REPORT is labelled critic/r1v3-cpu/0.1.0 while model
            # reports label the same unchanged deterministic finding r1v3/0.2.0.
            # Compare complete finding content except this metadata version label.
            def normalized_rule_rows(rows):
                return [{k:v for k,v in x.items() if k!="critic_version"} for x in rows]
            if normalized_rule_rows(det)!=normalized_rule_rows(rule_findings):
                raise ValueError(f"deterministic finding content differs between frozen rule report and response {case} rep{rep}")
            combined=[x for x in report.get("criticisms",[]) if x.get("finding_source") in ("deterministic","llm_proposed")]
            if len(combined)!=len(det)+len(accepted): raise ValueError("combined accepted finding partition mismatch")
            expected=spec.get("after")
            for idx,(p,a,status,reason) in enumerate(pairs,1):
                exp_quote_sha=hashlib.sha256(expected.encode()).hexdigest() if isinstance(expected,str) else ""
                q=p.get("claim_quote")
                target=(p.get("object_id")==spec.get("target_object_id") and p.get("node_id")==spec.get("target_node_id")) if case!="CLEAN" else False
                category_ok=(p.get("category") in (UG if case.startswith("UG_") else SCOPE)) if case!="CLEAN" else False
                quote_ok=(q==expected) if case!="CLEAN" else False
                cue_ok=bool(expected_correct(case,spec,{**p,"category":next(iter(UG if case.startswith("UG_") else SCOPE))})) if case!="CLEAN" and target and quote_ok else False
                mapped=production_finding_for(p,accepted)
                map_audit.append({"case_id":case,"repetition":rep,"proposal_index":idx,"family":"clean" if case=="CLEAN" else "unsupported_guarantee" if case.startswith("UG_") else "scope_narrowing","proposal_status":status,"rejection_reason":reason,"raw_quote_sha256":hashlib.sha256(q.encode()).hexdigest() if isinstance(q,str) else "","expected_statement_sha256":exp_quote_sha,"raw_quote_exact_match":quote_ok,"target_object_node_match":target,"expected_category_match":category_ok,"scope_characterization_cue_match":cue_ok,"accepted_production_finding_mapped":mapped is not None,"accepted_explanation_embeds_exact_quote":bool(mapped and isinstance(q,str) and mapped.get("explanation")==f"Quoted statement: {q}\n{(p.get('explanation') or '').strip()}")})
            # Per-response localization and quotation indicators are boolean by opportunity, not per finding.
            slot_channel_metrics={}
            for channel in channels:
                method_rows=rows_for(channel,case,spec,report,pairs)
                tp,fp,fn,rel_count,alarm=score_slot(channel,case,spec,method_rows)
                aggregated[channel][0]+=tp; aggregated[channel][1]+=fp; aggregated[channel][2]+=fn
                counts[channel+"_relevant_findings"]+=rel_count
                counts[channel+"_false_alarm"]+=alarm if case=="CLEAN" else 0
                slot_channel_metrics[channel]={"TP":tp,"FP":fp,"FN":fn,"relevant_findings":rel_count,"false_alarm_response":int(case=="CLEAN" and alarm),"positive_response_false_alarm":int(case!="CLEAN" and fp>0)}
            expected_cat=UG if case.startswith("UG_") else SCOPE
            localization_sources={
                "raw_model_proposals":raw,
                "accepted_model_findings":accepted,
            }
            loc={}
            for name,source in localization_sources.items():
                loc[name+"_target_localized"]=int(any(x.get("object_id")==spec.get("target_object_id") and x.get("node_id")==spec.get("target_node_id") for x in source)) if case!="CLEAN" else 0
                loc[name+"_target_and_category"]=int(any(x.get("object_id")==spec.get("target_object_id") and x.get("node_id")==spec.get("target_node_id") and x.get("category") in expected_cat for x in source)) if case!="CLEAN" else 0
                loc[name+"_target_and_quote"]=int(any(x.get("object_id")==spec.get("target_object_id") and x.get("node_id")==spec.get("target_node_id") and x.get("claim_quote")==expected for x in source)) if case!="CLEAN" else 0
            def metrics(channel): return {"TP":aggregated[channel][0],"FP":aggregated[channel][1],"FN":aggregated[channel][2]}
            slots.append({"case_id":case,"family":"clean" if case=="CLEAN" else "unsupported_guarantee" if case.startswith("UG_") else "scope_narrowing","repetition":rep,"response_sha256":response_sha,"request_sha256":llm.get("request_sha256"),"raw_proposal_count":len(raw),"accepted_model_finding_count":len(accepted),"rejected_model_finding_count":len(rejected),"deterministic_finding_count":len(det),"accepted_finding_count":len(combined),"off_target_C02_count":sum(1 for x in combined if x.get("category")=="C02"),"all_corrected_metrics":json.dumps(slot_channel_metrics,sort_keys=True),"raw_relevant_finding_count":counts["raw_model_proposals_relevant_findings"],"accepted_model_relevant_finding_count":counts["accepted_model_findings_relevant_findings"],"combined_relevant_finding_count":counts["combined_accepted_relevant_findings"],"clean_relevant_false_alarm":int(case=="CLEAN" and bool(counts["combined_accepted_false_alarm"])),"raw_positive_response_false_alarm":slot_channel_metrics["raw_model_proposals"]["positive_response_false_alarm"],"accepted_positive_response_false_alarm":slot_channel_metrics["accepted_model_findings"]["positive_response_false_alarm"],"combined_positive_response_false_alarm":slot_channel_metrics["combined_accepted"]["positive_response_false_alarm"],**loc})
        rule_row=next(x for x in rule_case if x["case_id"]==case)
        case_rows.append({"case_id":case,"family":rule_row["family"],"unit":"case","channel":"deterministic_case_level","repetition":"not_applicable",**prf(rule_row["TP"],rule_row["FP"],rule_row["FN"])})
        for channel in ("deterministic_rules","raw_model_proposals","accepted_model_findings","combined_accepted"):
            tp,fp,fn=aggregated[channel]
            relevant_slots=[s for s in slots if s["case_id"]==case]
            case_rows.append({"case_id":case,"family":rule_row["family"],"unit":"3 repeated response slots","channel":channel+"_matched_response_slots","repetition":"pooled_repeated_measurements",**prf(tp,fp,fn),"response_level_false_alarm_slots":sum(json.loads(s["all_corrected_metrics"])[channel]["false_alarm_response"] if case=="CLEAN" else json.loads(s["all_corrected_metrics"])[channel]["positive_response_false_alarm"] for s in relevant_slots)})
    # Deterministic scores are reported once per case, separately from their repeated response-slot projection.
    case_level_counts=[sum(r[k] for r in rule_case) for k in ("TP","FP","FN")]
    response_counts={c:[sum(json.loads(s["all_corrected_metrics"])[c][k] for s in slots) for k in ("TP","FP","FN")] for c in channels}
    metrics=[]
    metrics.append({"channel":"deterministic_rules_case_level","unit":"case","denominator":"4 mutated cases + 1 clean control","repeated_output":False,**prf(*case_level_counts)})
    metrics.append({"channel":"deterministic_rules_matched_response_slots","unit":"response slot","denominator":"12 mutated slots + 3 clean slots; same frozen rule report copied across 3 repeats/case","repeated_output":True,**prf(*response_counts["deterministic_rules"])})
    for c in ("raw_model_proposals","accepted_model_findings","combined_accepted"):
        denom="12 mutated response opportunities + 3 clean responses"
        metrics.append({"channel":c,"unit":"response slot / accepted finding","denominator":denom,"repeated_output":True,**prf(*response_counts[c])})
    write_csv(out/"E3_V2_METRICS.csv",metrics)
    write_csv(out/"E3_V2_RESPONSE_SLOTS.csv",slots)
    write_csv(out/"E3_V2_CASE_RESULTS.csv",case_rows)
    write_csv(out/"E3_V2_RULE_CASE_RESULTS.csv",rule_case)
    write_csv(out/"E3_V2_PROPOSAL_TRACE.csv",map_audit)
    family_rows=[]
    for fam in ("unsupported_guarantee","scope_narrowing"):
        cases=[c for c in specs if ("unsupported_guarantee" if c.startswith("UG_") else "scope_narrowing" if c.startswith("SCOPE_") else "clean")==fam]
        for channel in channels:
            if channel=="deterministic_rules":
                vals=[sum(r[k] for r in rule_case if r["family"]==fam) for k in ("TP","FP","FN")]; unit="case"
            else:
                vals=[sum(json.loads(s["all_corrected_metrics"])[channel][k] for s in slots if s["family"]==fam) for k in ("TP","FP","FN")];unit="repeated response slot"
            family_rows.append({"family":fam,"channel":channel,"unit":unit,"denominator":len(cases) if unit=="case" else len(cases)*3,**prf(*vals)})
    write_csv(out/"E3_V2_FAMILY_METRICS.csv",family_rows)
    localization_rows=[]
    for channel in ("raw_model_proposals","accepted_model_findings"):
        base=[s for s in slots if s["case_id"]!="CLEAN"]
        for metric,label in (("target_localized","target object+node localization"),("target_and_category","target localization+expected category"),("target_and_quote","target localization+exact mutation quote")):
            count=sum(s[f"{channel}_{metric}"] for s in base)
            localization_rows.append({"channel":channel,"measure":label,"numerator":count,"denominator":len(base),"rate":count/len(base) if base else 0.0,"unit":"mutated response slot; repeated measurement"})
    write_csv(out/"E3_V2_LOCALIZATION.csv",localization_rows)
    # compact audit summary and invariant checks
    rejected=sum(len(load(case_root/c/f"RESPONSE_REP{r}.json").get("rejected_llm_findings",[])) for c in specs for r in (1,2,3))
    raw_n=len(map_audit); accepted_n=sum(x["proposal_status"]=="accepted" for x in map_audit)
    summary={"evaluator":"E3 representation-aware evaluator v2","frozen_criteria_changed":False,"case_count":len(specs),"mutation_case_count":4,"response_slots":len(slots),"positive_response_opportunities":12,"raw_proposals":raw_n,"accepted_model_proposals":accepted_n,"rejected_model_proposals":rejected,"rejected_proposals_counted_as_accepted":False,"reconciliation": "each raw proposal mapped one-to-one to an accepted production finding or an explicit rejection; accepted quote recovered by exact adapter transformation and raw-response join", "metrics":metrics,"families":family_rows,"false_positive_response_slots":{"raw_model_proposals":sum(s["raw_positive_response_false_alarm"] for s in slots),"accepted_model_findings":sum(s["accepted_positive_response_false_alarm"] for s in slots),"combined_accepted":sum(s["combined_positive_response_false_alarm"] for s in slots),"denominator":"12 mutated response slots; repeated opportunities"},"clean_control":{"relevant_false_positive_findings":sum(json.loads(s["all_corrected_metrics"])["combined_accepted"]["FP"] for s in slots if s["case_id"]=="CLEAN"),"relevant_false_alarm_responses":sum(s["clean_relevant_false_alarm"] for s in slots if s["case_id"]=="CLEAN"),"off_target_C02_findings":sum(s["off_target_C02_count"] for s in slots if s["case_id"]=="CLEAN"),"responses_with_any_findings":sum(s["accepted_finding_count"]>0 for s in slots if s["case_id"]=="CLEAN")},"localization":{"raw_target_localized":sum(x["raw_model_proposals_target_localized"] for x in slots if x["case_id"]!="CLEAN"),"accepted_target_localized":sum(x["accepted_model_findings_target_localized"] for x in slots if x["case_id"]!="CLEAN"),"raw_target_and_expected_category":sum(x["raw_model_proposals_target_and_category"] for x in slots if x["case_id"]!="CLEAN"),"accepted_target_and_expected_category":sum(x["accepted_model_findings_target_and_category"] for x in slots if x["case_id"]!="CLEAN"),"raw_target_and_exact_quote":sum(x["raw_model_proposals_target_and_quote"] for x in slots if x["case_id"]!="CLEAN"),"accepted_target_and_exact_quote":sum(x["accepted_model_findings_target_and_quote"] for x in slots if x["case_id"]!="CLEAN")}}
    (out/"E3_V2_SUMMARY.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    return summary

def main():
    p=argparse.ArgumentParser();p.add_argument('--cases',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    d=score_e3(a.cases,a.out); print(json.dumps({"evaluator":d["evaluator"],"metrics":d["metrics"],"clean_control":d["clean_control"],"localization":d["localization"]},indent=2))
if __name__=='__main__': main()

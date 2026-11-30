#!/usr/bin/env python3
"""CPU-only provenance and request-construction checks for remediation v1."""
import argparse, pathlib, sys, json, hashlib, subprocess, os
ROOT=pathlib.Path(__file__).resolve().parent
registry=json.loads((ROOT/"REGISTRY.json").read_text())
PINNED="eaa5611e788d059f366db5de3cc62ffdb608b07a"
PARSER=argparse.ArgumentParser(description=__doc__)
PARSER.add_argument("--execution-root", type=pathlib.Path, default=pathlib.Path(os.environ["TASK8B_EXECUTION_ROOT"]) if os.environ.get("TASK8B_EXECUTION_ROOT") else None, help="separate clean checkout at the pinned execution commit")
PARSER.add_argument("--runs-root", type=pathlib.Path, default=pathlib.Path(os.environ["TASK8B_ORIGINAL_RUN_ROOT"]) if os.environ.get("TASK8B_ORIGINAL_RUN_ROOT") else None, help="external original Task 8B run directory (not included in this package)")
PARSER.add_argument("--write-report", type=pathlib.Path, help="optional destination for a new readiness report; existing files are never overwritten")
ARGS=PARSER.parse_args()
if ARGS.execution_root is None or ARGS.runs_root is None:
    PARSER.error("--execution-root and --runs-root (or TASK8B_* environment variables) are required")
REPO=ARGS.execution_root.resolve(); RUNS=ARGS.runs_root.resolve()
from jsonschema import Draft202012Validator
sys.path.insert(0,str(REPO))
from drafter.revision import r1v3 as RV
from evaluation.r1_v4.provenance import digest
from integration import revision_r1v3 as RUN
assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=REPO,text=True).strip()==PINNED and not subprocess.check_output(["git","status","--porcelain"],cwd=REPO,text=True), "execution checkout must be clean at the pinned commit"
a=(ROOT/"condition_a_saved_baseline/FROZEN_PROMPT.md").read_text(); b=(ROOT/"condition_b_clarified_prompt/REVISION_PROMPT.md").read_text(); assert a==RV.PROMPT_PATH.read_text() and "milk_1" not in b
r,g,arg=RUN.load_inputs(root=REPO); cr=RUN.first_critic_request("planted",r,g,arg,root=REPO); rep=RUN._load(RUNS/"planted/first/CRITIC_REPORT_1.json"); ap=RUN._load(RUNS/"planted/first/APPROVALS.json"); assert digest(rep)==registry["approval_binding"]["report_sha256"] and digest(ap)==registry["approval_binding"]["approval_sha256"]; req=RV.build_request(cr,rep,revision_id="planted-revision-1",approvals=ap); saved=RUN._load(RUNS/"planted/qwen-seed42/REVISION_REQUEST.json"); assert digest(req)==digest(saved)==registry["condition_a"]["saved_responses"][0]["request_sha256"]
info=RV.permitted_information(req); schema=RV.reply_schema(info); Draft202012Validator.check_schema(schema); ma=RV.messages(info); op,ov=RV.PROMPT_PATH,RV.PROMPT_VERSION; RV.PROMPT_PATH=ROOT/"condition_b_clarified_prompt/REVISION_PROMPT.md"; RV.PROMPT_VERSION="revision-r1v3-prompt/0.2.0-remediation-dev"; mb=RV.messages(info); RV.PROMPT_PATH,RV.PROMPT_VERSION=op,ov
assert ma[0]["content"]==a and mb[0]["content"]==b and ma[1]==mb[1] and RV.reply_schema(info)==schema
from dataclasses import replace
from drafter.llm import load_local_model_config
config=load_local_model_config(REPO/"evaluation/m4_20261127/integration/task8b_revision_r1v3/QWEN3_32B_REVISION_MODEL_CONFIG.json")
for s in (42,43,44):
 d=RUNS/f"planted/qwen-seed{s}"; result_path=d/"REVISION_RESULT.json"; res=RUN._load(result_path); t=res["trace"]; raw=t["completion"]["raw_response"]["choices"][0]["message"]["content"]; row=next(x for x in registry["condition_a"]["saved_responses"] if x["seed"]==s); assert hashlib.sha256(result_path.read_bytes()).hexdigest()==row["result_sha256"] and digest(req)==row["request_sha256"] and hashlib.sha256(raw.encode()).hexdigest()==row["raw_reply_sha256"]; assert RUN._load(d/"RUN_MANIFEST.json")["model_configuration"]==replace(config,seed=s).public_settings()
 assert res["status"]=="abstained" and t["completion"]["status"]=="ok" and t["messages"]==ma and t["json_schema"]==schema and Draft202012Validator(schema).is_valid(json.loads(raw))
src={}
for rel in ("drafter/revision/r1v3.py","critic/r1v3.py","integration/revision_r1v3.py","drafter/llm.py","critic/llm.py"):
 h=subprocess.check_output(["git","hash-object",str(REPO/rel)],text=True).strip(); assert h==subprocess.check_output(["git","rev-parse",f"HEAD:{rel}"],cwd=REPO,text=True).strip(); src[rel]=h
out={"schema_version":"task8b-prompt-remediation-cpu-readiness/0.1.0","status":"ready_for_design_approval","gpu_requests_sent":0,"pinned_clean_source":True,"request_and_approval_binding":"pass","condition_a_responses":"3 saved genuine valid abstentions","condition_b_prompt":"constructed; user message and schema unchanged","response_schema":"Draft 2020-12 valid","host_validator_and_critic":"source blobs equal pinned commit","source_hashes":src,"prompt_a_sha256":hashlib.sha256(a.encode()).hexdigest(),"prompt_b_sha256":hashlib.sha256(b.encode()).hexdigest(),"permitted_information_sha256":digest(info),"response_schema_sha256":digest(schema),"no_inference":True}
if ARGS.write_report:
    dest=ARGS.write_report.resolve()
    if dest.exists(): raise SystemExit(f"refusing to overwrite readiness report: {dest}")
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
print(json.dumps(out,sort_keys=True))

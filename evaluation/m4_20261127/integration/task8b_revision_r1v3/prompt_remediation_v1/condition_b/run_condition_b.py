#!/usr/bin/env python3
"""One explicitly authorized Condition-B Revision request; no retries."""
import argparse,pathlib,subprocess,sys,json,hashlib,os
from dataclasses import replace
EXP=pathlib.Path(__file__).resolve().parent.parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--seed",type=int,choices=(42,43,44),required=True)
p.add_argument("--execution-root",type=pathlib.Path,default=pathlib.Path(os.environ["TASK8B_EXECUTION_ROOT"]) if os.environ.get("TASK8B_EXECUTION_ROOT") else None)
p.add_argument("--runs-root",type=pathlib.Path,default=pathlib.Path(os.environ["TASK8B_ORIGINAL_RUN_ROOT"]) if os.environ.get("TASK8B_ORIGINAL_RUN_ROOT") else None)
p.add_argument("--out-dir",required=True)
p.add_argument("--authorize-model-execution",action="store_true",required=True)
a=p.parse_args()
if a.execution_root is None or a.runs_root is None: p.error("--execution-root and --runs-root (or TASK8B_* environment variables) are required")
REPO=a.execution_root.resolve(); RUNS=a.runs_root.resolve()
sys.path.insert(0,str(REPO))
from drafter.revision import r1v3 as RV
from drafter.llm import load_local_model_config
from evaluation.r1_v4.provenance import digest,canonical
from integration import revision_r1v3 as RUN
REGISTRY=json.loads((EXP/"REGISTRY.json").read_text())
assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=REPO,text=True).strip()=="eaa5611e788d059f366db5de3cc62ffdb608b07a"
assert not subprocess.check_output(["git","status","--porcelain"],cwd=REPO,text=True)
out=pathlib.Path(a.out_dir).resolve()
if out.exists() or out.is_relative_to(REPO.resolve()) or out.is_relative_to(RUNS.resolve()) or out.is_relative_to(EXP.resolve()): raise SystemExit("unsafe or existing output")
r,g,arg=RUN.load_inputs(root=REPO); rep=RUN._load(RUNS/"planted/first/CRITIC_REPORT_1.json"); approvals=RUN._load(RUNS/"planted/first/APPROVALS.json")
cr=RUN.first_critic_request("planted",r,g,arg,root=REPO); request=RV.build_request(cr,rep,revision_id="planted-revision-1",approvals=approvals)
saved_request=RUN._load(RUNS/"planted/qwen-seed42/REVISION_REQUEST.json")
if digest(request)!=digest(saved_request) or digest(request)!=REGISTRY["condition_a"]["saved_responses"][0]["request_sha256"]: raise SystemExit("request binding mismatch")
if digest(rep)!=REGISTRY["approval_binding"]["report_sha256"] or digest(approvals)!=REGISTRY["approval_binding"]["approval_sha256"] or approvals[0]["critic_report_sha256"]!=digest(rep): raise SystemExit("approval/report binding mismatch")
cfg=load_local_model_config(REPO/"evaluation/m4_20261127/integration/task8b_revision_r1v3/QWEN3_32B_REVISION_MODEL_CONFIG.json"); cfg=replace(cfg,seed=a.seed)
RV.PROMPT_PATH=EXP/"condition_b_clarified_prompt/REVISION_PROMPT.md"; RV.PROMPT_VERSION="revision-r1v3-prompt/0.2.0-remediation-dev"
info=RV.permitted_information(request); messages=RV.messages(info)
if messages[0]["content"]!=RV.PROMPT_PATH.read_text() or messages[1]["content"]!=canonical(info).decode(): raise SystemExit("prompt construction mismatch")
res=RUN.run("planted","model",out,root=REPO,authorized=True,approvals=approvals,seed=a.seed,method=RV.ModelMethod(cfg),first_critic_report=rep,require_model_review=True)
print(json.dumps({"seed":a.seed,"out_dir":str(out),"revision":res["stages"]["revision"],"prompt_sha256":hashlib.sha256(RV.PROMPT_PATH.read_bytes()).hexdigest(),"request_sha256":digest(request),"settings":cfg.public_settings()},sort_keys=True))

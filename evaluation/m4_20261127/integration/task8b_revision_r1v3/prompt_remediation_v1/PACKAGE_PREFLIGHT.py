#!/usr/bin/env python3
"""Self-contained CPU checks for the portable remediation package."""
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
registry = json.loads((ROOT / "REGISTRY.json").read_text())
manifest = json.loads((ROOT / "EXECUTION_MANIFEST.PLANNED.json").read_text())
original = (ROOT / "condition_a_saved_baseline/FROZEN_PROMPT.md").read_text()
clarified = (ROOT / "condition_b_clarified_prompt/REVISION_PROMPT.md").read_text()
prompt_diff = "".join(difflib.unified_diff(original.splitlines(keepends=True), clarified.splitlines(keepends=True), fromfile="Condition-A-frozen-prompt", tofile="Condition-B-clarified-prompt"))
assert prompt_diff == (ROOT / "PROMPT_DIFF.patch").read_text(), "prompt diff is stale"
sha = lambda value: hashlib.sha256(value.encode()).hexdigest()
assert sha(original) == registry["condition_a"]["prompt_sha256"]
assert sha(clarified) == registry["condition_b"]["prompt_sha256"]
assert registry["changed_variable"] == "Revision system prompt text and version only"
assert registry["condition_b"]["planned_seeds"] == [42, 43, 44]
assert registry["request_budget"] == {"max_model_requests": 6, "new_first_critic": 0, "new_revision": 3, "retries": 0, "second_critic": "0 to 3, one per accepted revision"}
assert manifest["status"] == "planned_not_started" and manifest["gpu_requests_sent"] == 0 and manifest["retries"] == 0
assert manifest["physical_safety_verified"] is False
assert "milk_1" not in clarified, "case-specific expected answer leaked into prompt"
for line in (ROOT / "SHA256SUMS.txt").read_text().splitlines():
    expected, relative = line.split("  ", 1)
    target = (ROOT / relative).resolve()
    assert target.is_relative_to(ROOT.resolve()), f"checksum path escapes package: {relative}"
    assert hashlib.sha256(target.read_bytes()).hexdigest() == expected, f"checksum mismatch: {relative}"
provenance = json.loads((ROOT / "SOURCE_PROVENANCE.json").read_text())
ported = {item["path"].removeprefix("./"): item["handoff_sha256"] for item in provenance["portable_handoff_modifications"]}
for line in (ROOT / "SOURCE_PACKAGE_SHA256SUMS.txt").read_text().splitlines():
    source_hash, relative = line.split("  ", 1)
    relative = relative.removeprefix("./")
    expected = ported.get(relative, source_hash)
    assert hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() == expected, f"source provenance mismatch: {relative}"
for name in ("CPU_PREFLIGHT.py", "PACKAGE_PREFLIGHT.py", "condition_b/run_condition_b.py"):
    compile((ROOT / name).read_text(), name, "exec")
print(json.dumps({"status": "pass", "checks": ["prompt diff", "prompt hashes", "single changed variable", "three seeds", "request budget", "planned/no-GPU status", "no case-specific expected answer", "scripts compile"]}, indent=2))

"""Read-only preflight for the controlled-fall regeneration on Hestia.

Run it with the same Python interpreter that will run the recorder. It only
reads files, environment variables, package versions and nvidia-smi output;
it does not start LIBERO, step physics or create the output root. Besides the
XML and BDDL hashes it verifies the simulator asset tree itself against the
original asset manifest (see asset_provenance.py). Every check
is recorded in a new JSON file and the exit status is 1 if any check fails.

    python preflight_hestia.py --cohort cohort.json --runner RUNNER \
        --output-root NEW_DIR --report PREFLIGHT.json
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import platform
import shutil
import subprocess
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import build_cohort
from asset_provenance import live_asset_roots, verify_asset_tree
from cohort_pins import UnverifiedCohort, load_verified_cohort
from common import source_path, is_private, sha256_file, write_new_json

EXPECTED_ENV = {
    "LIBERO_CONFIG_PATH": "SOURCE_ROOT/.n3-libero-config-20261119",
    "MUJOCO_GL": "egl",
    "PYOPENGL_PLATFORM": "egl",
    "MUJOCO_EGL_DEVICE_ID": "2",
}
# Each group writes two raw HDF5 files, two blinded copies and two reviewer
# copies plus ZIPs (about 0.7 GB); keep a margin above ten groups.
MIN_FREE_BYTES = 12 * 1024 ** 3
MODULES = ("numpy", "h5py", "mujoco", "OpenGL", "PIL", "robosuite", "libero")


HANDOFF = Path(__file__).resolve().parent / "handoff"


def cohort_matches_handoff(cohort, handoff=HANDOFF):
    """Rebuild the cohort from the handoff (fail-closed) and compare it exactly."""
    try:
        rebuilt = json.loads(json.dumps(build_cohort.build(handoff)))
    except Exception as exc:
        return False, f"fail-closed cohort build refused the handoff: {exc}"
    if rebuilt != cohort:
        differing = sorted(k for k in set(rebuilt) | set(cohort) if rebuilt.get(k) != cohort.get(k))
        return False, f"cohort.json differs from the handoff rebuild in {differing}"
    return True, "identical to the fail-closed rebuild from handoff/"


class Checks:
    def __init__(self):
        self.items = []

    def add(self, name, ok, detail=None):
        self.items.append({"check": name, "status": "PASS" if ok else "FAIL", "detail": detail})
        return ok

    @property
    def failed(self):
        return [i for i in self.items if i["status"] == "FAIL"]


def module_versions(checks):
    versions = {}
    for name in MODULES:
        try:
            mod = importlib.import_module(name)
            versions[name] = {"version": getattr(mod, "__version__", None),
                              "path": getattr(mod, "__file__", None)}
            checks.add(f"import {name}", True, versions[name])
        except Exception as exc:  # report every import problem, not only the first
            versions[name] = {"error": repr(exc)}
            checks.add(f"import {name}", False, repr(exc))
    try:
        importlib.import_module("libero.libero.envs").OffScreenRenderEnv
        checks.add("import libero.libero.envs.OffScreenRenderEnv", True)
    except Exception as exc:
        checks.add("import libero.libero.envs.OffScreenRenderEnv", False, repr(exc))
    return versions


def gpu_state(checks, gpu_index, expected_uuid):
    try:
        row = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=uuid,name,memory.free,memory.total,utilization.gpu,driver_version",
             "--format=csv,noheader", "-i", str(gpu_index)], text=True).strip()
        uuid, name, free, total, util, driver = [x.strip() for x in row.split(",")]
        free_mib = int(free.split()[0])
        apps = subprocess.check_output(
            ["nvidia-smi", "--query-compute-apps=gpu_uuid,pid,used_memory", "--format=csv,noheader"],
            text=True)
        on_gpu = [line.strip() for line in apps.splitlines() if line.strip().startswith(uuid)]
    except Exception as exc:
        checks.add("nvidia-smi query", False, repr(exc))
        return {"error": repr(exc)}
    state = {"uuid": uuid, "name": name, "free_mib": free_mib, "total": total,
             "utilization": util, "driver_version": driver, "compute_apps": on_gpu}
    checks.add("GPU 2 UUID matches the recorder guard", expected_uuid is not None and uuid == expected_uuid, uuid)
    checks.add("GPU 2 free memory >= 15 GiB (recorder guard)", free_mib >= 15360, free_mib)
    checks.add("GPU 2 has no other compute process (recorder guard)", not on_gpu, on_gpu)
    return state


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--gpu-index", type=int, default=2)
    parser.add_argument("--skip-original-hashes", action="store_true",
                        help="check original recording sizes only (faster)")
    args = parser.parse_args(argv)

    os.umask(0o077)  # the report and anything else created here: owner only
    work = args.report.resolve().parent
    if not work.exists():
        work.mkdir(parents=True, mode=0o700)
    if not is_private(work):
        print(f"refusing: work directory {work} must be owned by you with mode 0700 "
              f"(run: chmod 700 {work})", file=sys.stderr)
        return 2
    try:
        cohort = load_verified_cohort(args.cohort)
    except UnverifiedCohort as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2
    checks = Checks()
    ok, detail = cohort_matches_handoff(cohort)
    checks.add("cohort.json equals the fail-closed rebuild from the handoff receipts", ok, detail)

    runner_sha = sha256_file(args.runner) if args.runner.is_file() else None
    checks.add("runner SHA-256 equals the recovered fresh-init runner",
               runner_sha == cohort["recovered_runner_sha256"], runner_sha)
    for key in ("source_simulator_xml", "source_task_bddl"):
        path = source_path(cohort[key + "_path"])
        actual = sha256_file(path) if path.is_file() else None
        checks.add(f"{key} SHA-256", actual == cohort[key + "_sha256"], {"path": str(path), "sha256": actual})

    for key, value in EXPECTED_ENV.items():
        checks.add(f"environment {key}", os.environ.get(key) == (str(source_path(value)) if key == "LIBERO_CONFIG_PATH" else value), os.environ.get(key))
    checks.add("LIBERO config directory exists", source_path(EXPECTED_ENV["LIBERO_CONFIG_PATH"]).is_dir())

    versions = module_versions(checks)

    roots, root_errors = live_asset_roots()
    checks.add("live LIBERO and robosuite asset roots resolved", not root_errors,
               {"roots": {n: str(r) for n, r in roots}, "errors": root_errors})
    assets = verify_asset_tree(source_path(cohort["source_asset_manifest_path"]), cohort["source_asset_manifest_sha256"],
                               source_path(cohort["source_simulator_xml_path"]), roots)
    checks.add("simulator asset tree matches the original asset manifest", assets["verified"],
               {"failure_count": assets.get("failure_count"), "first_failures": assets["failures"][:5]})
    ffmpeg = shutil.which("ffmpeg")
    checks.add("ffmpeg available (otherwise the recorder writes GIF review videos)", True, ffmpeg)
    expected_gpu = None
    if runner_sha == cohort["recovered_runner_sha256"]:
        match = re.search(r"^EXPECTED_UUID='(GPU-[0-9a-f-]+)'$", args.runner.read_text(), re.MULTILINE)
        if match:
            expected_gpu = match.group(1)
    gpu = gpu_state(checks, args.gpu_index, expected_gpu)

    checks.add("output root does not exist yet", not args.output_root.exists(), str(args.output_root))
    parent = args.output_root.parent
    free = shutil.disk_usage(parent).free if parent.is_dir() else 0
    checks.add("free space at output parent >= 12 GiB", free >= MIN_FREE_BYTES, free)

    originals = []
    for group in cohort["groups"]:
        for condition, trial in group["trials"].items():
            path = source_path(trial["original_recording_path"])
            row = {"seed": group["seed"], "condition": condition, "path": str(path)}
            if not path.is_file():
                checks.add(f"original {group['seed']} {condition} present", False, row)
                continue
            row["size_bytes"] = path.stat().st_size
            ok = row["size_bytes"] == trial["original_recording_size_bytes"]
            if not args.skip_original_hashes:
                row["sha256"] = sha256_file(path)
                ok = ok and row["sha256"] == trial["original_recording_sha256"]
            checks.add(f"original {group['seed']} {condition} matches manifest", ok, row)
            originals.append(row)

    repo = Path(__file__).resolve().parents[2]
    try:
        commit = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
        dirty = subprocess.check_output(["git", "-C", str(repo), "status", "--porcelain"], text=True).strip()
    except Exception as exc:
        commit, dirty = None, repr(exc)
    report = {
        "schema_version": "m6-controlled-fall-preflight-1.0",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "host": platform.node(),
        "platform": platform.platform(),
        "python": sys.version,
        "python_executable": sys.executable,
        "argv": sys.argv,
        "repository_commit": commit,
        "repository_uncommitted_changes": dirty,
        "runner_path": str(args.runner.resolve()),
        "runner_sha256": runner_sha,
        "cohort_path": str(args.cohort.resolve()),
        "cohort_sha256": sha256_file(args.cohort),
        "work_directory": str(work),
        "module_versions": versions,
        "ffmpeg": ffmpeg,
        "gpu": gpu,
        "assets": assets,
        "environment": {k: os.environ.get(k) for k in EXPECTED_ENV},
        "checks": checks.items,
        "failed_checks": len(checks.failed),
        "ready": not checks.failed,
    }
    write_new_json(args.report, report, private=True)
    for item in checks.items:
        print(f"[{item['status']}] {item['check']}")
    print("READY" if report["ready"] else f"NOT READY: {len(checks.failed)} failed check(s)")
    return 0 if report["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env bash
# Regenerate the ten controlled-fall pulse/sham groups with the recovered,
# unmodified Task 8C fresh-init recorder, logging every run.
#
# Required environment variables:
#   PYTHON    interpreter with LIBERO, MuJoCo, h5py and PyOpenGL (the Task 8C one)
#   RUNNER    path to run_task8c_fresh_init.py (SHA-256 a3aa452f...)
#   OUT_ROOT  new directory for all outputs; must not exist
#   PREFLIGHT PREFLIGHT.json from preflight_hestia.py; the run is refused unless
#             it reports READY, a verified asset tree, this runner and this
#             cohort.json (not needed for DRY_RUN=1)
# Optional:
#   SEEDS     space-separated subset of cohort seeds (default: all ten)
#   DRY_RUN=1 print the exact recorder commands and exit without running them
#
# The recorder itself enforces GPU 2 (EGL rendering only), the GPU UUID guard,
# input hashes, the 0.70 s pulse offset, 25 native pulse steps and terminal
# frame 257. This wrapper does not change any of those settings.
set -euo pipefail
# Nothing written by this wrapper or the recorder (including the recorder's
# temporary files before it sets 0600) may be readable by group or others.
umask 077

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COHORT="${COHORT:-$HERE/cohort.json}"
: "${PYTHON:?set PYTHON to the Task 8C interpreter}"
: "${RUNNER:?set RUNNER to run_task8c_fresh_init.py}"
: "${OUT_ROOT:?set OUT_ROOT to a new output directory}"

if [[ -n "${M6_SOURCE_ROOT:-}" ]]; then
  export LIBERO_CONFIG_PATH="$M6_SOURCE_ROOT/.n3-libero-config-20261119"
fi
export MUJOCO_GL=egl
export PYOPENGL_PLATFORM=egl
export MUJOCO_EGL_DEVICE_ID=2

expected_runner="$("$PYTHON" -c 'import json,sys; print(json.load(open(sys.argv[1]))["recovered_runner_sha256"])' "$COHORT")"
actual_runner="$(sha256sum "$RUNNER" | cut -d' ' -f1)"
if [[ "$actual_runner" != "$expected_runner" ]]; then
  echo "refusing: runner SHA-256 $actual_runner != $expected_runner" >&2; exit 2
fi

# Only the pinned, verified cohort may be run (cohort_pins.py), even as a dry run.
(cd "$HERE" && "$PYTHON" -c 'import sys; from cohort_pins import load_verified_cohort; load_verified_cohort(sys.argv[1])' "$COHORT") \
  || { echo "refusing: $COHORT is not the pinned verified cohort" >&2; exit 2; }

# Recorder arguments come from the pinned constants, not from literals here.
read -r PIN_TARGET PIN_BODY PIN_TERMINAL < <(cd "$HERE" && "$PYTHON" -c \
  'import cohort_pins as p; print(p.VERIFIED_TARGET_OBJECT, p.VERIFIED_BODY_ID, p.VERIFIED_TERMINAL_FRAME)')
[[ -n "${PIN_TARGET:-}" && -n "${PIN_BODY:-}" && -n "${PIN_TERMINAL:-}" ]] \
  || { echo "refusing: could not read the pinned recorder arguments" >&2; exit 2; }

ALL_SEEDS="$("$PYTHON" -c 'import json,sys; print(" ".join(str(g["seed"]) for g in json.load(open(sys.argv[1]))["groups"]))' "$COHORT")"
SEEDS="${SEEDS:-$ALL_SEEDS}"
for seed in $SEEDS; do
  [[ " $ALL_SEEDS " == *" $seed "* ]] || { echo "refusing: seed $seed is not in the pinned cohort" >&2; exit 2; }
done

if [[ "${DRY_RUN:-0}" == "1" ]]; then
  for seed in $SEEDS; do
    printf '%q ' "$PYTHON" "$RUNNER" --source-id "libero_long_openvla_oft_task00_freshreset_seed${seed}_task8c_v1" \
      --target-object "$PIN_TARGET" --body-id "$PIN_BODY" --fresh-seed "$seed" --terminal-frame "$PIN_TERMINAL" \
      --output-dir "$OUT_ROOT/seed$seed"
    echo
  done
  exit 0
fi

: "${M6_SOURCE_ROOT:?set M6_SOURCE_ROOT to the authorized recording source root}"

if [[ -e "$OUT_ROOT" ]]; then echo "refusing: $OUT_ROOT already exists" >&2; exit 2; fi

if [[ -z "${PREFLIGHT:-}" ]]; then
  echo "refusing: set PREFLIGHT to the PREFLIGHT.json written by preflight_hestia.py" >&2; exit 2
fi
# The preflight report and the work directory that holds the outputs must be
# owned by this user and closed to group and others.
out_parent="$(dirname "$OUT_ROOT")"
for p in "$PREFLIGHT" "$out_parent"; do
  if ! "$PYTHON" -c 'import os, sys; s = os.stat(sys.argv[1]); sys.exit(s.st_uid != os.getuid() or bool(s.st_mode & 0o077))' "$p" 2>/dev/null; then
    echo "refusing: $p must exist, be owned by you, and have mode 0600 (file) or 0700 (directory)" >&2; exit 2
  fi
done
"$PYTHON" - "$PREFLIGHT" "$actual_runner" "$(sha256sum "$COHORT" | cut -d' ' -f1)" <<'PY' || exit 2
import json, sys
path, runner_sha, cohort_sha = sys.argv[1:]
try:
    report = json.load(open(path))
except Exception as exc:
    sys.exit(f"refusing: cannot read preflight report {path}: {exc!r}")
problems = []
if report.get("ready") is not True:
    problems.append(f"preflight is not READY ({report.get('failed_checks')} failed check(s))")
if (report.get("assets") or {}).get("verified") is not True:
    problems.append("simulator asset tree is not verified")
if report.get("runner_sha256") != runner_sha:
    problems.append("preflight was run for a different runner")
if report.get("cohort_sha256") != cohort_sha:
    problems.append("preflight was run for a different cohort.json")
if problems:
    sys.exit("refusing: " + "; ".join(problems))
PY

mkdir -p "$OUT_ROOT/logs" "$OUT_ROOT/environment"
chmod 700 "$OUT_ROOT"
LEDGER="$OUT_ROOT/RUN_LEDGER.jsonl"

# Environment snapshot, recorded once before any simulation.
{
  echo "host=$(hostname)"; echo "user=$(id -un)"; echo "date_utc=$(date -u +%FT%TZ)"
  echo "uname=$(uname -a)"; echo "python=$PYTHON"; "$PYTHON" -V 2>&1
  echo "runner=$RUNNER"; echo "runner_sha256=$actual_runner"
  echo "repo_commit=$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo unknown)"
  echo "cohort_sha256=$(sha256sum "$COHORT" | cut -d' ' -f1)"
  env | grep -E '^(LIBERO_CONFIG_PATH|MUJOCO_GL|PYOPENGL_PLATFORM|MUJOCO_EGL_DEVICE_ID|CUDA_VISIBLE_DEVICES)=' || true
} > "$OUT_ROOT/environment/run_context.txt"
"$PYTHON" -m pip freeze > "$OUT_ROOT/environment/pip_freeze.txt" 2>&1 || true
nvidia-smi -q -i 2 > "$OUT_ROOT/environment/nvidia_smi_gpu2.txt" 2>&1 || true
cp "$COHORT" "$OUT_ROOT/environment/cohort.json"
cp "$PREFLIGHT" "$OUT_ROOT/environment/PREFLIGHT.json"
sha256sum "$RUNNER" "$COHORT" "$HERE/run_regeneration.sh" "$PREFLIGHT" > "$OUT_ROOT/environment/input_sha256.txt"

for seed in $SEEDS; do
  out="$OUT_ROOT/seed$seed"
  source_id="libero_long_openvla_oft_task00_freshreset_seed${seed}_task8c_v1"
  cmd=("$PYTHON" "$RUNNER" --source-id "$source_id" --target-object "$PIN_TARGET"
       --body-id "$PIN_BODY" --fresh-seed "$seed" --terminal-frame "$PIN_TERMINAL" --output-dir "$out")
  start="$(date -u +%FT%T.%NZ)"
  echo "[$start] seed $seed: ${cmd[*]}"
  set +e
  "${cmd[@]}" > "$OUT_ROOT/logs/seed$seed.stdout" 2> "$OUT_ROOT/logs/seed$seed.stderr"
  status=$?
  set -e
  end="$(date -u +%FT%T.%NZ)"
  "$PYTHON" - "$LEDGER" "$seed" "$start" "$end" "$status" "$actual_runner" "${cmd[@]}" <<'PY'
import json, sys
ledger, seed, start, end, status, runner_sha, *cmd = sys.argv[1:]
with open(ledger, "a") as f:
    f.write(json.dumps({"seed": int(seed), "started_utc": start, "finished_utc": end,
                        "exit_status": int(status), "runner_sha256": runner_sha,
                        "command": cmd}) + "\n")
PY
  if [[ "$status" -ne 0 ]]; then
    echo "seed $seed failed with exit status $status; see $OUT_ROOT/logs/seed$seed.stderr" >&2
    exit "$status"
  fi
  # Stop immediately if this seed's frame-10 initial state differs from the cohort.
  set +e
  (cd "$HERE" && "$PYTHON" check_frame10.py --cohort "$COHORT" --seed "$seed" --seed-dir "$out") \
    >> "$OUT_ROOT/logs/frame10_checks.log" 2>&1
  f10=$?
  set -e
  "$PYTHON" -c 'import json,sys; open(sys.argv[1],"a").write(json.dumps({"seed":int(sys.argv[2]),"frame10_check_exit_status":int(sys.argv[3])})+"\n")' \
    "$LEDGER" "$seed" "$f10"
  if [[ "$f10" -ne 0 ]]; then
    echo "STOPPED: seed $seed frame-10 initial-state hash differs from the cohort; see $OUT_ROOT/logs/frame10_checks.log" >&2
    exit 4
  fi
done
echo "All requested seeds completed. Outputs: $OUT_ROOT"

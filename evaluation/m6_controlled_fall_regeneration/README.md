# M6 controlled-fall regeneration

This package regenerates the ten Task 8C controlled-fall groups (seeds 20261124–20261133) with the recovered recorder, checks every regenerated recording against the original cohort, and re-runs the frozen R1 v3 Physical Checker. It changes no recorder, adapter, Checker or configuration file.

## What was recovered

| Item | Value | Source |
|---|---|---|
| Seeds | 20261124–20261133, one pulse and one matched sham each | `handoff/group_manifest.csv`, receipts |
| Initialization | `env.seed(seed)`, `env.reset()`, 10 settling + 247 stationary-hold actions, terminal frame 257 | receipts |
| Intervention | 0.75 N along world +x on body 22 (`cream_cheese_1_main`) for 0.05 s (25 native steps), starting 0.70 s after frame 10 (absolute 1.20 s); sham applies no force | `group_manifest.csv`, receipts, recorder source |
| Recorder | Authorized private recovered recorder, SHA-256 `a3aa452f…`; produced seeds 20261125–20261133 | receipts |
| Missing | the recorder version for seed 20261124 (`eb1f4edb…`) | handoff README |

The 0.70 s offset differs from the seed-1000 pilot (0.20 s) described in Appendix C.3 of the M4 report. The manuscript must be updated to the cohort values above.

## Files

| File | Runs on | Purpose |
|---|---|---|
| `cohort_pins.py` | — | Pinned verified constants (seeds 20261124–20261133, 0.75 N on +x, 0.70 s after frame 10 = 1.20 s, 0.05 s = 25 native steps, body 22, 10 + 247 steps) and the SHA-256 of `cohort.json`; every step refuses any other `cohort.json` |
| `cohort.json` | — | Cohort definition built from the handoff by `build_cohort.py` (expected hashes, settings, original paths); the build refuses any value that differs from `cohort_pins.py`, and fails closed if any receipt disagrees with the group manifest on intervention, body, settling/hold counts, timing, inputs or completion status |
| `preflight_hestia.py` | Hestia, CPU | Readiness check; writes `PREFLIGHT.json` with mode 0600 and refuses a work directory that is not 0700; including the simulator asset tree and that `cohort.json` equals the fail-closed rebuild from the handoff receipts; writes `PREFLIGHT.json` |
| `asset_provenance.py` | Hestia, CPU | Verifies every asset in the original `simulator_asset_manifest.json` (SHA-256 `3c266eab…`) on disk, every XML file reference, and that the assets lie in the roots the live LIBERO and robosuite load from |
| `run_regeneration.sh` | Hestia, GPU 2 (EGL rendering) | Runs the unmodified recorder for each seed with its arguments taken from `cohort_pins.py`, and logs commands, exit codes and environment; refuses to start unless `PREFLIGHT.json` is READY with a verified asset tree for this runner and cohort, and unless the report (0600) and the work directory (0700) are private; checks each seed's frame-10 initial-state hash as soon as it finishes and stops immediately on a mismatch; umask 077 |
| `check_frame10.py` | Hestia, CPU | Per-seed frame-10 check that `run_regeneration.sh` runs after every seed. Besides the recorder's reported hash, it independently compares every recorded native physics sample from the post-reset state through frame 10, and the frame-10 observation row, with the original recording (verified by its pinned SHA-256), and recomputes the initial-state hash from the recording once that formula reproduces the original's hash |
| `compare_regeneration.py` | Hestia, CPU | Checks provenance, the recorded force channel and every HDF5 dataset against the originals; private output (0700/0600) |
| `link_blinded_cases.py` | Hestia, CPU | Compares authorized blinded evidence using a private manifest. Reports remain owner-only. |
| `run_frozen_checker.py` | Hestia, CPU | Runs the frozen adapter and Checker on regenerated and original recordings, fail-closed on runner provenance; private output (0700/0600) |
| `prepare_reference_approval.py` | Hestia, CPU | Writes the unsigned approval record (0600) that binds the reference join, `cohort.json` and the reference's source files to an approver identity; it approves nothing until that approver signs it |
| `reference_allowed_signers` | — | OpenSSH allowed-signers file of authorized reference approvers. It lists no keys, so reference scoring is BLOCKED. A key counts only if the file in use is byte-identical to the version on `origin/main` (a reviewed merge); a local edit, or a key on a feature branch, is refused |
| `score_against_reference.py` | Hestia, CPU | Scores predictions against the approved reference join with Wilson intervals; blocked unless the approval carries a valid SSH signature from a key in `reference_allowed_signers` for the approver it names; requires exactly one valid prediction per seed/condition; writes aggregates only |
| `tests/` | anywhere, CPU | 129 tests with synthetic recordings and asset trees; no LIBERO, GPU or original data |

## CPU validation done before handoff

```sh
cd evaluation/m6_controlled_fall_regeneration
python3 -m unittest discover -s tests -v      # 129 tests, all pass
DRY_RUN=1 PYTHON=python3 RUNNER="$M6_PRIVATE_RUNNER" OUT_ROOT=/tmp/x ./run_regeneration.sh
```

Set `M6_PRIVATE_RUNNER` to the authorized recorder to run the full CPU suite. The unchanged recorder is kept outside Git because it contains machine-specific bindings. The wrapper and preflight still require its exact recorded SHA-256.

The tests confirm that every step refuses a `cohort.json` other than the pinned one, and that a manifest and receipts changed together (force, duration, timing or seeds) still cannot change the cohort; that the preflight report and work directory are private and a shared work directory is refused; that the GPU wrapper stops at the first seed whose frame-10 state differs, before running the next seed, both when the reported hash is wrong and when the recorded state diverges from the original while the reported hash is right (end-to-end with a stand-in recorder); that the wrapper's recorder arguments come from the pins and that the recovered recorder hard-codes the pinned pulse; that the handoff manifests and receipts agree and that any disagreement in intervention, body, settling/hold counts, timing, inputs or completion status stops the cohort build; that the preflight rejects a `cohort.json` that differs from the rebuild; that the GPU run refuses to start without a READY preflight with a verified asset tree for the same runner and cohort; that the asset check fails on a changed, resized, missing, unmanifested or out-of-root asset and on a changed manifest; that blinded-link output is 0700/0600 and never printed; that scoring rejects duplicate, missing, unknown-label, unknown-status and tampered predictions; that scoring stays blocked, writing nothing, unless the approval is signed by an authorized key for the approver it names (a typed name alone, an unlisted key, another approver's key, a key added locally or only on a feature branch, a wrong namespace, a record edited after signing, the committed signers file with no keys, a wrong cohort, a changed join or source, or files readable by others are all refused); that the bundled recorder is the recovered one, that the comparison passes identical recordings and fails on state divergence, a wrong pulse length or a wrong frame-10 hash, that blinded copies link to their raw source, that the Checker driver executes only with verified runner provenance, and that the frozen Checker inputs in this repository match the Task 7B freeze hashes. The repository's own adapter tests (31) also pass. Nothing here can test LIBERO rendering or MuJoCo determinism; the Hestia run does that.

## Hestia commands

Set these once. `PYTHON` must be the interpreter that produced the November 24 cohort; the preflight records its package versions.

```sh
export WORK="${M6_PRIVATE_WORK:?set to a private work directory outside the checkout}"
export PKG=$WORK/repo/evaluation/m6_controlled_fall_regeneration
export PYTHON=/path/to/task8c/python        # the Task 8C LIBERO/MuJoCo interpreter
export RUNNER="${M6_PRIVATE_RUNNER:?set to the authorized recovered recorder outside the checkout}"
export OUT_ROOT=$WORK/regenerated
export M6_SOURCE_ROOT="${M6_SOURCE_ROOT:?set to the authorized recording source root}"
export LIBERO_CONFIG_PATH="$M6_SOURCE_ROOT/.n3-libero-config-20261119"
export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl MUJOCO_EGL_DEVICE_ID=2

umask 077 && mkdir -p $WORK && chmod 700 $WORK && git clone -b feature/m6-controlled-fall-regeneration https://github.com/niktaakbarpour/Automated-Multi-Agent-Safety-Case-Generation-for-Physical-AI-via-Empirical-Simulation-Grounding.git $WORK/repo
cd $PKG
```

**Step 1 — preflight (CPU, a few minutes).** Must print `READY`. Besides the XML and BDDL hashes it hashes every file in the original `simulator_asset_manifest.json`, checks that the simulator XML loads nothing unlisted, and checks that the listed assets are under the asset roots this interpreter's LIBERO and robosuite actually use. If the asset check fails, do not run step 2; send `PREFLIGHT.json` (its `assets.failures` names the files).

```sh
$PYTHON preflight_hestia.py --cohort cohort.json --runner $RUNNER \
  --output-root $OUT_ROOT --report $WORK/PREFLIGHT.json
```

**Step 2 — regeneration (GPU 2).** Review the exact commands first, then run. The run refuses to start unless `PREFLIGHT` points to a READY report with a verified asset tree for this runner and `cohort.json`, and unless the report and `$WORK` are private. After each seed it checks the frame-10 state (`check_frame10.py`: the reported hash, and the recorded state through frame 10 compared with the original recording) and stops immediately, before the next seed, if anything differs (exit 4, `STOPPED` in the log, details in `$OUT_ROOT/logs/frame10_checks.log`).

```sh
DRY_RUN=1 ./run_regeneration.sh
PREFLIGHT=$WORK/PREFLIGHT.json ./run_regeneration.sh 2>&1 | tee $WORK/regeneration.log
```

**Step 3 — comparison with the originals (CPU).**

```sh
$PYTHON compare_regeneration.py --cohort cohort.json --regen-root $OUT_ROOT --output $WORK/comparison
```

**Step 4 — link blinded evidence (CPU, confidential input and output).** Obtain the private evidence manifest through the authorized local handoff and set `PRIVATE_EVIDENCE` to its path outside the checkout. It is an owner-only JSON list whose entries supply an absolute case file path, byte count (`size_bytes`) and `sha256`. The public cohort keeps only the scientific recording provenance and contains no blinded evidence manifest or mapping. The output directory is created with mode 0700 and its files with 0600; the terminal shows only how many cases were linked.

```sh
$PYTHON link_blinded_cases.py --cohort cohort.json --private-evidence "$PRIVATE_EVIDENCE" \
    --regen-root "$OUT_ROOT" --output "$WORK/blinded_links"
```

**Step 5 — frozen Checker on regenerated and original recordings (CPU).**

```sh
$PYTHON run_frozen_checker.py --cohort cohort.json --runner $RUNNER \
  --set regenerated --regen-root $OUT_ROOT --set original --output $WORK/checker
```

**Step 6 — scores against the approved reference (CPU, confidential input).** Scoring stays blocked until an authorized approver signs the reference. Authorization means the approver's SSH public key is listed in `reference_allowed_signers` and merged to `main` through a reviewed pull request (scoring checks that the file in use is byte-identical to the version on `origin/main`, from any checked-out branch; run `git fetch origin` first); the committed file lists no keys, so this step prints `BLOCKED` until that is done. Create `$WORK/reference_join.csv` (mode 0600) from the sealed mapping and the approved reference, with columns `seed,condition,reference_label` and exactly one row for each of the 20 recordings (labels `violation_observed` or `no_violation_observed_within_validated_coverage`). Then write the approval record, which the approver signs with their own private key:

```sh
chmod 600 $WORK/reference_join.csv
$PYTHON prepare_reference_approval.py --cohort cohort.json --reference-join $WORK/reference_join.csv \
  --source "sealed mapping=/path/to/sealed_mapping" --source "approved reference=/path/to/approved_reference" \
  --approver-identity approver@yorku.ca --output $WORK/REFERENCE_APPROVAL.json
ssh-keygen -Y sign -f ~/.ssh/approver_key -n m6-controlled-fall-reference-approval $WORK/REFERENCE_APPROVAL.json

$PYTHON score_against_reference.py --cohort cohort.json --predictions $WORK/checker/PREDICTIONS.json \
  --reference-join $WORK/reference_join.csv --reference-approval $WORK/REFERENCE_APPROVAL.json \
  --reference-approval-signature $WORK/REFERENCE_APPROVAL.json.sig --output $WORK/scores
```

It prints `BLOCKED` (exit 3) and writes nothing unless the signature verifies with `ssh-keygen -Y verify` against `reference_allowed_signers` for the identity named in the record, and the record matches the pinned `cohort.json`, the join and every source file, and the join and record are 0600. A typed name never authorizes anything on its own. It prints `INVALID_PREDICTIONS` (exit 2) and writes nothing unless each set has exactly one valid prediction for each of the 20 recordings and `PREDICTIONS.json` matches its `SHA256SUMS.txt`. Requires OpenSSH 8.1 or newer (`ssh -V`).

## Requirements and runtime

- **Hardware:** GPU 2 on Hestia (NVIDIA L40S) with at least 15 GiB free and no other compute process. The recorder checks this before every step and stops otherwise. GPU use is EGL image rendering only; MuJoCo physics runs on the CPU.
- **Software:** the Task 8C interpreter with `numpy`, `h5py`, `mujoco`, `PyOpenGL`, `Pillow`, `robosuite` and `libero`; `ffmpeg` (optional, else GIF videos); the LIBERO config and asset tree at the paths above. The CPU steps need only `numpy` and `h5py`.
- **Disk:** about 0.7 GB per group (raw, blinded and reviewer copies); the preflight requires 12 GiB free.
- **Runtime (estimate from the original receipts):** each trial took 32–35 s and each group 71–74 s including review packaging, so Step 2 should take about 12–15 minutes for all ten groups; reserve GPU 2 for 30 minutes. Steps 3–6 are CPU-only; on the synthetic fixtures one Checker case takes 0.3 s, and the real recordings have more contact rows, so expect roughly 5–20 minutes in total. These are estimates, not measurements on Hestia.

## Expected outputs

`$OUT_ROOT/seed<seed>/` holds the recorder's own outputs: `matched_sham.h5`, `pulse_candidate.h5`, their `_provenance.json`, `execution_status.json`, `gpu_guard.jsonl`, and new blinded/reviewer packages with fresh random case IDs. Those new packages are a side effect of the unmodified recorder; they are not for review and must not replace the original reviewer materials. `$OUT_ROOT/RUN_LEDGER.jsonl` records each exact command, its start and end time and its exit status; `$OUT_ROOT/environment/` records the interpreter, `pip freeze`, GPU state and input hashes.

What to expect and how to read it:

- **Frame-10 state hash.** Equal to `group_manifest.csv` for every seed if the environment is unchanged. A different hash means a different initial state (changed LIBERO, MuJoCo or assets); stop and report it rather than continuing.
- **State comparison.** `EXACT_STATE_REPRODUCTION` or `NUMERICALLY_EQUIVALENT_WITHIN_1E-9` for all 20 recordings. Images and file bytes may differ (for example after a driver update) without affecting the Checker, which reads states and contacts only.
- **Intervention.** Read from the recorded per-step force channel: 25 contiguous native steps of 0.75 N on +x starting at 1.20 s in every pulse recording, none in any sham.
- **Seed 20261124.** Regenerated with the recovered recorder, whose hash differs from the original run's. If its states match the original exactly, the original recordings are reproducible with available code; the original seed-20261124 runner remains unrecovered either way.
- **Checker.** Regenerated recordings all have verified runner provenance, so all 20 can be executed. Original recordings of seed 20261124 stay `NOT_EXECUTED_RUNNER_PROVENANCE_UNVERIFIED`, as in Task 7C. `ORIGINAL_VS_REGENERATED.json` should show identical outcomes and events for seeds 20261125–20261133.

Return `PREFLIGHT.json`, `regeneration.log`, `$OUT_ROOT/RUN_LEDGER.jsonl`, `$OUT_ROOT/environment/`, the `comparison/`, `checker/` and `scores/` directories, and the `*_provenance.json` files. Keep `blinded_links/`, `reference_join.csv`, `REFERENCE_APPROVAL.json`, its `.sig` and the sealed mappings on Hestia.


The public cohort retains the ten original seed groups, recording hashes and
sizes, intervention settings, and recorder and simulator input hashes. The
completed comparisons used the same scientific inputs with the restricted
handoff on Hestia. All 20 numerical comparisons passed and the 18 comparable
Checker predictions agreed. The two original seed-20261124 recordings remain
unexecuted by the Checker because their recorder provenance was unverified.
These are compatible-environment results. The exact historical environment
remains unverified.

"""Pinned constants of the verified Task 8C controlled-fall cohort.

These values were verified against the recovered recorder and the ten
original execution receipts. They are fixed in code so that a manifest and
receipt set that agree with each other, but describe a different experiment,
cannot change the cohort: build_cohort.py refuses any handoff that differs
from them, and every step that reads cohort.json refuses a file whose
SHA-256 is not COHORT_SHA256.

Changing any value here changes the experiment and needs a reviewed commit.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

VERIFIED_SEEDS = tuple(range(20261124, 20261134))  # 20261124 .. 20261133
VERIFIED_TARGET_OBJECT = "cream_cheese_1"
VERIFIED_BODY_ID = 22
VERIFIED_BODY_NAME = "cream_cheese_1_main"
VERIFIED_FORCE_WORLD_N = (0.75, 0.0, 0.0)
VERIFIED_PULSE_OFFSET_AFTER_FRAME10_S = 0.70
VERIFIED_PULSE_START_S = 1.20
VERIFIED_PULSE_DURATION_S = 0.05
VERIFIED_PULSE_NATIVE_STEPS = 25
VERIFIED_SETTLING_STEPS = 10
VERIFIED_HOLD_STEPS = 247
VERIFIED_TERMINAL_FRAME = 257

# SHA-256 of the committed cohort.json built from these values and the handoff.
COHORT_SHA256 = "e1d94d24e66a8b5ec3a9749209bf6d232dc34768d3427e3d9119390758bbbe3c"


class UnverifiedCohort(ValueError):
    """cohort.json is not the pinned, verified cohort."""


def load_verified_cohort(path) -> dict:
    """Load cohort.json only if its SHA-256 equals the pinned value (hashed and parsed from one read)."""
    data = Path(path).read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual != COHORT_SHA256:
        raise UnverifiedCohort(f"{path}: SHA-256 {actual} is not the pinned verified cohort {COHORT_SHA256}")
    return json.loads(data.decode("utf-8"))

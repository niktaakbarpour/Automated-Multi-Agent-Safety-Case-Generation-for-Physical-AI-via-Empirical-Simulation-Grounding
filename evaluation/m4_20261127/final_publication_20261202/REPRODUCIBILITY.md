# Final audit reproducibility and artifact handling

This package is a CPU-only analysis and publication consolidation of frozen saved results. It does not invoke model inference, access GPUs, or alter experiment outputs.

## Supplementary analysis

From the repository root, use an isolated Python 3.12 environment with the repository-pinned CPU dependencies, and authorized source result directories:

```sh
python -m venv /tmp/traceaudit-final-audit
/tmp/traceaudit-final-audit/bin/python -m pip install \
  -r requirements-m4-cpu.lock -r requirements.txt \
  -r drafter/requirements.txt -r critic/requirements.txt \
  -r evaluation/r1_v4/requirements.txt
/tmp/traceaudit-final-audit/bin/python \
  evaluation/m4_20261127/final_publication_20261202/analyze_supplementary_v2.py \
  --supplementary-root /path/to/supplementary_gpu_20261201 \
  --fresh-root /path/to/task8b-execution-retrieved-20261201/fresh_genuine \
  --out /tmp/supplementary-derived-v2
/tmp/traceaudit-final-audit/bin/python \
  evaluation/m4_20261127/final_publication_20261202/build_supplementary_publication_v2.py \
  --supplementary-root /path/to/supplementary_gpu_20261201 \
  --fresh-root /path/to/task8b-execution-retrieved-20261201/fresh_genuine \
  --out /tmp/supplementary-derived-v2
/tmp/traceaudit-final-audit/bin/python -m unittest \
  evaluation.m4_20261127.final_publication_20261202.test_analyze_supplementary \
  evaluation.m4_20261127.final_publication_20261202.test_supplementary_v2 -v
sha256sum -c evaluation/m4_20261127/final_publication_20261202/SHA256SUMS.txt
```

The historical v1 scorer and output tables remain unchanged. Final E3 results use representation-aware evaluator v2, which implements the same frozen criteria while losslessly mapping raw proposals to accepted or rejected production findings. The v2 analysis verifies E2 generation and production-validation records, Critic argument/request bindings where exact request objects were saved, and conditional skip reasons from recorded upstream outcomes. It writes derived tables only to the selected output directory and does not read sealed cases or confidential review submissions. E1's three serialized second-Critic request objects were not retained; their reports bind to the exact revised argument bundle but cannot be independently rehashed against those missing request objects.

`render_figures.swift` uses macOS CoreGraphics/CoreText and produces vector PDF/SVG and raster PNG outputs. The v1 E3 figure is retained; the corrected figure is `figures/E3_CRITIC_DETECTION_V2.*`.

## Frozen source locations

- Original M4 protocols and results: `evaluation/m4_20261127/`.
- RQ1 Phase 5K publication package: `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/`.
- Supplementary E1–E3 raw result packages: external authorized project result directories; this public package carries derived tables and hash/provenance records, not raw response payloads or confidential review keys.
- Task 8B and fresh integrated execution: external authorized transfer package. Public provenance uses repository-relative or sanitized paths.

Private human-review packets, answer keys, restricted evidence, and confidential human-evaluation files are not included in this PR. Blinded review materials remain separately permissioned.

## Integrity

`SHA256SUMS.txt` covers the 80 intended publication files, excluding itself, Python `__pycache__` directories, and `.pyc`/`.pyo` files. The repository `.gitignore` also excludes bytecode and cache directories. Verify from the repository root with `sha256sum -c evaluation/m4_20261127/final_publication_20261202/SHA256SUMS.txt` (or `shasum -a 256 -c` on macOS).

To regenerate the manifest, run this from the publication package directory; the explicit filters keep test-generated caches out of future manifests:

```python
from pathlib import Path
import hashlib

root = Path.cwd()
manifest = root / "SHA256SUMS.txt"
files = sorted(
    p for p in root.rglob("*")
    if p.is_file()
    and p != manifest
    and "__pycache__" not in p.parts
    and p.suffix not in {".pyc", ".pyo"}
)
manifest.write_text("".join(
    f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root).as_posix()}\n"
    for p in files
), encoding="utf-8")
```

Source-manifest discrepancies are documented in `INPUT_SOURCE_CHECKSUM_AUDIT.csv` and `tables/SUPPLEMENTARY_SOURCE_PROVENANCE_FINDINGS.csv`; original manifests remain immutable.

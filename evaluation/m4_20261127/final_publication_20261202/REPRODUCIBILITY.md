# Final audit reproducibility and artifact handling

This package is a CPU-only analysis and publication consolidation of frozen saved results. It does not invoke model inference, access GPUs, or alter experiment outputs.

## Supplementary analysis

From the repository root, with the authorized local source result directories available:

```sh
python3 evaluation/m4_20261127/final_publication_20261202/analyze_supplementary.py \
  --supplementary-root /path/to/supplementary_gpu_20261201 \
  --fresh-root /path/to/task8b-execution-retrieved-20261201/fresh_genuine \
  --out /tmp/traceable-audit-tables
python3 -m unittest evaluation.m4_20261127.final_publication_20261202.test_analyze_supplementary -v
```

The analysis uses the frozen E3 scoring predicates and request-bound records. It writes derived tables only to the selected output directory. It does not read the sealed held-out cases, human-review keys, or confidential review submissions.

`render_figures.swift` uses macOS CoreGraphics/CoreText and produces vector PDF/SVG and raster PNG outputs from the checked-in derived tables. Historical figures copied into this package are retained as source figures and are not modified.

## Frozen source locations

- Original M4 protocols and results: `evaluation/m4_20261127/`.
- RQ1 Phase 5K publication package: `evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/`.
- Supplementary E1–E3 raw result packages: external authorized project result directories; the public package carries only de-identified derived tables and hash/provenance records.
- Task 8B and fresh integrated execution: external authorized transfer package. Exact source file paths and hashes are recorded in the supplementary reconciliation table.

Private human-review packets, answer keys, original model responses, restricted evidence, and confidential human-evaluation files are not included in this PR. Blinded review materials are stored separately with restricted filesystem permissions.

## Integrity

`SHA256SUMS.txt` covers all files under this publication package except itself. Verify from the package directory with `shasum -a 256 -c SHA256SUMS.txt`. Source-manifest discrepancies are documented in `INPUT_SOURCE_CHECKSUM_AUDIT.csv`; do not rewrite the original source manifests to make them appear consistent.

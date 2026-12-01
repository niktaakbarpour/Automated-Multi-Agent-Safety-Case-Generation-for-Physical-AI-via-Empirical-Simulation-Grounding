# Reproducibility

## Environment used

- macOS arm64, CPU-only.
- CPython 3.12.16.
- `jsonschema==4.19.1`, `h5py==3.12.1`, `numpy==2.5.5` in an isolated virtual environment under `/private/tmp`.
- `h5py` was needed for an import in the registry/Checker validation module; no HDF5 trajectory was opened by the experiment.
- Critic invoked with `NullLLM`; GPU and model inference were not used.

## Reproduce

From repository root, create a suitable Python 3.12 CPU environment with the versions above plus the repository's declared dependencies. Then run:

```sh
python evaluation/m4_20261127/integration/task8a_r1v3/validate_generated_argument.py
python evaluation/m4_20261127/integration/evidence_grounding_robustness/run_evaluation.py --freeze
python evaluation/m4_20261127/integration/evidence_grounding_robustness/run_evaluation.py --run
python evaluation/m4_20261127/integration/evidence_grounding_robustness/analyze_results.py
swift evaluation/m4_20261127/integration/evidence_grounding_robustness/render_figures.swift evaluation/m4_20261127/integration/evidence_grounding_robustness/results
python -m unittest evaluation.m4_20261127.integration.evidence_grounding_robustness.test_robustness_artifacts -v
```

`--freeze` checks the original request/argument/report binding and writes a source-bound protocol and case manifest. For a byte-for-byte protocol reproduction, its parent and validator hashes must match the checked-in frozen protocol. `--run` refuses changed parents, validators, runner or protocol. It mutates in-memory copies only and writes under `results/`. A rerun will have different runtime measurements and therefore different result checksums, although the deterministic decisions should match. Do not rerun with changed validator source and describe it as this frozen study.

## Integrity checks

`PROTOCOL.json` binds parent and validator source SHA-256 values and the runner digest. `MUTATION_MANIFEST.json` repeats the per-case expected outcomes and binds the protocol. Each per-case CSV row contains hashes of the mutated request/argument payload, the preserved generation report and the parent artifacts. `PROVENANCE.json` records source hashes, environment and preservation boundaries. Verify committed publication files with:

```sh
shasum -a 256 -c evaluation/m4_20261127/integration/evidence_grounding_robustness/SHA256SUMS.txt
```

The Task 8A source `ARTIFACT_SHA256SUMS.txt` is separately verified by the runner. Parent files and historical metrics are not included as write targets.

# Dataset, model, recording, and asset availability

The repository MIT license applies to original project software. It does not apply to datasets, recordings, models, simulation assets, or derived artifacts.

## Public repository contents

The repository contains frozen, often sanitized or pseudonymized experimental rows, saved model responses, publication tables and figures, evidence manifests, and selected human-review records. Their presence does not grant rights to redistribute upstream data or confer a license on personal or reviewer information. Review the package-specific README and provenance before reuse.

## Inputs not bundled

- RQ1 source recordings, evidence database, and bound artifacts require the authorized source tree described in `evaluation/m4_20261127/integration/EXPERIMENT_REPRODUCTION_INDEX.md`.
- RQ2 trajectory recordings and private source bindings are not included. Public scoring rows support limited saved-result checks only.
- RQ4 confidential review bindings, blind keys, and original response bundles are not included.
- F07 trajectory and approved-label inputs and F12 bound RQ4 detail inputs are unavailable in the public repository. Their exporters stop with an explicit blocked status when these inputs are absent.
- Pretrained model weights are obtained from their upstream model repositories and remain subject to those repositories' terms and access requirements.

## Local dataset interface

When an authorized dataset package is available, set `M6_DATA_ROOT` to its extracted root and run:

```sh
python scripts/prepare_datasets.py --data-root "$M6_DATA_ROOT" --manifest "$M6_DATA_ROOT/M6_DATA_MANIFEST.json"
```

The manifest format uses repository-relative paths, byte sizes, and SHA-256 digests. The validator does not download or copy large datasets. It reports missing, size-mismatched, and digest-mismatched inputs without printing file contents. No Zenodo DOI has been assigned in this repository. When the separately managed dataset release publishes, its DOI, archive name, access terms, and authoritative digest must be added here and to the manifest documentation before a download command is advertised.

Do not redistribute source recordings, benchmark assets, reviewer submissions, or model weights unless their owners' current terms explicitly allow it.

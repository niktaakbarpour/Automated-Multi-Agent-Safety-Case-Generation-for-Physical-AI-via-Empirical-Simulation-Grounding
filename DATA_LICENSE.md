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
- LIBERO's upstream README identifies code as MIT and demonstrations as CC BY 4.0, while Hugging Face dataset cards have been reported as Apache-2.0. This conflict is tracked in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md); obtain upstream clarification before redistributing those datasets.

## Local dataset interface

When an authorized dataset package is available, set `M6_DATA_ROOT` to its extracted root and `M6_RUN_INPUTS` to a clean experiment input directory, then run:

```sh
python scripts/prepare_datasets.py \
  --data-root "$M6_DATA_ROOT" \
  --manifest "$M6_DATA_ROOT/M6_DATA_MANIFEST.json" \
  --prepare-to "$M6_RUN_INPUTS"
```

The manifest contains `files` entries with `path`, `size_bytes`, `sha256`, and an optional `destination` relative to the experiment input root. Validation rejects missing files, wrong sizes or hashes, duplicate paths, traversal, and symlink escapes. Once the entire manifest validates, `--prepare-to /path/to/experiment-inputs` maps each file to its destination using symlinks by default; use `--mode copy` only if the experiment requires physical copies. The script refuses to overwrite an existing path. A passing local-manifest test does not establish dataset provenance: obtain the manifest and hashes from the authorized dataset owner.

The current script implements the local-directory and file-manifest interface; it does not download from Zenodo. No DOI is assigned here. When the separate dataset release is available, add its verified DOI and version, record URL, archive filename, access terms, archive size and SHA-256, and a tested safe download/extraction step. Then validate the extracted files with the existing `files` manifest and the command above. Keep a local `M6_DATA_ROOT` path as an alternative. Do not add a DOI or advertise a downloader until the recovery session supplies the authoritative record and manifest.

Do not redistribute source recordings, benchmark assets, reviewer submissions, or model weights unless their owners' current terms explicitly allow it.

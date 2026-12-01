# Condition B CPU preflight v2

This separately versioned preflight corrects the request-hash representation mismatch without changing the frozen
`prompt_remediation_v1` package, its registry, or its historical checksum manifests. It checks the raw bytes of all
three saved Condition A request files against their frozen registry SHA-256 values, compares each parsed request
canonically to the rebuilt request, and invokes the integrated production `condition_b_bindings` check on the
seed-42 saved request.

It also verifies the existing report/approval bindings, package and prompt hashes, response schema, all saved
Condition A result/reply hashes, model settings, approved source blobs, pinned ancestry, and clean checkout. It is
CPU-only, does not write a report, and sends no model requests.

Run from any directory with Python 3.12 and the integrated checkout's dependencies:

```sh
python evaluation/m4_20261127/integration/task8b_revision_r1v3/preflight_v2/CPU_PREFLIGHT.py \
  --execution-root /path/to/clean/integrated-checkout \
  --runs-root /path/to/original-task8b-run
```

The frozen v1 `CPU_PREFLIGHT.py` and all v1 manifests remain unchanged. The v2 script has its own `SHA256SUMS.txt`.

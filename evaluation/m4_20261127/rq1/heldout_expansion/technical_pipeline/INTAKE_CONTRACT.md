# RQ1 held-out reference intake contract

This contract is an additive machine encoding for the string-valued columns in `RYIAD_AUTHORING_PACKAGE/BLANK_QUERY_REFERENCE_FORM.csv`. It does not change the form/schema and does not author any question or answer. Ryiad remains responsible for every substantive field. A row is only eligible after the independent verifier has accepted the complete authored file and an authorized freeze record binds its exact SHA-256.

## Encodings

JSON is UTF-8, compact or pretty-printed JSON inside the existing CSV cell. IDs and selectors are case sensitive. Saved-frame endpoints are inclusive saved-frame indices; no interpolation or continuous-time claim is implied.

- `requested_object_ids`: JSON array of exact object IDs from `SOURCE_CAPABILITIES.csv` (or `robot0`, `main_table`, `*` only where supported by the selected evidence family).
- `requested_temporal_scope_saved_frames`: nonempty JSON array of `{ "start_frame": integer, "end_frame": integer }` intervals. Each must be ordered and inside the execution's saved-frame bounds.
- `requested_evidence_obligations`: JSON array of unique objects with `obligation_id`, `measurement_type`, `object_id`, `frame_start`, `frame_end`, `evidence_ids`, and `selector`. Optional `required_properties` is allowed. Each evidence ID/selector must bind to an indexed record for that exact execution, task, variant, requirement and version. The referenced saved interval must be supported by the source index. This is an authored obligation, not an observed retrieval result.
- `required_families`: JSON array of unique requested measurement types; it must equal the obligation measurement-type set. The current retrieval implementation uses a different family vocabulary; the mapping gate fails closed unless each authored type is explicitly supported by the implementation contract.
- `required_record_ids`: JSON array equal to the union of evidence IDs in obligations. Empty IDs are allowed only when the corresponding obligation is explicitly listed as unsupported/missing.
- `expected_source_and_scope_checks`: JSON object with `execution_id`, `task_id`, `variant_id`, `source_sha256`, `requirement_id`, and `requirement_version`, each exactly bound to the authoring-package evidence index. It also contains `evidence_bindings`, a list with one `{ "evidence_id", "source_sha256", "selector" }` entry for every unique required record ID. The latter hash and selector bind the cited evidence itself (which can be a document or another artifact, not the trajectory). Extra human-authored checks may be included as text in an optional `notes` property.
- `unsupported_or_missing_obligation`: JSON array of `{ "obligation_id": string, "reason": nonempty string }` entries. Empty means no explicitly unsupported obligation.
- `expected_abstention_if_any`: JSON object `{ "expected": boolean, "rationale": nonempty string }`. Expected abstention must agree with whether any required obligation is explicitly unsupported/missing. This is a reference answer to be independently reviewed, never inferred by this tooling.
- `unique_formulation_confirmed`: exactly `yes` after Ryiad's review; `reference_author_verification`: exactly `complete` after Ryiad signs the authored row set. Intake does not change these values.

The validator checks identity, type, referential integrity and interval bounds. It cannot establish semantic correctness of a question/reference. That is the independent-verification gate's role. Blank/incomplete rows remain pending; they are not errors to be filled by the pipeline.

## Independent verification and authorized freeze gates

The verifier must create an external verification record containing status `VERIFIED`, verifier identity, exposure declaration, authored CSV SHA-256, source package manifest SHA-256, the exact 60 `reviewed_case_ids`, and unresolved issue count `0`. The authorized reference freeze record must contain status `FROZEN`, author CSV SHA-256, verification-record SHA-256, source package manifest SHA-256, authorizing owner, authorization reference, and UTC timestamp. Both records are supplied by authorized operators and are not created by this pipeline. The runner rejects missing, malformed, mismatched or non-frozen records and checks every capability-index execution against exact task, variant and trajectory hash in both pinned backend stores.

The records and reference CSV may contain private scientific material and must be stored outside public GitHub commits and access-controlled storage. No human submissions are included in this repository.

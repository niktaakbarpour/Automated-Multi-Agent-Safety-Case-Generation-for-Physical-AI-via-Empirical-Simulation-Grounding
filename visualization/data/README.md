# Restricted input contracts

The repository contains schemas only. It does not contain physical recordings, trajectory measurements, private approval records, or RQ4 local revision outputs.

## F07 controlled-fall trajectories

F07 stays blocked unless all inputs are supplied from authorized sources:

1. `--trajectory-csv`: selected measurements, with the columns in `controlled_fall_schema.csv`.
2. `--approved-labels-csv`: approved physical outcomes, with `controlled_fall_labels_schema.csv`.
3. `--source-manifest`: an approved `controlled-fall-source-binding/1` JSON manifest.
4. `--source-manifest-sha256`: the manifest SHA-256 obtained independently from the authorized data custodian.

The source manifest binds the byte digests of both input CSVs, every source observation table, every approved-label source table, and every physical recording. Source-observation tables use `controlled_fall_source_observations_schema.csv`; they bind each source frame, object, initialization, time, position, contact state, extraction record, and recording digest. Label-source tables use `controlled_fall_source_labels_schema.csv` and bind the approval record to its group, initialization, condition, object, and outcome. The plot input rows must match these source rows exactly.

Allowed `condition` values are `perturbation` and `sham`. `approved_outcome` is one of `support_loss`, `no_support_loss`, or `insufficient_information`. Support/contact states are `yes`, `no`, `unresolved`, or blank. Frames must be unique and non-negative, ordered with strictly increasing finite timestamps; positions and timestamps must be finite. Each matched group uses one designated object and initialization and includes both conditions, each with exactly one approved outcome. Duplicate labels, source record IDs, and frame identities are rejected.

The validator checks file digests, row identity and equality with the checksum-bound observation/label artifacts, and the external manifest digest. It does not decode video or independently re-assess human reference labels; the authorized extraction artifact and its independently supplied manifest digest provide that source-level attestation. Synthetic files in automated tests are software fixtures only and are never treated as empirical inputs.

## F12 revision comparison

F12 requires `--rq4-detail-root` pointing to a separately authorized local RQ4 artifact tree. It selects only the output identity `P2-M1c:Q:r1` after verifying the response bundle against the digest in published RQ4 provenance, the individual response/reply digest, the archived revision-result checksum, the frozen request identity, exact proposal-to-response equality, exact applied-statement equality, and the finalized public output judgment. Raw response bundles and local revision statements are not shipped in this package. If any link is absent or inconsistent, F12 generation fails closed.

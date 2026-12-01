# Final R1 v3 GPU handoff

Use `python -m integration.framework run` and the command blocks in the
[single-entry Hestia runbook](SINGLE_ENTRY_RUNBOOK.md).

- **Condition B** uses the original Task 8B run folder, the saved first Critic report
  and its matching approval. Run the versioned CPU preflight before inference.
  Use a clean checkout containing the approved runner and request-binding fix.
- **Fresh development run** uses the runbook's fresh-draft command. If a finding
  needs a decision, record it in the approval form and resume in a new output
  folder using the saved Drafter and first Critic reports.

For each accepted Revision, review the report in the seed's `model-second/`
directory. Use `FOLLOWUP_MODEL.json` for the validated comparison or
`SECOND_CRITIC_FAILURE.json` for a failed attempt. The framework manifest
lists failed seeds and keeps human reasoning review required.

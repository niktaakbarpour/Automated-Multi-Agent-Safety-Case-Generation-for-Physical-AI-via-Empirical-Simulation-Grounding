# Restricted-history sanitization plan

## Confirmed scope

The contents-reviewed reviewer return archive is the confirmed confidential
Git object. Its package report restricts it to coordinator use. The byte-exact
Git blob ID is `2ba186aa1866392d99b2c6dfbaf01474524da1ca`. A reachable-object
search found one copy of those bytes at the known return path; no alternate
filename with identical bytes was found. No credential was found in this
archive. The two current-tree email-regex matches are synthetic test fixtures,
not contact data.

No other tracked file was positively confirmed confidential by its contents
and package instructions in this focused scope. AI-generated annotations,
authorized/pseudonymized review evidence, the restricted original return, and
unlocated coordinator-only materials must remain distinct classifications.
Do not include the separately recovered dataset or its staging files in this
rewrite.

## Disposable trial evidence

An isolated mirror at `/private/tmp/m6-sanitize-trial/repo.git` was rewritten
with a built-in index filter that removes the exact ZIP blob by object ID. This
also removes byte-identical copies regardless of filename. It covered all 87
locally available refs. After deleting the filter's backup refs and pruning
unreachable objects:

- no ref tip contained the archive path;
- no reachable commit referenced the blob;
- the original blob was absent from the disposable repository's object store;
- all 2,977 entries in the main tree matched the source except the archive;
- main retained all 276 commits and identical author/committer metadata; and
- the sanitized main checkout passed all 80 publication checksums.

The trial leaves the original repository untouched. The built-in `filter-branch`
used for the trial is deprecated and is not the proposed production tool.
Production should use a fresh clone and current `git-filter-repo` with
`--sensitive-data-removal`, which records changed refs and first changed
commits for GitHub cleanup.

An additional all-ref trial combined ZIP removal with selective redaction of
the account-specific HPC and home-directory prefixes. Structural checks
passed: all 87 refs remained; the ZIP path and blob were absent from reachable
history and the pruned object store; no targeted path prefixes remained in
reachable text blobs; all 87 first-parent commits and author/committer metadata
records were preserved; and the main tree exactly matched the source after
the declared text substitutions and ZIP removal. The 80 publication
checksums also passed. However, `integration/verify_saved_fixture.py` then
failed its recorded byte-size assertion for
`artifacts/models/drafter.argument.json`, because path redaction changed a
source-bound fixture. Broad text redaction therefore cannot be applied as a
provenance-preserving operation without a reviewed derivative and updated
digest/size records. Treat that path-redaction trial as **not cleared for
distribution** and do not use it as the production rewrite. The successful
archive-only trial remains the validated history-removal baseline. Authors
must separately approve derivative changes to path-bearing evidence and its
manifests.

## Author-approved production procedure

The owner first keeps the original repository private during the operation,
freezes pushes, and confirms that the team accepts rewritten commit IDs. Keep a
restricted backup of the original repository and private provenance before
filtering. Install `git-filter-repo` 2.47 or later, then use a fresh clone:

```sh
git clone https://github.com/niktaakbarpour/Automated-Multi-Agent-Safety-Case-Generation-for-Physical-AI-via-Empirical-Simulation-Grounding.git m6-history-clean
cd m6-history-clean
printf '%s\n' 2ba186aa1866392d99b2c6dfbaf01474524da1ca > ../m6-confidential-blob-ids.txt
chmod 600 ../m6-confidential-blob-ids.txt
git filter-repo --sensitive-data-removal \
  --invert-paths \
  --path evaluation/r1_v3_ai_assisted_human_verification_20261030/human_evaluator_2/source_ai/reviewer_2_R1_20_return.zip \
  --strip-blobs-with-ids ../m6-confidential-blob-ids.txt
```

The path filter removes any historical version at that path; the blob-ID filter
removes exact-byte copies at other names. Inspect every changed ref, check
`.git/filter-repo/changed-refs` and the first-changed-commit notice, scan all
reachable object paths and ZIP content digests, and rerun the scientific and
80-entry checksum validation before any remote update. The disposable trial
verified the archive removal and preservation invariants; it did not prove
GitHub's hidden pull-request refs or forks were included.

## Selective path redaction

Absolute paths are not all sensitive. Repository-relative paths, standard
temporary paths, and non-identifying shared paths can remain as provenance.
Only the home-directory and HPC account-prefix components identified in the
private clearance record need author-reviewed treatment. For a public
derivative, replace those specific prefixes with `$HOME` or a documented
`$M6_PROVENANCE_ROOT` token using an expressions file stored outside the repo
with restrictive permissions. Do not add broad patterns that rewrite every
absolute path. Preserve the unmodified source files, original checksums, and
exact source-root mapping in the restricted original repository. For each
redacted hash-bound file, write a derivative checksum and transformation
record; do not present its old checksum as validating the modified bytes.

The replacement expressions must be prepared and reviewed by the repository
owner because they contain the exact path prefixes. This checkout intentionally
does not embed those private strings. The two synthetic email test fixtures
are not replacements; genuine Git author metadata remains unchanged in the
successful archive-only trial.

## GitHub follow-through after an approved rewrite

Do not run any of these operations without explicit owner approval.

1. Recheck branches and tags on the server after the mirror rewrite. Only when
   the fresh clone contains every writable server ref, the expected ref
   deletions are understood, and CI/data checks pass, update branch/tag refs
   with GitHub's sensitive-data-removal procedure. A mirror push is forceful
   and can overwrite or delete remote refs; it was not run here.
2. Pull-request refs are GitHub-managed and read-only. Record affected PR refs
   from `.git/filter-repo/changed-refs`; request GitHub Support to dereference
   or remove affected internal PR refs and cached views, and to garbage-collect
   the old objects. Support may retain PR conversation text, so check bodies,
   comments, reviews, and quoted content separately.
3. Identify public forks through GitHub's network/fork views. Ask fork owners
   to remove the tainted history or delete their forks. GitHub cannot clean
   third-party clones; notify collaborators to discard old clones and clone
   the rewritten history anew. They must not merge old histories back.
4. Verify the repository's new remote refs and GitHub Support confirmation
   before restoring the intended visibility or creating any release tag.

### Rollback procedure

Before any remote update, rollback is simply to discard the disposable
sanitized clone and recreate it from the protected bundle; the source
repository remains the untouched recovery point. Verify the bundle before
recovery:

```sh
git bundle verify /secure/private/path/original-all-refs.bundle
git clone --mirror /secure/private/path/original-all-refs.bundle m6-original-recovery.git
git --git-dir=m6-original-recovery.git show-ref
```

If a remote rewrite has already started and a validation fails, keep the
GitHub repository private, stop all ref updates, preserve the sanitized
candidate and logs, and contact GitHub Support again. Do not push the original
bundle to a public repository: that would restore the restricted object. Any
restoration of original refs is an owner-approved recovery action and must
remain private; public access is restored only after another full sanitization
and support-side cleanup verification.

### Ref and fork inventory commands

Run these only against the approved sanitized clone and an authenticated
GitHub CLI session. Save the output in the private incident record; it can
contain repository and ref metadata.

```sh
# Local sanitized refs and filter-repo's affected-ref report
git for-each-ref --format='%(refname) %(objectname)'
cat .git/filter-repo/changed-refs
cat .git/filter-repo/first-changed-commits

# GitHub branches, tags, pull requests, and public forks
gh api --paginate repos/niktaakbarpour/Automated-Multi-Agent-Safety-Case-Generation-for-Physical-AI-via-Empirical-Simulation-Grounding/branches --jq '.[].name'
gh api --paginate repos/niktaakbarpour/Automated-Multi-Agent-Safety-Case-Generation-for-Physical-AI-via-Empirical-Simulation-Grounding/tags --jq '.[].name'
gh api --paginate 'repos/niktaakbarpour/Automated-Multi-Agent-Safety-Case-Generation-for-Physical-AI-via-Empirical-Simulation-Grounding/pulls?state=all' --jq '.[] | [.number,.state,.head.ref,.head.sha] | @tsv'
gh api --paginate repos/niktaakbarpour/Automated-Multi-Agent-Safety-Case-Generation-for-Physical-AI-via-Empirical-Simulation-Grounding/forks --jq '.[].full_name'
```

Compare the server branch/tag list to the sanitized mirror before any write.
Do not push a mirror blindly: it can overwrite legitimate refs and delete
branches or tags. GitHub's `refs/pull/*` are read-only and must be handled by
Support. After the owner approves the final ref map and Support confirms the
PR-ref/cache cleanup plan, update only the approved branch and tag refs using
GitHub's sensitive-data-removal procedure. Do not restore public visibility
until the new refs and Support's cleanup are verified.

### GitHub Support request template

Submit this through GitHub Support after the sanitized rewrite is complete.
Attach the affected `refs/pull/*/head` list and first-changed-commit report
privately; do not attach or paste the restricted archive.

> We are removing a confidential reviewer-return archive from the history of
> `niktaakbarpour/Automated-Multi-Agent-Safety-Case-Generation-for-Physical-AI-via-Empirical-Simulation-Grounding`.
> The repository was public before containment. We have rewritten all
> owner-controlled branches and tags and verified the archive blob is absent
> from their reachable histories. Please identify and dereference affected
> read-only pull-request refs, purge cached views that expose the removed
> object, and garbage-collect the unreachable repository object where
> supported. The affected PR refs and first changed commits are in the
> attached private report. Please confirm which server-side copies or views
> cannot be purged so we can document residual exposure.

GitHub's current instructions cover rewriting all branches/tags/refs, counting
affected `refs/pull/*/head` entries, contacting Support for cached views and
PR refs, and coordinating fork/clone cleanup; see the
[GitHub sensitive-data removal procedure](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

The local sanitized trial was made from the local snapshot at source commit
`55fe7bd43ebe5d6f9866fc0b945284bf25e50f74`, not from the current GitHub ref
snapshot. That trial had 87 refs: 79 reached the restricted blob; 85 tip IDs
changed in the rewrite; two tips were unchanged. The private sidecar
`local-ref-rewrite-map.tsv` records every local ref and old/new tip. A
read-only GitHub API check on 2026-12-06 found 84 server branches, with `main`
advanced from local `3132af4` to `80eadad` and a `release/final-licensing`
branch absent from the local snapshot. It also found 88 PRs: PR refs 9–88
have heads whose history reaches the restricted archive; PRs 1–8 predate it.
The API reported zero public forks at that time. Shell DNS prevented a direct
`git ls-remote` check of GitHub's hidden PR refs. Therefore, refresh the full
remote mirror and regenerate the ref map after containment before any
production rewrite; GitHub Support must still confirm hidden PR head/merge
refs and cached objects.

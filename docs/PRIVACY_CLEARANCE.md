# Privacy and credential clearance record

This is a contents-level review of tracked reviewer material and accessible
Git history for the cleanup branch. Sensitive values are intentionally not
reproduced here.

## Reviewer package classification

The requested archive
`evaluation/r1_v3_ai_assisted_human_verification_20261030/human_evaluator_2/source_ai/reviewer_2_R1_20_return.zip`
was opened and its contents were reviewed. It contains seven CSV annotation
files (252 data rows across 52 distinct column names). The CSV headers contain
no direct email, phone, address, or reviewer-name fields; content scans found
no email addresses, filesystem paths, or credential patterns. It does contain
review judgments and free-text annotation columns. Its package report explicitly
states that it is a private coordinator return and must not be shared with the
other evaluator. It is therefore classified **confidential reviewer
submission**, despite the absence of direct identifiers.

The original archive was copied without modification to the local private
retention directory `../private-retained/` and removed from the branch's current
tree. `.gitignore` now excludes that exact return-archive path. The archive's
original digest remains in three frozen provenance manifests. Those manifests
were preserved unchanged; a clean public clone consequently cannot validate
the complete historical package from the ZIP alone. The package validators
that need it must use a locally authorized copy in private verification, or
authors must approve a new public derivative and manifest. The current
historical Git objects still contain the archive. Removing it from this branch
does not clear that history.

GitHub repository metadata identified the repository as public at the time of
this review. The current `origin/main` and `origin/release/m6-final-cleanup`
trees include the archive. The introducing commit is reachable from 79 branch
refs. Of those, the current audit branch tip removes the file; the other 78
branch tips contain it. No tag contains the introducing commit. See the
[sanitization plan](HISTORY_SANITIZATION_PLAN.md)
for the complete scope, disposable-copy results, and GitHub follow-through.

Other tracked review-related CSV files were inspected by headers and structural
classification. The scan covered 132 review/annotation CSVs; none declared
direct email, phone, address or full-name columns. Fifty-seven contained
judgment/label/approval-type fields. They fall into these categories:

- **Public templates:** blank forms and schemas under `human_review_package/`
  and the Task 8A packet.
- **Authorized research evidence:** the published GSN reasoning-review forms
  and reconciled results, whose README identifies the two reviewers as project
  contributors and limits the result to reasoning review of five graphs.
- **Anonymized or pseudonymized evidence:** published adjudication and scoring
  derivatives with package-specific provenance and exclusions.
- **AI-authored evidence, not human ground truth:** the Evaluator 1/2 source AI
  annotation folders. Their package documentation says approval is pending and
  the records are not a frozen reference.
- **Confidential / not cleared for public redistribution:** the reviewer return
  ZIP above and any original reviewer submissions, blind maps, or coordinator
  keys referenced by package instructions. The ZIP was removed from the current
  tree. No remaining package is inferred to be cleared merely because its
  filename is anonymized.

The package instructions classify original independent reviewer submissions
as private returns to the coordinator. The Git history contains historical
copies of some materials, so public access still needs an author-approved
history-remediation decision. No history was rewritten here.

## Credential and personal-path scan

Tracked current files and all 287 accessible commits were scanned for common
API-key, GitHub-token, AWS-key, bearer-token, password-assignment and email
patterns. No GitHub/AWS/bearer/password credential was found. The API-key
pattern matched only synthetic test inputs or documented environment-variable
examples; no live credential was confirmed. No credential-like string is
printed in this report. `.env.example` contains placeholders only and `.gitignore`
excludes `.env` files.

The active `config/project.json` source root previously held a machine-specific
absolute path. The path is now supplied through `M6_SOURCE_RESULTS`; the active
configuration contains no absolute source root. Historical records retain
source locations needed to identify their original bytes. The scan detected
absolute HPC/home path references in 710 tracked text files and private-home
path references in 11 files. The contents scan also covered 132 tracked
review/annotation CSVs (134,656 rows); it found 772 absolute-path occurrences
and populated reviewer/role metadata, but no direct-identifier columns, email
addresses or credential patterns. The ZIP itself has free-text judgment fields,
which is why it remains restricted even without direct identifiers. Many paths
repeat inside frozen result records and provenance manifests. They may reveal
an account name or storage layout. They were not rewritten because doing so
would change frozen evidence and its checksums. **Before public access, authors must approve a provenance-preserving
redaction/remapping plan for current tracked files and decide whether historical
Git history must be rewritten.** Until then, private-path clearance is blocked.

The two email-pattern matches in the current tracked tree were inspected in
context. One is URL user-info in a synthetic network test fixture; the other is
a fake Git identity passed to a temporary test repository. Neither is a contact
address or a real person's email. They are test data, not confidential personal
information. This classification does not cover email addresses in Git commit
metadata: preserve genuine author metadata unless the authors approve a
separate attribution/privacy policy.

## Disposable history-sanitization trial

A mirror of the locally available refs was rewritten only in
`/private/tmp/m6-sanitize-trial/repo.git`. The rewrite removed the reviewer ZIP
blob by object identity, so another path to the exact same bytes would also be
removed. It covered all 87 refs in the mirror. After removing the tool's
temporary backup refs and pruning unreachable objects, no reachable commit or
ref contained the ZIP path or blob, and the blob was no longer in the trial
object database. The main-branch tree, commit count, and author/committer
metadata were identical to the original after excluding only the ZIP. This
trial did not modify the working repository or any remote ref.

The original absolute-path records remain provenance. The active configurable
source path is portable, but a distributable history derivative needs a
reviewed mapping for the account-specific HPC and home-directory prefixes.
Do not rewrite unrelated `/tmp`, repository-relative, or public installation
paths. Keep exact original records in the private provenance copy; if a
hash-bound public record is redacted, publish a derivative with a new checksum
and a transformation manifest that links old and new digests without
publishing the original path. The historical public refs currently still
contain those path strings and require author review before a sanitized
release can be declared clear.

## Public-release remediation required

1. Keep the retained reviewer return archive in authorized private storage and
   remove it from the public Git object history using an approved history
   rewrite; coordinate a safe replacement of the affected manifest and package
   validation evidence without changing scientific results.
2. Review all recorded absolute HPC/home paths and email metadata. Create a
   provenance-preserving redacted derivative or keep the repository private
   until authors approve the disclosure. If history cleanup is authorized,
   rewrite it once and rotate any credential if any is later confirmed.
3. Confirm that each remaining completed human review and pseudonymized
   derivative is authorized for publication; package documentation is evidence
   of intended handling but does not substitute for reviewer consent.

Do not interpret this scan as legal consent, dataset authorization, or a claim
that historical Git objects have been purged.

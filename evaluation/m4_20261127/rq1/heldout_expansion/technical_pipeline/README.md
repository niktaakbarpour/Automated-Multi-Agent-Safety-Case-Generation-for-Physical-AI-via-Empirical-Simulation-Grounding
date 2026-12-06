# RQ1 held-out intake and retrieval tooling

This contribution is preparatory tooling, not an experiment result. Its source
commit is `c2a78c5ff77db71a080ff407078f09ac037dbf79` (Nikta Akbarpour).

The tools validate a fully authored reference form, enforce separate
independent-verification and authorized-freeze records, call the existing
retrieval backend, and score outputs without treating abstentions as negatives.
The synthetic unit tests use no private inputs. Run them from the repository
root:

```bash
python3 -m unittest discover -s evaluation/m4_20261127/rq1/heldout_expansion/technical_pipeline/tests -v
```

An actual evaluation is not currently runnable from the public checkout. It
requires an authorized 60-row reference file, independent verification and
freeze records, pinned evidence database and catalogue matching the hashes in
the separately preserved readiness report, and an approved family mapping.
Semantic/hybrid ranking additionally requires the exact encoder and model
runtime. The runner requires these as explicit arguments, validates the pinned
hashes, and fails closed before retrieval when the review gates are absent.
No reference answers or human review submissions are included here.

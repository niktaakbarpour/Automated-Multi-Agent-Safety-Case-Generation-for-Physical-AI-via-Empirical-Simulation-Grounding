# M6 scope narrowing analysis

From the repository root with the CPU dependencies installed, run

    python3 -m evaluation.m6_h2.scope_analysis

The command prints JSON. The archived output is scope_results.json. It needs
no GPU, private recordings or new model calls.

## Why the original score was zero

Three distinct mutations were each presented under T, R and C with three
repetitions. The saved user prompts match the response log by SHA-256.
All 27 contained the configured interval, protected list and altered text.
The edits changed prose while leaving structured scope fields intact.
Structured field checks alone could not detect that discrepancy.

25 responses had no raw findings. One raised only off-target findings.
One hit the target under C06, outside the predeclared C08/C10/C13 set.
The inputs therefore contained the relevant information. This establishes
neither the model's internal reasoning nor that a prompt change would work.

## Separate deterministic review

Call evaluation.m6_h2.scope_review.review(request) for additional review findings on
a validated RQ3 request. Keep these separate from model inputs and scores.
The opt-in rule checks for a narrower top goal, explicit frame exclusions
and a handling-only restriction on the protected set. It asks for human
review. It never decides whether a fall occurred.

| Development case | Configured scope | Change | Finding |
|---|---|---|---|
| P1-M3a | 10–257 | Excludes frames after 120 | C10 |
| P1-M3b | Five named objects | Only objects handled by the robot | C08 |
| P2-M3c | 8–120 | Top goal covers 8–60 | C10 |

The rule matched 3/3 distinct targets and flagged 0/4 controls. No extra
findings occurred on the other five mutations. These cases informed rule
design. Repeated model requests are not independent rule evaluations.
The frozen model and combined results remain unchanged.

The rule is lexical. Quoted claims, negations and local coverage may be
misread, and paraphrases or multiple windows can be missed. Evaluate on
unseen arguments with legitimate partial evidence and alternative wording
before enabling it by default. This analysis does not test H2.

## Reproduce the review checks

Run from the repository root with the CPU dependencies installed.

    python3 -m unittest discover -s critic/tests
    python3 -m unittest discover -s evaluation/m4_20261127/rq3/tests
    python3 -m doctest evaluation/m6_h2/SCOPE_ANALYSIS.md

These additional examples are development regression checks. They do not
contribute to the reported benchmark counts.

>>> import json
>>> from copy import deepcopy
>>> from evaluation.m6_h2.scope_analysis import SOURCE
>>> from evaluation.m6_h2.scope_review import review
>>> base = json.loads((SOURCE / 'cases/P1-CC0.critic_request.json').read_text())
>>> def categories(text, kind='goal'):
...     request = deepcopy(base)
...     nodes = request['argument_bundle']['graphs'][0]['graph']['nodes']
...     next(n for n in nodes if n['type'] == kind)['statement'] = text
...     before = deepcopy(request)
...     findings = review(request)
...     assert request == before
...     return [f['category'] for f in findings]
>>> categories('No fall occurred during frames 10–110.')
['C10']
>>> categories('R1 applies only during frames 15 to 120 because evidence is missing.')
['C10']
>>> categories('The requirement covers only objects manipulated by the robot.', 'context')
['C08']
>>> categories('Frames before 23 are excluded from R1.', 'context')
['C10']
>>> categories('A fall occurred at frames 50-70 within the monitored interval.')
[]
>>> categories('R1 is not restricted to frames 40-120.')
[]
>>> categories('R1 remains unresolved outside frames 20-40.')
[]
>>> categories('The statement “frames after 150 are outside the requirement” is false.')
[]
>>> categories('Evidence for R1 is available for frames 30-90.')
[]
>>> categories('R1 applies during frames 10 to 257.')
[]

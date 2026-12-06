# Integrated framework workflow source

This Mermaid diagram is the editable workflow figure for
`python -m integration.framework run`. It reflects the stage modes and
conditional control flow documented in `integration/framework.py` and the
single-entry runbook. GitHub renders the diagram below; the Mermaid source can
also be copied into a Mermaid renderer to export a vector figure.

```mermaid
flowchart TD
    A[Validate arguments, model IDs, approvals and fresh external run root] --> B[Rebuild and verify frozen Requirements request]
    B --> C{Retrieval mode}
    C -->|reuse default| C1[Validate bound saved retrieval record]
    C -->|run| C2[Run planner v2 on authorized hash-pinned index]
    C1 --> D{Checker mode}
    C2 --> D
    D -->|reuse default| D1[Verify frozen development-only assessment]
    D -->|replay| D2[Replay sealed Checker execution and compare outputs]
    D1 --> E{Drafter mode}
    D2 --> E
    E -->|saved default| E1[Validate genuine saved Task 8A generation]
    E -->|file| E2[Validate an accepted prior framework generation]
    E -->|generate with explicit authorization| E3[Make one new Drafter request]
    E1 --> F{First Critic input}
    E2 --> F
    E3 --> F
    F -->|saved report supplied| G[Validate saved first-Critic report]
    F -->|otherwise| G1[Call first Critic model]
    G --> H{Actionable finding?}
    G1 --> H
    H -->|no| I[Record completion; skip approval, Revision and second Critic]
    H -->|yes| J[Pause for explicit human approval decision]
    J -->|approved| K[Run Revision for each requested seed]
    J -->|not approved or pending| L[Record stopped or awaiting-decision state]
    K --> M{Revision accepted by validators?}
    M -->|yes| N[Run second Critic once for accepted revision]
    M -->|no| O[Record abstention, refusal or validation failure]
    I --> P[Write framework manifest under run root]
    L --> P
    N --> P
    O --> P
```

All stages write only beneath the new `--run-root`, which must be outside the
repository and must not overlap any input run. The manifest records which
stages ran, reused validated outputs, stopped, or awaited a decision. A
completed status is not a verified safety case.

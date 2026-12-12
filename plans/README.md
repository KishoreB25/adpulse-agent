# Agent Implementation Plan

This folder contains phase-gated implementation plans for the AdPulse marketing-budget allocation agent.

## Execution rules for Antigravity / VS Code agents

1. Read the repository `AGENTS.md`, `problem_statement.md`, `dataset/output_json.md`, `SUBMISSION.md`, and relevant dataset documentation before changing code.
2. Execute one phase at a time, in numerical order. Do not silently skip a phase or start the next phase while the current phase's exit criteria fail.
3. Inspect the actual repository and data before making assumptions. Do not invent database columns, joins, metric definitions, creative labels, or evidence references.
4. Keep business logic deterministic and testable. Use an LLM only where language understanding, synthesis, or visual interpretation adds value.
5. Preserve the exact output CSV contract. Never add columns, change field names, or emit invalid JSON in CSV cells.
6. Do not hardcode case IDs, campaign-specific answers, request labels, or expected allocations. The same implementation must work across the 37 development examples and all 500 scored requests.
7. After each phase, run its tests, report commands and results, list changed files, and state any unresolved risks. Stop on failed tests.
8. Do not fabricate evidence. Every recommendation must be traceable to retrieved source records. If evidence is insufficient, leave the affected budget unallocated and explain why.
9. Keep secrets out of source code, logs, test fixtures, screenshots, and submission archives. Use environment variables and a documented `.env.example`.

## Phase sequence

| Phase | Focus | Main exit condition |
|---|---|---|
| 0 | Repository and dataset reconnaissance | Data dictionary, database schemas, joins, date semantics, media inventory and output contract are verified |
| 1 | Data access and evidence retrieval | Typed, as-of-aware retrieval tools return traceable records |
| 2 | Metric engine and eligibility constraints | Metrics and hard constraints pass deterministic unit tests |
| 3 | Decision planner and allocation engine | Objective-aware plans are generated without exceeding budget or scope/ad limits |
| 4 | Creative intelligence and experiment analysis | Visual claims and A/B comparisons are evidence-grounded and appropriately qualified |
| 5 | Evaluation and robustness | Sample evaluation, regression suite and failure analysis are complete |
| 6 | Full run and submission packaging | All 500 requests produce a schema-valid output and submission artifacts are verified |

## Required final report for every phase

- Objective and scope completed
- Files created or modified
- Commands executed
- Tests passed / failed (include counts)
- Sample inputs and outputs inspected
- Known limitations and unresolved questions
- Explicit decision: pass the phase gate or stop

Start with [Phase 0](./phase-00-reconnaissance.md).

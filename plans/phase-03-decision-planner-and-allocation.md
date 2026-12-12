# Phase 3 — Decision Planner and Budget Allocation

## Objective

Generate defensible budget allocations for all request objectives using retrieved evidence, deterministic metrics and hard constraints. The planner must optimize only where the evidence supports a decision and leave unsupported budget unallocated.

## Dependencies

Phases 0–2 must pass.

## Workflow

1. Define a planner interface that accepts a normalized request, campaign brief, evidence bundle, metric definitions and constraints, and returns a structured candidate plan.
2. Separate responsibilities:
   - deterministic code retrieves evidence, computes metrics, checks eligibility and enforces constraints;
   - the LLM interprets the natural-language request, summarizes trade-offs and drafts rationale;
   - an optimizer or deterministic ranking routine proposes numeric allocations;
   - an independent validator accepts, repairs only safe formatting issues, or rejects the plan.
3. Classify the objective and map it to the correct optimization direction. Never use one generic score for all objectives.
4. Build comparable candidate units (for example, eligible scope/ad combinations) from verified records. Normalize metrics only when definitions and units make comparison valid.
5. Evaluate candidate evidence quality: recency, volume, attribution match, sample size, uncertainty and secondary-metric risk.
6. Estimate marginal returns only if supported by historical spend/performance or a valid experiment. Do not extrapolate a linear spend-response curve from a single aggregate ratio without stating and validating the assumption.
7. Generate candidate allocations under per-item caps and total budget. Consider:
   - maximize confirmed outcomes;
   - minimize cost per qualifying outcome;
   - maximize net value;
   - preserve secondary metric constraints;
   - avoid over-concentration where uncertainty or explicit policy requires it.
8. If candidates are incomparable, have conflicting evidence, violate a guardrail or lack a defensible marginal estimate, keep the unsupported amount unallocated.
9. Produce concise rationale with selected candidates, rejected alternatives, uncertainty and unallocated-budget explanation.
10. Run the independent validator. The final serialized result must be derived from the validated plan, not directly from raw LLM text.

## Tests

- `tests/planner/test_objective_routing.py`: each objective maps to the correct direction and metric.
- `tests/planner/test_candidate_ranking.py`: comparable candidates rank correctly; incomparable candidates are not falsely ranked.
- `tests/planner/test_allocation_optimizer.py`: respects total budget, per-scope/ad caps and non-negativity.
- `tests/planner/test_unallocated_budget.py`: insufficient evidence or capacity leaves budget unallocated.
- `tests/planner/test_secondary_metric_tradeoffs.py`: a candidate breaching a protected metric is rejected or constrained.
- `tests/planner/test_llm_output_validation.py`: malformed, unsupported or constraint-breaking LLM output cannot bypass validation.
- Golden tests: run a small, manually reviewed set of development requests; assert invariants and evidence grounding, not brittle hardcoded prose.

## Expected outcomes

- Objective-aware planner.
- Allocation optimizer with deterministic constraint enforcement.
- Structured decision object ready for serialization.
- Evidence-based rationale and explicit unallocated-budget reasoning.

## Exit criteria

- All objective routes have passing tests.
- No generated plan exceeds budget or applicable caps.
- No ineligible candidate receives spend.
- Unsupported marginal performance claims are rejected.
- The planner can return a valid plan with zero allocations when evidence is insufficient.
- Every recommended allocation has supporting evidence references.

**Stop condition:** A fluent rationale is not proof of a valid allocation. Reject plans that fail deterministic validation.

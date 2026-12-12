# Phase 2 — Metric Engine and Hard Constraints

## Objective

Implement deterministic calculations for each supported request objective and all campaign/request guardrails. This phase establishes the mathematical and policy layer that no LLM output can override.

## Dependencies

Phases 0 and 1 must pass.

## Workflow

1. Translate each campaign brief and request into explicit metric specifications. Do not assume all campaigns define the same numerator, denominator, attribution window, cost treatment or success event.
2. Build a metric registry keyed by verified objective / campaign metric definition. Each metric definition must specify:
   - formula;
   - required source fields;
   - unit and direction (minimize/maximize);
   - attribution and reporting window;
   - treatment of incentive cost and refunds/returns where applicable;
   - minimum sample / confidence requirements, if defined;
   - missing-data behavior.
3. Implement and test objective families present in the requests:
   - cost per qualifying outcome (minimize);
   - net value / contribution (maximize);
   - maximum confirmed outcomes (maximize).
4. Implement secondary metric calculations using the exact operator and limit in the request/brief. Verify denominators and directionality; do not assume every secondary metric is a failure rate.
5. Implement eligibility checks for campaign, scope, ad, dates, status, objective compatibility and any explicit exclusions.
6. Implement budget and cap validation. For allocation variables (x_i), enforce:
   - (x_i geq 0);
   - (x_i leq) the tightest applicable verified scope/ad cap;
   - (sum_i x_i leq B), where (B) is the request's remaining budget.
7. Add minimum viable spend / pacing / inventory restrictions only when they are explicitly supported by source data or challenge rules.
8. Define uncertainty and evidence sufficiency thresholds. If evidence is insufficient to estimate marginal impact safely, return a conservative allocation or leave the unsupported portion unallocated.
9. Build a deterministic validator that re-checks the proposed plan independently of the planner.

## Tests

- `tests/metrics/test_cost_per_outcome.py`: correct numerator, denominator, zero-outcome and missing-outcome handling.
- `tests/metrics/test_net_value.py`: signed contribution and applicable incentive-cost treatment.
- `tests/metrics/test_confirmed_outcomes.py`: only qualifying confirmed outcomes count.
- `tests/metrics/test_secondary_constraints.py`: `<`, `<=`, `>`, `>=` and equality boundaries; correct denominators and units.
- `tests/constraints/test_eligibility.py`: excluded, inactive, future and incompatible scopes/ad are rejected.
- `tests/constraints/test_budget_caps.py`: no negative allocation, no cap breach and no budget overspend.
- `tests/constraints/test_missing_evidence.py`: absent or pending evidence never becomes a fabricated zero.
- Property-based tests: random valid plans remain within caps and budget; invalid plans are rejected.

## Expected outcomes

- Deterministic metric calculation library.
- Explicit eligibility and constraint engine.
- Independent plan validator with machine-readable violation codes.
- Metric definitions traceable to briefs and source fields.

## Exit criteria

- All metric and constraint tests pass.
- Every objective type in the 500-request file has a defined, tested path or a documented safe fallback.
- Secondary constraints are interpreted from their actual operators and definitions.
- Validator rejects every deliberately constructed budget, cap and eligibility violation.
- Missing evidence cannot accidentally improve a metric.

**Stop condition:** Never allow the LLM to invent formulas, waive a hard constraint, or convert missing evidence into a measured result.

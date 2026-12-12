# Decision & Output Contract

Source of truth: `problem_statement.md` and `dataset/output_json.md`.

## `output.csv` Schema

Header (8 columns, exact order):
`case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale`

Formatting rules:
- UTF-8, LF line endings, compact single-line JSON in every `_json` cell.
- Every `_json` cell is a JSON array (`[]` when empty).
- Pending counts use JSON `null`; confirmed zero counts use numeric `0`.

## Hard Invariants

1. **Budget conservation:** `sum(allocation_usd) + unallocated_budget_usd == request.budget_usd` (with `allocation_usd >= 0` and `unallocated_budget_usd >= 0`).
2. **Eligibility & Caps:** Only scopes with `eligible == 1` for `request.case_id` may receive spend. Each `(ad_variant_id, scope_id)` allocation must not exceed `scope.max_spend_usd` or the latest active `ad_limits.max_spend_usd` (or `remaining_capacity`-derived cap).
3. **As-Of Cutoff:** No evidence with `delivery_date > as_of`, `reported_on > as_of`, or `effective_on > as_of` may be used.
4. **Secondary Metric Guardrails:** Evaluate `secondary_metric` using `secondary_operator` (`<=` or `>=`) against `secondary_limit_pct`. Set `meets_limit` to `true`, `false`, or `null` (when pending/unavailable).
5. **Test Feasibility:** `unallocated_budget_usd` is computed from rollout allocations alone; proposed test cost/timing belongs in `comparisons_json` (`estimated_cost_usd`, `available_for_test_usd`, `fits_budget`, and `fits_deadline` when a test deadline is specified).

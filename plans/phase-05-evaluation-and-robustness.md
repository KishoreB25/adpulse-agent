# Phase 5 — Evaluation, Regression and Robustness

## Objective

Measure whether the system follows the challenge contract, retrieves relevant evidence, makes valid comparisons, respects constraints and produces useful recommendations. Find and fix systematic failure modes before the full scored run.

## Dependencies

Phases 0–4 must pass. Keep the evaluator independent from planner internals wherever possible.

## Workflow

1. Implement the evaluation runner for the 37 development requests and their expected output contract.
2. Build deterministic checks first:
   - CSV header and row count;
   - unique and complete case IDs;
   - parseable JSON in every JSON column;
   - required JSON types and field semantics;
   - allocation arithmetic and unallocated-budget arithmetic;
   - per-item caps and eligibility;
   - as-of evidence cutoff;
   - evidence-reference existence;
   - objective/metric consistency;
   - secondary metric guardrails.
3. Add evidence-retrieval evaluation: relevant sources retrieved, required source classes considered, provenance valid and irrelevant evidence minimized.
4. Add comparison evaluation: candidate comparability, aligned time windows, objective alignment, sample adequacy, confounders and uncertainty.
5. Add qualitative review for rationale and creative recommendations. Use a rubric with explicit criteria and examples; do not let a judge override hard deterministic failures.
6. Compare at least three variants on the same development set:
   - deterministic evidence + rules baseline;
   - LLM-assisted planner with deterministic validator;
   - hybrid planner with selective visual/experiment analysis.
7. Record per-case results and aggregate by objective, campaign, evidence availability and failure category.
8. Perform error analysis. Prioritize systematic issues such as wrong join, date leakage, denominator mismatch, duplicate aggregation, invalid comparison, over-allocation or unsupported extrapolation.
9. Add regression fixtures for every discovered bug. Re-run the complete suite after every fix.
10. Evaluate robustness with shuffled request order, repeated runs, missing optional sources, empty result sets and malformed model responses.
11. Track latency, model/tool calls, token use and cost per case. Keep a reproducible configuration snapshot.

## Tests and evaluation artifacts

- `tests/evaluation/test_output_schema.py`
- `tests/evaluation/test_case_coverage.py`
- `tests/evaluation/test_budget_invariants.py`
- `tests/evaluation/test_evidence_references.py`
- `tests/evaluation/test_as_of_integrity.py`
- `tests/evaluation/test_comparison_validity.py`
- `tests/evaluation/test_guardrail_compliance.py`
- `tests/evaluation/test_determinism_and_reproducibility.py`
- `evaluation/run_sample.py`
- `evaluation/metrics.py`
- `evaluation/failure_analysis.md`
- `evaluation/results_sample.csv`
- `evaluation/usage_report.md`

## Expected outcomes

- Reproducible 37-case evaluation.
- Baseline-versus-hybrid comparison.
- Per-case failure report and aggregate metrics.
- Regression suite covering discovered defects.
- Runtime, token and cost report.

## Exit criteria

- All hard schema, arithmetic, eligibility and guardrail checks pass.
- Every case has a recorded evaluation result.
- No known critical data leakage or aggregation defect remains.
- Qualitative scoring is traceable to rubric criteria.
- Performance/cost trade-offs are documented.
- Re-running with the same data/configuration produces equivalent deterministic fields.

**Stop condition:** Do not run all 500 scored cases as a substitute for debugging the 37-case development set.

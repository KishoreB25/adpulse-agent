# AdPulse Agent — Solution Guide

## Setup

```bash
cd code
python -m venv .venv
# Activate venv, then:
pip install -r requirements.txt
cp .env.example .env  # Optional: add GROQ_API_KEY or GEMINI_API_KEY
```

## Reproduce `output.csv`

From `code/` (with `../dataset` present):

```bash
python main.py
```

To run purely deterministically without external API calls:

```bash
python main.py --no-enable-llm
```

This generates:
- `../output.csv` (all 500 scored cases, UTF-8, LF line endings, compact single-line JSON)
- `evaluation/evaluation.md` (independent per-case verdict for every `case_id`)
- `evaluation/usage_report.md` (model call, token, and cost report)

## Architecture

- **Data Layer (`adpulse/data/`):** Read-only parameterized SQLite queries with `as_of` cutoff filtering (`delivery_date <= as_of`, `reported_on <= as_of`, `effective_on <= as_of`) and latest-snapshot deduplication to prevent join inflation. Pending (`NULL` + `settles_on`), unavailable, and measured-zero (`0`) states remain distinct.
- **Metrics & Constraints (`adpulse/metrics/`, `adpulse/constraints/`):** Deterministic calculations for `cost_per_outcome`, `net_value`, and `max_confirmed_outcomes`, secondary guardrails (`<=`, `>=`), scope/ad eligibility, tightest spend caps, and an independent `validate_plan` checker.
- **Optimizer & Planner (`adpulse/optimizer/`, `adpulse/planner/`):** Objective-aware greedy cap-constrained allocator paired with `LLMClient` (Groq/Gemini fallback chain + token/cost tracking). Numeric allocations and constraints are never overridden by LLM output.
- **Creative & Experiment Intelligence (`adpulse/creative/`, `adpulse/experiments/`):** Content-hashed visual inspection cache (`VisualInspector`), `video_segment_metrics` timestamp recommendations, methodological A/B comparison analysis (confounder & sample-adequacy checks), and controlled follow-up test proposals.
- **Independent Evaluator (`evaluation/evaluator.py`):** Re-checks CSV schema, `as_of` integrity, `evidence_refs`, metric recomputation, comparison completeness, and `validate_plan` compliance for every case.

## Reproducibility & Model Costs

- Numeric allocations, metrics, caps, and guardrail checks are 100% deterministic.
- When `GROQ_API_KEY` or `GEMINI_API_KEY` is active, `LLMClient` refines natural-language rationale and logs per-model token counts and estimated costs to `evaluation/usage_report.md`. If keys are absent or an API call fails, it falls back deterministically without altering allocations.

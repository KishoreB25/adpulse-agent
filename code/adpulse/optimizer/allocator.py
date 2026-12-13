"""Deterministic objective-aware ranking and cap-constrained budget allocation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from adpulse.constraints.eligibility import EligibilityResult, check_candidate_eligibility
from adpulse.constraints.validator import AllocationItem
from adpulse.domain.models import DataStatus, EvidenceBundle
from adpulse.metrics.calculator import CandidateMetrics, compute_all_candidates
from adpulse.metrics.economics import is_full_budget_reservation_request
from adpulse.metrics.registry import MetricDirection, get_metric_spec


@dataclass(frozen=True)
class CandidateEvaluation:
    metrics: CandidateMetrics
    eligibility: EligibilityResult
    qualified: bool
    rejection_reasons: tuple[str, ...]


@dataclass(frozen=True)
class OptimizationResult:
    allocations: tuple[AllocationItem, ...]
    unallocated_budget_usd: float
    evaluations: tuple[CandidateEvaluation, ...]
    unallocated_reason: str


def _rank_key(
    ev: CandidateEvaluation,
    direction: MetricDirection,
    objective: str,
    is_reservation: bool = False,
) -> tuple:
    val = ev.metrics.primary.value
    assert val is not None
    if direction == MetricDirection.MINIMIZE:
        return (val, ev.metrics.scope_id, ev.metrics.ad_id)
    if objective == "net_value" and not is_reservation and ev.metrics.spend_usd > 0:
        roi = val / ev.metrics.spend_usd
        return (-roi, -val, ev.metrics.scope_id, ev.metrics.ad_id)
    return (-val, ev.metrics.scope_id, ev.metrics.ad_id)


def optimize_allocations(bundle: EvidenceBundle) -> OptimizationResult:
    """Evaluate all case-scope candidates and allocate budget to qualified ones under caps."""
    req = bundle.request
    spec = get_metric_spec(req)
    is_reservation = is_full_budget_reservation_request(req.question)
    all_metrics = compute_all_candidates(bundle)

    evaluations: list[CandidateEvaluation] = []
    qualified_list: list[CandidateEvaluation] = []

    for m in all_metrics:
        elig = check_candidate_eligibility(bundle, m.scope_id, m.ad_id)
        reasons: list[str] = list(elig.reasons)

        allowed_statuses = (DataStatus.CONFIRMED, DataStatus.PROJECTED) if is_reservation else (DataStatus.CONFIRMED,)
        if m.primary.status not in allowed_statuses or m.primary.value is None:
            reasons.append(f"Primary metric {m.primary.name} is {m.primary.status.value}")
        elif req.objective == "net_value" and spec.unit == "USD" and m.primary.value <= 0:
            reasons.append(f"Net value is non-positive (${m.primary.value})")

        if m.secondary.status != DataStatus.CONFIRMED:
            reasons.append(f"Secondary guardrail {m.secondary.name} is {m.secondary.status.value}")
        elif m.secondary.meets_limit is not True:
            reasons.append(
                f"Secondary guardrail {m.secondary.name} ({m.secondary.value}%) failed {m.secondary.operator} {m.secondary.limit}%"
            )

        if elig.effective_cap_usd is not None and elig.effective_cap_usd <= 0:
            if not any("cap" in r.lower() or "budget" in r.lower() or "limit" in r.lower() for r in reasons):
                reasons.append("Effective spend cap is <= 0")

        is_qualified = len(reasons) == 0
        ev = CandidateEvaluation(
            metrics=m,
            eligibility=elig,
            qualified=is_qualified,
            rejection_reasons=tuple(reasons),
        )
        evaluations.append(ev)
        if is_qualified:
            qualified_list.append(ev)

    qualified_list.sort(key=lambda e: _rank_key(e, spec.direction, req.objective, is_reservation))

    remaining = round(req.budget_usd, 4)
    allocations: list[AllocationItem] = []

    for ev in qualified_list:
        if remaining <= 1e-6:
            break
        cap = ev.eligibility.effective_cap_usd
        alloc_amt = remaining if cap is None else min(remaining, cap)
        alloc_amt = round(alloc_amt, 2)
        if alloc_amt <= 0:
            continue
        allocations.append(
            AllocationItem(
                ad_variant_id=ev.metrics.ad_id,
                scope_id=ev.metrics.scope_id,
                allocation_usd=alloc_amt,
            )
        )
        remaining = round(remaining - alloc_amt, 4)
        if is_reservation:
            break

    unallocated = round(max(0.0, req.budget_usd - sum(a.allocation_usd for a in allocations)), 2)

    if req.budget_usd <= 0:
        unalloc_reason = "Request budget is $0."
    elif not allocations:
        unalloc_reason = "No candidate met all eligibility, confirmed-metric, and secondary guardrail requirements."
    elif unallocated > 0:
        unalloc_reason = (
            f"${unallocated:g} remains unallocated after funding all qualified candidates up to their spend caps."
        )
    else:
        unalloc_reason = "Full budget allocated across qualified candidates within caps and guardrails."

    return OptimizationResult(
        allocations=tuple(allocations),
        unallocated_budget_usd=unallocated,
        evaluations=tuple(evaluations),
        unallocated_reason=unalloc_reason,
    )

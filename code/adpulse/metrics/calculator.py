"""Deterministic primary and secondary metric calculations."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from adpulse.domain.models import DataStatus, EvidenceBundle, MarketingRequest
from adpulse.metrics.economics import (
    ContributionTerm,
    is_full_budget_reservation_request,
    resolve_ad_contribution,
)


@dataclass(frozen=True)
class MetricResult:
    name: str
    value: Optional[float]
    unit: str
    status: DataStatus
    operator: Optional[str] = None
    limit: Optional[float] = None
    meets_limit: Optional[bool] = None


@dataclass(frozen=True)
class CandidateMetrics:
    ad_id: str
    scope_id: str
    spend_usd: float
    impressions: int
    clicks: int
    qualifying_outcomes: Optional[int]
    outcomes_status: DataStatus
    primary: MetricResult
    secondary: MetricResult
    delivery_ids: tuple[str, ...]
    evidence_source_ids: tuple[str, ...]


def evaluate_secondary_operator(value: float, operator: str, limit: float) -> bool:
    """Evaluate a secondary guardrail using the exact operator in the request."""
    if operator == "<=":
        return value <= limit
    if operator == ">=":
        return value >= limit
    if operator == "<":
        return value < limit
    if operator == ">":
        return value > limit
    if operator == "==":
        return value == limit
    raise ValueError(f"Unsupported secondary_operator: {operator}")


def compute_candidate_metrics(
    bundle: EvidenceBundle,
    scope_id: str,
    ad_id: str,
) -> CandidateMetrics:
    """Compute primary and secondary metrics for one (scope_id, ad_id) pair from an EvidenceBundle."""
    req: MarketingRequest = bundle.request
    deliveries = [
        d for d in bundle.deliveries if d.scope_id == scope_id and d.ad_id == ad_id
    ]
    deliv_ids = tuple(d.delivery_id for d in deliveries)
    deliv_id_set = set(deliv_ids)

    spend_usd = round(sum(d.spend_usd for d in deliveries), 4)
    impressions = sum(d.impressions for d in deliveries)
    clicks = sum(d.clicks for d in deliveries)

    matched_outcomes = [
        o
        for o in bundle.outcomes
        if o.delivery_id in deliv_id_set
        and o.event == req.success_event
        and o.stage == "outcome"
    ]

    if not matched_outcomes:
        outcomes_status = DataStatus.UNAVAILABLE
        qualifying_outcomes: Optional[int] = None
    elif any(o.status == DataStatus.PENDING or o.count is None for o in matched_outcomes):
        if any(o.status == DataStatus.UNAVAILABLE for o in matched_outcomes):
            outcomes_status = DataStatus.UNAVAILABLE
        else:
            outcomes_status = DataStatus.PENDING
        qualifying_outcomes = None
    elif any(o.status == DataStatus.UNAVAILABLE for o in matched_outcomes):
        outcomes_status = DataStatus.UNAVAILABLE
        qualifying_outcomes = None
    else:
        outcomes_status = DataStatus.CONFIRMED
        qualifying_outcomes = sum(int(o.count) for o in matched_outcomes if o.count is not None)

    contrib = resolve_ad_contribution(bundle, scope_id, ad_id) if req.objective == "net_value" else None
    primary = _compute_primary(bundle, scope_id, ad_id, spend_usd, qualifying_outcomes, outcomes_status, contrib)

    matched_sec = [
        s
        for s in bundle.secondary_reports
        if s.delivery_id in deliv_id_set and s.metric == req.secondary_metric
    ]
    secondary = _compute_secondary(req, matched_sec)

    extra_src = (contrib.source_id,) if contrib is not None else ()
    source_ids = (
        *deliv_ids,
        *(o.report_id for o in matched_outcomes),
        *(s.report_id for s in matched_sec),
        *extra_src,
    )

    return CandidateMetrics(
        ad_id=ad_id,
        scope_id=scope_id,
        spend_usd=spend_usd,
        impressions=impressions,
        clicks=clicks,
        qualifying_outcomes=qualifying_outcomes,
        outcomes_status=outcomes_status,
        primary=primary,
        secondary=secondary,
        delivery_ids=deliv_ids,
        evidence_source_ids=source_ids,
    )


def _reservation_price_usd(bundle: EvidenceBundle, scope_id: str, ad_id: str) -> float:
    price = bundle.request.budget_usd
    for s in bundle.case_scopes:
        if s.scope_id == scope_id and s.max_spend_usd is not None and s.max_spend_usd > 0:
            price = min(price, s.max_spend_usd)
    for lim in bundle.ad_limits:
        if lim.scope_id == scope_id and lim.ad_id == ad_id and lim.max_spend_usd is not None and lim.max_spend_usd > 0:
            price = min(price, lim.max_spend_usd)
    return price


def _compute_primary(
    bundle: EvidenceBundle,
    scope_id: str,
    ad_id: str,
    spend_usd: float,
    qualifying_outcomes: Optional[int],
    outcomes_status: DataStatus,
    contrib: Optional[ContributionTerm] = None,
) -> MetricResult:
    req = bundle.request
    obj = req.objective
    if obj == "cost_per_outcome":
        if outcomes_status != DataStatus.CONFIRMED or qualifying_outcomes is None:
            return MetricResult(name=obj, value=None, unit="USD", status=outcomes_status)
        if qualifying_outcomes == 0:
            return MetricResult(name=obj, value=None, unit="USD", status=DataStatus.UNAVAILABLE)
        return MetricResult(
            name=obj,
            value=round(spend_usd / qualifying_outcomes, 4),
            unit="USD",
            status=DataStatus.CONFIRMED,
        )

    if obj == "net_value":
        if contrib is None:
            return MetricResult(name=obj, value=None, unit="USD", status=DataStatus.UNAVAILABLE)
        if outcomes_status != DataStatus.CONFIRMED or qualifying_outcomes is None:
            return MetricResult(name=obj, value=None, unit="USD", status=outcomes_status)

        net_unit_val = contrib.amount_usd - (req.incentive_cost_usd or 0.0)
        if is_full_budget_reservation_request(req.question):
            if spend_usd <= 0:
                return MetricResult(name=obj, value=None, unit="USD", status=DataStatus.UNAVAILABLE)
            res_price = _reservation_price_usd(bundle, scope_id, ad_id)
            projected_outcomes = math.floor(res_price * (qualifying_outcomes / spend_usd))
            val = round(projected_outcomes * net_unit_val - res_price, 2)
            return MetricResult(name=obj, value=val, unit="USD", status=DataStatus.PROJECTED)

        val = round(qualifying_outcomes * net_unit_val - spend_usd, 4)
        return MetricResult(name=obj, value=val, unit="USD", status=DataStatus.CONFIRMED)

    if obj == "max_confirmed_outcomes":
        if outcomes_status != DataStatus.CONFIRMED or qualifying_outcomes is None:
            return MetricResult(name=obj, value=None, unit="count", status=outcomes_status)
        return MetricResult(
            name=obj,
            value=float(qualifying_outcomes),
            unit="count",
            status=DataStatus.CONFIRMED,
        )

    raise ValueError(f"Unsupported objective: {obj}")


def _compute_secondary(req: MarketingRequest, matched_sec: list) -> MetricResult:
    name = req.secondary_metric
    op = req.secondary_operator
    limit = req.secondary_limit_pct

    if not matched_sec:
        return MetricResult(
            name=name,
            value=None,
            unit="percent",
            status=DataStatus.UNAVAILABLE,
            operator=op,
            limit=limit,
            meets_limit=None,
        )

    if any(s.status == DataStatus.PENDING or s.numerator is None for s in matched_sec):
        return MetricResult(
            name=name,
            value=None,
            unit="percent",
            status=DataStatus.PENDING,
            operator=op,
            limit=limit,
            meets_limit=None,
        )

    if any(s.status == DataStatus.UNAVAILABLE or s.denominator is None for s in matched_sec):
        return MetricResult(
            name=name,
            value=None,
            unit="percent",
            status=DataStatus.UNAVAILABLE,
            operator=op,
            limit=limit,
            meets_limit=None,
        )

    total_num = sum(int(s.numerator) for s in matched_sec if s.numerator is not None)
    total_den = sum(int(s.denominator) for s in matched_sec if s.denominator is not None)
    if total_den <= 0:
        return MetricResult(
            name=name,
            value=None,
            unit="percent",
            status=DataStatus.UNAVAILABLE,
            operator=op,
            limit=limit,
            meets_limit=None,
        )

    pct = round(100.0 * total_num / total_den, 2)
    meets = evaluate_secondary_operator(pct, op, limit)
    return MetricResult(
        name=name,
        value=pct,
        unit="percent",
        status=DataStatus.CONFIRMED,
        operator=op,
        limit=limit,
        meets_limit=meets,
    )


def compute_all_candidates(bundle: EvidenceBundle) -> list[CandidateMetrics]:
    """Compute metrics for every (scope_id, ad_id) pair present in case_scopes x campaign ads or deliveries."""
    case_scope_ids = {s.scope_id for s in bundle.case_scopes}
    pairs: set[tuple[str, str]] = set()
    for d in bundle.deliveries:
        if d.scope_id in case_scope_ids:
            pairs.add((d.scope_id, d.ad_id))
    return [compute_candidate_metrics(bundle, sid, aid) for sid, aid in sorted(pairs)]

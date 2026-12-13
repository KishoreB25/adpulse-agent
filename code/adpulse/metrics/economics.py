"""Reusable resolver for signed per-outcome contribution terms."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Optional

from adpulse.domain.models import EvidenceBundle


@dataclass(frozen=True)
class ContributionTerm:
    ad_id: str
    amount_usd: float
    effective_on: Optional[date]
    source_id: str
    detail: str


def is_full_budget_reservation_request(question: str) -> bool:
    """Return True when the request evaluates mutually exclusive full-budget reservation alternatives."""
    q = question.lower()
    return "full-budget alternatives" in q or "use at most one" in q


def resolve_ad_contribution(
    bundle: EvidenceBundle,
    scope_id: str,
    ad_id: str,
) -> Optional[ContributionTerm]:
    """Resolve signed per-outcome contribution in USD from request, ad_limits, or question text."""
    req = bundle.request

    # 1. Explicit request-level outcome_value_usd
    if req.outcome_value_usd is not None:
        return ContributionTerm(
            ad_id=ad_id,
            amount_usd=req.outcome_value_usd,
            effective_on=None,
            source_id=req.case_id,
            detail=f"Request outcome_value_usd=${req.outcome_value_usd:g}",
        )

    # 2. Signed account finance terms in as_of-filtered ad_limits.reason
    for lim in bundle.ad_limits:
        if lim.scope_id == scope_id and lim.ad_id == ad_id:
            m = re.search(
                r"contribution\s+is\s+\$([0-9]+(?:\.[0-9]+)?)\s+per\s+qualifying",
                lim.reason,
                re.I,
            )
            if m:
                amt = float(m.group(1))
                return ContributionTerm(
                    ad_id=ad_id,
                    amount_usd=amt,
                    effective_on=lim.effective_on,
                    source_id=lim.limit_id,
                    detail=(
                        f"Signed terms in {lim.limit_id} (effective {lim.effective_on.isoformat()}): "
                        f"${amt:g} per qualifying order for {ad_id} in {scope_id}"
                    ),
                )

    # 3. Signed contribution terms in request.question with effective-date check
    m_eff = re.search(
        r"(?:published\s+and\s+)?effective\s+on\s+(20[0-9]{2}-[0-9]{2}-[0-9]{2})",
        req.question,
        re.I,
    )
    eff_date: Optional[date] = None
    if m_eff:
        eff_date = date.fromisoformat(m_eff.group(1))
        if eff_date > req.as_of:
            return None

    for m in re.finditer(
        r"\$([0-9]+(?:\.[0-9]+)?)\s*(?:per\s+qualifying\s+(?:unit|order))?\s+for\s+(ad_[0-9]+)",
        req.question,
        re.I,
    ):
        amt = float(m.group(1))
        target_ad = m.group(2)
        if target_ad == ad_id:
            eff_note = f" (effective {eff_date.isoformat()})" if eff_date else ""
            return ContributionTerm(
                ad_id=ad_id,
                amount_usd=amt,
                effective_on=eff_date,
                source_id=req.case_id,
                detail=f"Signed contribution terms{eff_note}: ${amt:g} per qualifying unit for {ad_id}",
            )

    return None

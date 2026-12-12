"""Deterministic eligibility and spend-cap resolution."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from adpulse.domain.models import EvidenceBundle


@dataclass(frozen=True)
class EligibilityResult:
    eligible: bool
    effective_cap_usd: Optional[float]
    reasons: tuple[str, ...]


def check_candidate_eligibility(
    bundle: EvidenceBundle,
    scope_id: str,
    ad_id: str,
) -> EligibilityResult:
    """Check scope/ad eligibility and compute the tightest applicable USD spend cap."""
    reasons: list[str] = []
    cap: Optional[float] = None

    scope_map = {s.scope_id: s for s in bundle.case_scopes}
    scope = scope_map.get(scope_id)
    if scope is None:
        return EligibilityResult(
            eligible=False,
            effective_cap_usd=0.0,
            reasons=(f"Scope {scope_id} does not belong to {bundle.request.case_id}",),
        )

    if scope.eligible is not True:
        reasons.append(f"Scope {scope_id} is marked ineligible (eligible={scope.eligible})")

    ad = bundle.ads.get(ad_id)
    if ad is None:
        reasons.append(f"Ad {ad_id} not found in campaign catalog")
    elif ad.ad_source != "campaign":
        reasons.append(f"Ad {ad_id} is a peer/non-campaign ad (ad_source={ad.ad_source})")

    if scope.max_spend_usd is not None:
        if scope.max_spend_usd <= 0:
            reasons.append(f"Scope {scope_id} has non-positive max_spend_usd={scope.max_spend_usd}")
        cap = scope.max_spend_usd if cap is None else min(cap, scope.max_spend_usd)

    matching_limits = [
        lim for lim in bundle.ad_limits if lim.scope_id == scope_id and lim.ad_id == ad_id
    ]
    for lim in matching_limits:
        if lim.max_spend_usd is not None:
            if lim.max_spend_usd <= 0:
                reasons.append(f"Ad limit {lim.limit_id} blocks spend: {lim.reason}")
            cap = lim.max_spend_usd if cap is None else min(cap, lim.max_spend_usd)
        if lim.remaining_capacity is not None and lim.remaining_capacity <= 0:
            reasons.append(f"Ad limit {lim.limit_id} has remaining_capacity={lim.remaining_capacity}")
            cap = 0.0

    if bundle.request.budget_usd <= 0:
        reasons.append(f"Request budget_usd={bundle.request.budget_usd} allows no spend")
        cap = 0.0 if cap is None else min(cap, 0.0)
    else:
        cap = bundle.request.budget_usd if cap is None else min(cap, bundle.request.budget_usd)

    return EligibilityResult(
        eligible=len(reasons) == 0,
        effective_cap_usd=cap,
        reasons=tuple(reasons),
    )

"""Independent deterministic validator for allocation plans."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from adpulse.constraints.eligibility import check_candidate_eligibility
from adpulse.domain.models import DataStatus, EvidenceBundle
from adpulse.metrics.calculator import compute_candidate_metrics


@dataclass(frozen=True)
class AllocationItem:
    ad_variant_id: str
    scope_id: str
    allocation_usd: float


@dataclass(frozen=True)
class ValidationViolation:
    code: str
    message: str
    entity: Optional[str] = None


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    violations: tuple[ValidationViolation, ...]


def validate_plan(
    bundle: EvidenceBundle,
    allocations: Sequence[AllocationItem],
    unallocated_budget_usd: float,
    require_confirmed_guardrail: bool = True,
) -> ValidationResult:
    """Independently verify budget conservation, eligibility, caps, and secondary guardrails."""
    violations: list[ValidationViolation] = []
    budget = bundle.request.budget_usd

    if unallocated_budget_usd < -1e-6:
        violations.append(
            ValidationViolation(
                code="NEGATIVE_UNALLOCATED_BUDGET",
                message=f"unallocated_budget_usd ({unallocated_budget_usd}) cannot be negative",
            )
        )

    seen_pairs: set[tuple[str, str]] = set()
    total_allocated = 0.0

    for item in allocations:
        entity = f"{item.ad_variant_id}@{item.scope_id}"
        pair = (item.ad_variant_id, item.scope_id)
        if pair in seen_pairs:
            violations.append(
                ValidationViolation(
                    code="DUPLICATE_ALLOCATION",
                    message=f"Duplicate allocation for {entity}",
                    entity=entity,
                )
            )
        seen_pairs.add(pair)

        if item.allocation_usd < 0:
            violations.append(
                ValidationViolation(
                    code="NEGATIVE_ALLOCATION",
                    message=f"Negative allocation ({item.allocation_usd}) for {entity}",
                    entity=entity,
                )
            )
            continue

        total_allocated += item.allocation_usd
        if item.allocation_usd == 0:
            continue

        elig = check_candidate_eligibility(bundle, item.scope_id, item.ad_variant_id)
        if not elig.eligible:
            violations.append(
                ValidationViolation(
                    code="INELIGIBLE_CANDIDATE",
                    message=f"{entity} is ineligible: {'; '.join(elig.reasons)}",
                    entity=entity,
                )
            )

        if elig.effective_cap_usd is not None and item.allocation_usd > elig.effective_cap_usd + 1e-6:
            violations.append(
                ValidationViolation(
                    code="CAP_EXCEEDED",
                    message=(
                        f"{entity} allocation ${item.allocation_usd} exceeds cap "
                        f"${elig.effective_cap_usd}"
                    ),
                    entity=entity,
                )
            )

        metrics = compute_candidate_metrics(bundle, item.scope_id, item.ad_variant_id)
        if metrics.secondary.meets_limit is False:
            violations.append(
                ValidationViolation(
                    code="SECONDARY_GUARDRAIL_BREACH",
                    message=(
                        f"{entity} breaches {metrics.secondary.name}: "
                        f"{metrics.secondary.value}% {metrics.secondary.operator} {metrics.secondary.limit}%"
                    ),
                    entity=entity,
                )
            )
        elif require_confirmed_guardrail and metrics.secondary.status != DataStatus.CONFIRMED:
            violations.append(
                ValidationViolation(
                    code="UNCONFIRMED_SECONDARY_GUARDRAIL",
                    message=(
                        f"{entity} secondary guardrail {metrics.secondary.name} is "
                        f"{metrics.secondary.status.value}, not confirmed"
                    ),
                    entity=entity,
                )
            )

    if total_allocated > budget + 1e-4:
        violations.append(
            ValidationViolation(
                code="BUDGET_EXCEEDED",
                message=f"Total allocated ${total_allocated} exceeds budget ${budget}",
            )
        )

    if abs((total_allocated + unallocated_budget_usd) - budget) > 1e-4:
        violations.append(
            ValidationViolation(
                code="BUDGET_RECONCILIATION_MISMATCH",
                message=(
                    f"allocated (${total_allocated}) + unallocated (${unallocated_budget_usd}) "
                    f"!= budget (${budget})"
                ),
            )
        )

    return ValidationResult(valid=len(violations) == 0, violations=tuple(violations))

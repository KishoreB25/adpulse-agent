"""Metric registry mapping objectives and secondary guardrails to deterministic specs."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from adpulse.domain.models import MarketingRequest


class MetricDirection(str, Enum):
    MINIMIZE = "minimize"
    MAXIMIZE = "maximize"


@dataclass(frozen=True)
class MetricSpec:
    objective: str
    direction: MetricDirection
    unit: str
    uses_incentive_cost: bool
    missing_behavior: str = "preserve_status_never_zero"


def get_metric_spec(request: MarketingRequest) -> MetricSpec:
    """Return the verified deterministic MetricSpec for a request's objective."""
    obj = request.objective
    if obj == "cost_per_outcome":
        return MetricSpec(
            objective=obj,
            direction=MetricDirection.MINIMIZE,
            unit="USD",
            uses_incentive_cost=False,
        )
    if obj == "net_value":
        unit = "USD" if request.outcome_value_usd is not None else "count"
        return MetricSpec(
            objective=obj,
            direction=MetricDirection.MAXIMIZE,
            unit=unit,
            uses_incentive_cost=request.incentive_cost_usd is not None,
        )
    if obj == "max_confirmed_outcomes":
        return MetricSpec(
            objective=obj,
            direction=MetricDirection.MAXIMIZE,
            unit="count",
            uses_incentive_cost=False,
        )
    raise ValueError(f"Unsupported objective: {obj}")

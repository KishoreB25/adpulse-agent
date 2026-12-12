"""Controlled follow-up A/B test proposal generator."""

from __future__ import annotations

import re
from typing import Any, Sequence

from adpulse.domain.models import DataStatus, EvidenceBundle
from adpulse.optimizer.allocator import CandidateEvaluation


def _extract_test_cost_usd(question: str) -> float | None:
    """Parse explicit test arm/fee costs from question if specified."""
    m_per_arm = re.search(r"\$([0-9]+(?:\.[0-9]+)?)\s*(?:per\s+arm|each\s+arm)", question, re.I)
    m_fee = re.search(r"\$([0-9]+(?:\.[0-9]+)?)\s*(?:setup|one-time|flat)?\s*fee", question, re.I)
    if m_per_arm:
        total = 2.0 * float(m_per_arm.group(1))
        if m_fee:
            total += float(m_fee.group(1))
        return round(total, 2)
    return None


def propose_followup_tests(
    bundle: EvidenceBundle,
    evaluations: Sequence[CandidateEvaluation],
    creative_recs: Sequence[dict[str, Any]],
    unallocated_budget_usd: float,
) -> list[dict[str, Any]]:
    """Propose a controlled A/B test when creative edits, pending results, or the question call for one."""
    req = bundle.request
    q_lower = req.question.lower()
    has_pending = any(
        ev.metrics.primary.status == DataStatus.PENDING
        or ev.metrics.secondary.status == DataStatus.PENDING
        for ev in evaluations
    )
    asks_for_test = any(k in q_lower for k in ("test", "a/b", "compare", "experiment", "later"))

    if not (creative_recs or has_pending or asks_for_test):
        return []

    if creative_recs:
        rec = creative_recs[0]
        arms = ["current creative", f"revised {rec['element']} ({rec['reference']})"]
        varied = [rec["element"]]
    else:
        arms = ["control variant", "challenger variant"]
        varied = ["single creative or placement variable"]

    proposal: dict[str, Any] = {
        "status": "proposed",
        "comparison_id": None,
        "arms": arms,
        "varied": varied,
        "held_fixed": ["eligible audience", "placement", "offer", "equal spend per arm"],
        "decision_rule": (
            f"Switch only if the challenger improves {req.objective} and keeps "
            f"{req.secondary_metric} {req.secondary_operator} {req.secondary_limit_pct}% "
            f"after both arms settle."
        ),
    }

    est_cost = _extract_test_cost_usd(req.question)
    if est_cost is not None:
        proposal["estimated_cost_usd"] = est_cost
        proposal["available_for_test_usd"] = round(unallocated_budget_usd, 2)
        proposal["fits_budget"] = est_cost <= unallocated_budget_usd + 1e-6

    return [proposal]

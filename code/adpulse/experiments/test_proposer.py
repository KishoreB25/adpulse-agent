"""Controlled follow-up A/B test proposal generator."""

from __future__ import annotations

import re
from datetime import date, timedelta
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


def _extract_test_deadline(question: str) -> date | None:
    """Parse explicit ISO test-result deadline date from question if specified."""
    m_date = re.search(r"(?:by|before|deadline(?:\s+of)?)\s+(20[0-9]{2}-[0-9]{2}-[0-9]{2})", question, re.I)
    if m_date:
        try:
            return date.fromisoformat(m_date.group(1))
        except ValueError:
            return None
    return None


def _extract_test_duration_days(question: str, bundle: EvidenceBundle) -> int:
    """Parse delivery+reporting duration in days if stated, else infer from secondary window."""
    days_matches = re.findall(r"([0-9]+)\s*[- ]?day", question, re.I)
    if days_matches:
        return sum(int(d) for d in days_matches)
    if bundle.secondary_reports:
        return max(s.window_days for s in bundle.secondary_reports) + 1
    return 7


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

    test_deadline = _extract_test_deadline(req.question)
    if test_deadline is not None:
        needed_days = _extract_test_duration_days(req.question, bundle)
        proposal["fits_deadline"] = (req.as_of + timedelta(days=needed_days)) <= test_deadline

    return [proposal]

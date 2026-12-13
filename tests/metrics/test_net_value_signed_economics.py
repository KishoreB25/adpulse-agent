from datetime import date
from pathlib import Path

from adpulse.data.brief_loader import BriefRepository
from adpulse.data.csv_loader import load_requests
from adpulse.data.evidence_builder import EvidenceBundleBuilder
from adpulse.data.sqlite_repo import SQLiteRepository
from adpulse.domain.models import DataStatus, MarketingRequest
from adpulse.metrics.calculator import compute_all_candidates
from adpulse.optimizer.allocator import optimize_allocations
from adpulse.planner.decision_planner import DecisionPlanner

DATASET = Path(__file__).resolve().parents[2] / "dataset"

AFFECTED_CASE_IDS = [
    "case_36",
    "case_44",
    "case_59",
    "case_145",
    "case_158",
    "case_245",
    "case_282",
    "case_291",
    "case_296",
    "case_343",
    "case_346",
    "case_470",
    "case_518",
    "case_532",
    "case_569",
    "case_626",
]


def test_all_16_net_value_cases_use_usd_and_preserve_evidence():
    reqs = {r.case_id: r for r in load_requests(DATASET / "marketing_requests.csv")}
    builder = EvidenceBundleBuilder(
        SQLiteRepository(DATASET),
        BriefRepository(DATASET / "campaign_briefs"),
    )
    planner = DecisionPlanner()

    for cid in AFFECTED_CASE_IDS:
        bundle = builder.build(reqs[cid])
        cands = compute_all_candidates(bundle)
        assert len(cands) > 0
        for c in cands:
            assert c.primary.name == "net_value"
            assert c.primary.unit == "USD", f"{cid} {c.ad_id}@{c.scope_id} used unit {c.primary.unit}"

        plan = planner.plan(bundle)
        for dm in plan.decision_metrics:
            assert dm["primary"]["unit"] == "USD"
        assert len(plan.evidence_refs) > 0

        # Full-budget reservation cases must fund at most 1 alternative
        if cid in ("case_59", "case_145", "case_245", "case_282", "case_291", "case_343", "case_346", "case_470", "case_518", "case_626"):
            assert len(plan.allocations) <= 1


def test_future_effective_date_contribution_terms_are_unavailable():
    reqs = {r.case_id: r for r in load_requests(DATASET / "marketing_requests.csv")}
    base = reqs["case_36"]
    # Move as_of before 2026-12-15 (when signed terms became effective)
    early_req = MarketingRequest(
        case_id=base.case_id,
        campaign_id=base.campaign_id,
        question=base.question,
        as_of=date(2026, 12, 14),
        decision_deadline=base.decision_deadline,
        budget_usd=base.budget_usd,
        objective=base.objective,
        success_event=base.success_event,
        outcome_value_usd=None,
        incentive_cost_usd=None,
        secondary_metric=base.secondary_metric,
        secondary_operator=base.secondary_operator,
        secondary_limit_pct=base.secondary_limit_pct,
    )
    bundle = EvidenceBundleBuilder(
        SQLiteRepository(DATASET),
        BriefRepository(DATASET / "campaign_briefs"),
    ).build(early_req)
    res = optimize_allocations(bundle)
    assert res.allocations == ()
    assert res.unallocated_budget_usd == base.budget_usd
    assert all(e.metrics.primary.status == DataStatus.UNAVAILABLE for e in res.evaluations)

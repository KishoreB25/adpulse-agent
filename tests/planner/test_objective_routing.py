from datetime import date

from adpulse.domain.models import (
    AdCreative,
    CampaignBrief,
    CaseScope,
    DataStatus,
    DeliveryRecord,
    EvidenceBundle,
    MarketingRequest,
    OutcomeReport,
    RetrievalDiagnostics,
    SecondaryReport,
)
from adpulse.optimizer.allocator import optimize_allocations


def _bundle(objective: str) -> EvidenceBundle:
    req = MarketingRequest(
        case_id="c1",
        campaign_id="camp1",
        question="q",
        as_of=date(2026, 6, 5),
        decision_deadline=date(2026, 6, 7),
        budget_usd=50.0,
        objective=objective,
        success_event="order",
        outcome_value_usd=30.0 if objective == "net_value" else None,
        incentive_cost_usd=None,
        secondary_metric="ret",
        secondary_operator="<=",
        secondary_limit_pct=10.0,
    )
    # ad1: spend 60, outcomes 12 -> CPO=5, net=300, count=12
    # ad2: spend 40, outcomes 10 -> CPO=4, net=260, count=10
    return EvidenceBundle(
        request=req,
        brief=CampaignBrief("camp1", "b.md", "Title", "raw"),
        case_scopes=(CaseScope("s1", "c1", "US", "Boston", "all", "FB", "feed", None, None, None, None, True, 50.0),),
        peer_scopes=(),
        ads={
            "ad1": AdCreative("ad1", "camp1", "c1", "cta", (), "campaign", "B"),
            "ad2": AdCreative("ad2", "camp1", "c2", "cta", (), "campaign", "B"),
        },
        deliveries=(
            DeliveryRecord("d1", "s1", "ad1", date(2026, 6, 1), 1000, 50, 10, None, 60.0),
            DeliveryRecord("d2", "s1", "ad2", date(2026, 6, 1), 1000, 50, 10, None, 40.0),
        ),
        outcomes=(
            OutcomeReport("o1", "d1", "order", "outcome", 12, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),
            OutcomeReport("o2", "d2", "order", "outcome", 10, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),
        ),
        secondary_reports=(
            SecondaryReport("sr1", "d1", "ret", 1, 20, 7, date(2026, 6, 3), None, DataStatus.CONFIRMED),
            SecondaryReport("sr2", "d2", "ret", 1, 20, 7, date(2026, 6, 3), None, DataStatus.CONFIRMED),
        ),
        ad_limits=(),
        ab_tests=(),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(1, 0, 2, 2, 2, 0, 2, 0, 0, 0, 0, 0),
    )


def test_objective_routing_selects_different_winners():
    cpo_res = optimize_allocations(_bundle("cost_per_outcome"))
    assert cpo_res.allocations[0].ad_variant_id == "ad2"  # CPO $4 < $5

    max_res = optimize_allocations(_bundle("max_confirmed_outcomes"))
    assert max_res.allocations[0].ad_variant_id == "ad1"  # 12 > 10

    nv_res = optimize_allocations(_bundle("net_value"))
    assert nv_res.allocations[0].ad_variant_id == "ad2"  # ROI 260/40=6.5 > 300/60=5.0

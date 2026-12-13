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


def test_pending_and_unavailable_candidates_are_excluded_from_ranking():
    req = MarketingRequest(
        case_id="c1",
        campaign_id="camp1",
        question="q",
        as_of=date(2026, 6, 5),
        decision_deadline=date(2026, 6, 7),
        budget_usd=100.0,
        objective="cost_per_outcome",
        success_event="order",
        outcome_value_usd=None,
        incentive_cost_usd=None,
        secondary_metric="ret",
        secondary_operator="<=",
        secondary_limit_pct=10.0,
    )
    bundle = EvidenceBundle(
        request=req,
        brief=CampaignBrief("camp1", "b.md", "Title", "raw"),
        case_scopes=(CaseScope("s1", "c1", "US", "Boston", "all", "FB", "feed", None, None, None, None, True, 60.0),),
        peer_scopes=(),
        ads={
            "ad_conf": AdCreative("ad_conf", "camp1", "c1", "cta", (), "campaign", "B"),
            "ad_pend": AdCreative("ad_pend", "camp1", "c2", "cta", (), "campaign", "B"),
        },
        deliveries=(
            DeliveryRecord("d1", "s1", "ad_conf", date(2026, 6, 1), 1000, 50, 10, None, 50.0),
            DeliveryRecord("d2", "s1", "ad_pend", date(2026, 6, 1), 1000, 50, 10, None, 20.0),
        ),
        outcomes=(
            OutcomeReport("o1", "d1", "order", "outcome", 5, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),
            OutcomeReport("o2", "d2", "order", "outcome", None, date(2026, 6, 2), date(2026, 6, 10), None, DataStatus.PENDING),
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
    res = optimize_allocations(bundle)
    assert len(res.allocations) == 1
    assert res.allocations[0].ad_variant_id == "ad_conf"
    assert res.allocations[0].allocation_usd == 60.0
    assert res.unallocated_budget_usd == 40.0

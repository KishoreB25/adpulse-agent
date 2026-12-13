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


def test_cheaper_candidate_breaching_guardrail_is_rejected():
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
            "ad_cheap_fail": AdCreative("ad_cheap_fail", "camp1", "c1", "cta", (), "campaign", "B"),
            "ad_pass": AdCreative("ad_pass", "camp1", "c2", "cta", (), "campaign", "B"),
        },
        deliveries=(
            DeliveryRecord("d1", "s1", "ad_cheap_fail", date(2026, 6, 1), 1000, 50, 10, None, 30.0),
            DeliveryRecord("d2", "s1", "ad_pass", date(2026, 6, 1), 1000, 50, 10, None, 45.0),
        ),
        outcomes=(
            OutcomeReport("o1", "d1", "order", "outcome", 10, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),  # CPO $3
            OutcomeReport("o2", "d2", "order", "outcome", 5, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),   # CPO $9
        ),
        secondary_reports=(
            SecondaryReport("sr1", "d1", "ret", 3, 25, 7, date(2026, 6, 3), None, DataStatus.CONFIRMED),  # 12% > 10%
            SecondaryReport("sr2", "d2", "ret", 1, 25, 7, date(2026, 6, 3), None, DataStatus.CONFIRMED),  # 4% <= 10%
        ),
        ad_limits=(),
        ab_tests=(),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(1, 0, 2, 2, 2, 0, 2, 0, 0, 0, 0, 0),
    )
    res = optimize_allocations(bundle)
    assert len(res.allocations) == 1
    assert res.allocations[0].ad_variant_id == "ad_pass"

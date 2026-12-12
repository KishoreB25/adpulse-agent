from datetime import date

from adpulse.constraints.validator import validate_plan
from adpulse.domain.models import (
    AdCreative,
    AdLimit,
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


def test_optimizer_respects_tightest_caps_and_budget():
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
        case_scopes=(
            CaseScope("s1", "c1", "US", "Boston", "all", "FB", "feed", None, None, None, None, True, 80.0),
            CaseScope("s2", "c1", "US", "Seattle", "all", "FB", "feed", None, None, None, None, True, 70.0),
        ),
        peer_scopes=(),
        ads={"ad1": AdCreative("ad1", "camp1", "c1", "cta", (), "campaign", "B")},
        deliveries=(
            DeliveryRecord("d1", "s1", "ad1", date(2026, 6, 1), 1000, 50, 10, None, 40.0),
            DeliveryRecord("d2", "s2", "ad1", date(2026, 6, 1), 1000, 50, 10, None, 40.0),
        ),
        outcomes=(
            OutcomeReport("o1", "d1", "order", "outcome", 10, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),
            OutcomeReport("o2", "d2", "order", "outcome", 8, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),
        ),
        secondary_reports=(
            SecondaryReport("sr1", "d1", "ret", 1, 20, 7, date(2026, 6, 3), None, DataStatus.CONFIRMED),
            SecondaryReport("sr2", "d2", "ret", 1, 20, 7, date(2026, 6, 3), None, DataStatus.CONFIRMED),
        ),
        ad_limits=(AdLimit("l1", "s1", "ad1", 45.0, 10, date(2026, 6, 5), date(2026, 6, 5), "cap"),),
        ab_tests=(),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(2, 0, 1, 2, 2, 0, 2, 0, 1, 0, 0, 0),
    )
    res = optimize_allocations(bundle)
    assert [(a.scope_id, a.allocation_usd) for a in res.allocations] == [("s1", 45.0), ("s2", 55.0)]
    assert res.unallocated_budget_usd == 0.0
    assert validate_plan(bundle, res.allocations, res.unallocated_budget_usd).valid

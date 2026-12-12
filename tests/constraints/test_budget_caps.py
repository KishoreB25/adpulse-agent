from datetime import date

from adpulse.constraints.validator import AllocationItem, validate_plan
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


def _valid_bundle() -> EvidenceBundle:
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
    return EvidenceBundle(
        request=req,
        brief=CampaignBrief("camp1", "b.md", "Title", "raw"),
        case_scopes=(
            CaseScope("s1", "c1", "US", "Boston", "all", "FB", "feed", None, None, None, None, True, 80.0),
        ),
        peer_scopes=(),
        ads={"ad1": AdCreative("ad1", "camp1", "copy", "cta", (), "campaign", "Brand")},
        deliveries=(DeliveryRecord("d1", "s1", "ad1", date(2026, 6, 1), 1000, 50, 20, None, 50.0),),
        outcomes=(OutcomeReport("o1", "d1", "order", "outcome", 10, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),),
        secondary_reports=(SecondaryReport("sec1", "d1", "ret", 1, 25, 7, date(2026, 6, 3), None, DataStatus.CONFIRMED),),
        ad_limits=(AdLimit("l1", "s1", "ad1", 60.0, 10, date(2026, 6, 5), date(2026, 6, 5), "cap"),),
        ab_tests=(),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(1, 0, 1, 1, 1, 0, 1, 0, 1, 0, 0, 0),
    )


def test_valid_plan_passes():
    b = _valid_bundle()
    res = validate_plan(b, [AllocationItem("ad1", "s1", 60.0)], 40.0)
    assert res.valid is True
    assert res.violations == ()


def test_rejects_negative_cap_and_budget_overspend():
    b = _valid_bundle()
    assert not validate_plan(b, [AllocationItem("ad1", "s1", -5.0)], 105.0).valid
    assert not validate_plan(b, [AllocationItem("ad1", "s1", 70.0)], 30.0).valid  # exceeds 60 cap
    assert not validate_plan(b, [AllocationItem("ad1", "s1", 60.0)], 50.0).valid  # reconciliation != 100

from datetime import date

from adpulse.constraints.validator import AllocationItem, validate_plan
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


def test_pending_secondary_guardrail_rejected_by_validator():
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
        case_scopes=(CaseScope("s1", "c1", "US", "Boston", "all", "FB", "feed", None, None, None, None, True, 100.0),),
        peer_scopes=(),
        ads={"ad1": AdCreative("ad1", "camp1", "copy", "cta", (), "campaign", "Brand")},
        deliveries=(DeliveryRecord("d1", "s1", "ad1", date(2026, 6, 1), 1000, 50, 20, None, 50.0),),
        outcomes=(OutcomeReport("o1", "d1", "order", "outcome", 10, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),),
        secondary_reports=(SecondaryReport("sec1", "d1", "ret", None, 25, 7, date(2026, 6, 3), date(2026, 6, 10), DataStatus.PENDING),),
        ad_limits=(),
        ab_tests=(),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0, 0),
    )
    res = validate_plan(bundle, [AllocationItem("ad1", "s1", 50.0)], 50.0)
    assert res.valid is False
    assert any(v.code == "UNCONFIRMED_SECONDARY_GUARDRAIL" for v in res.violations)

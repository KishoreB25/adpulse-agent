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
)
from adpulse.metrics.calculator import compute_candidate_metrics


def _make_net_value_bundle(outcome_val: float | None, incentive_cost: float | None, outcomes: int, spend: float):
    req = MarketingRequest(
        case_id="c1",
        campaign_id="camp1",
        question="q",
        as_of=date(2026, 6, 5),
        decision_deadline=date(2026, 6, 7),
        budget_usd=200.0,
        objective="net_value",
        success_event="order",
        outcome_value_usd=outcome_val,
        incentive_cost_usd=incentive_cost,
        secondary_metric="ret",
        secondary_operator="<=",
        secondary_limit_pct=10.0,
    )
    return EvidenceBundle(
        request=req,
        brief=CampaignBrief("camp1", "b.md", "Title", "raw"),
        case_scopes=(CaseScope("s1", "c1", "US", "Boston", "all", "FB", "feed", None, None, None, None, True, 100.0),),
        peer_scopes=(),
        ads={"ad1": AdCreative("ad1", "camp1", "copy", "cta", (), "campaign", "Brand")},
        deliveries=(DeliveryRecord("d1", "s1", "ad1", date(2026, 6, 1), 1000, 50, 20, None, spend),),
        outcomes=(OutcomeReport("o1", "d1", "order", "outcome", outcomes, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),),
        secondary_reports=(),
        ad_limits=(),
        ab_tests=(),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0),
    )


def test_net_value_with_outcome_value_and_incentive():
    b = _make_net_value_bundle(outcome_val=42.0, incentive_cost=2.0, outcomes=10, spend=100.0)
    m = compute_candidate_metrics(b, "s1", "ad1")
    assert m.primary.unit == "USD"
    assert m.primary.value == 300.0  # 10 * (42 - 2) - 100


def test_net_value_missing_economics_is_unavailable_usd_never_count():
    b = _make_net_value_bundle(outcome_val=None, incentive_cost=None, outcomes=14, spend=60.0)
    m = compute_candidate_metrics(b, "s1", "ad1")
    assert m.primary.unit == "USD"
    assert m.primary.value is None
    assert m.primary.status == DataStatus.UNAVAILABLE

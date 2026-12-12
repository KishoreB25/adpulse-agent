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


def _make_bundle(objective: str, outcome_count: int | None, outcome_status: DataStatus, spend: float = 90.0, settles_on=None):
    req = MarketingRequest(
        case_id="c1",
        campaign_id="camp1",
        question="q",
        as_of=date(2026, 6, 5),
        decision_deadline=date(2026, 6, 7),
        budget_usd=100.0,
        objective=objective,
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
        case_scopes=(CaseScope("s1", "c1", "US", "Boston", "all", "FB", "feed", None, None, None, None, True, 100.0),),
        peer_scopes=(),
        ads={"ad1": AdCreative("ad1", "camp1", "copy", "cta", (), "campaign", "Brand")},
        deliveries=(DeliveryRecord("d1", "s1", "ad1", date(2026, 6, 1), 1000, 50, 20, None, spend),),
        outcomes=(OutcomeReport("o1", "d1", "order", "outcome", outcome_count, date(2026, 6, 2), settles_on, None, outcome_status),),
        secondary_reports=(),
        ad_limits=(),
        ab_tests=(),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0),
    )


def test_cost_per_outcome_confirmed():
    b = _make_bundle("cost_per_outcome", 15, DataStatus.CONFIRMED, spend=90.0)
    m = compute_candidate_metrics(b, "s1", "ad1")
    assert m.primary.status == DataStatus.CONFIRMED
    assert m.primary.value == 6.0
    assert m.primary.unit == "USD"


def test_cost_per_outcome_zero_outcomes_is_unavailable():
    b = _make_bundle("cost_per_outcome", 0, DataStatus.CONFIRMED, spend=90.0)
    m = compute_candidate_metrics(b, "s1", "ad1")
    assert m.qualifying_outcomes == 0
    assert m.primary.value is None
    assert m.primary.status == DataStatus.UNAVAILABLE


def test_cost_per_outcome_pending_stays_pending():
    b = _make_bundle("cost_per_outcome", None, DataStatus.PENDING, spend=90.0, settles_on=date(2026, 6, 10))
    m = compute_candidate_metrics(b, "s1", "ad1")
    assert m.qualifying_outcomes is None
    assert m.primary.value is None
    assert m.primary.status == DataStatus.PENDING

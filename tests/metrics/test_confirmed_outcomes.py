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


def test_only_outcome_stage_matching_success_event_counts():
    req = MarketingRequest(
        case_id="c1",
        campaign_id="camp1",
        question="q",
        as_of=date(2026, 6, 5),
        decision_deadline=date(2026, 6, 7),
        budget_usd=200.0,
        objective="max_confirmed_outcomes",
        success_event="qualified_order",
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
        deliveries=(DeliveryRecord("d1", "s1", "ad1", date(2026, 6, 1), 1000, 50, 20, None, 64.0),),
        outcomes=(
            OutcomeReport("o_funnel", "d1", "install", "funnel", 40, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),
            OutcomeReport("o_wrong_ev", "d1", "other", "outcome", 99, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),
            OutcomeReport("o_match", "d1", "qualified_order", "outcome", 15, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),
        ),
        secondary_reports=(),
        ad_limits=(),
        ab_tests=(),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(1, 0, 1, 1, 3, 0, 0, 0, 0, 0, 0, 0),
    )
    m = compute_candidate_metrics(bundle, "s1", "ad1")
    assert m.qualifying_outcomes == 15
    assert m.primary.value == 15.0
    assert m.primary.unit == "count"

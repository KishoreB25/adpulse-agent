from datetime import date

from adpulse.domain.models import (
    ABTestArmRecord,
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
from adpulse.experiments.ab_analyzer import analyze_ab_tests


def test_insufficient_sample_is_labeled_insufficient_or_pending():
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
            "ad1": AdCreative("ad1", "camp1", "c1", "cta", (), "campaign", "B"),
            "ad2": AdCreative("ad2", "camp1", "c2", "cta", (), "campaign", "B"),
        },
        deliveries=(
            DeliveryRecord("d1", "s1", "ad1", date(2026, 6, 1), 100, 5, 1, None, 10.0),
            DeliveryRecord("d2", "s1", "ad2", date(2026, 6, 1), 100, 5, 1, None, 10.0),
        ),
        outcomes=(
            OutcomeReport("o1", "d1", "order", "outcome", 3, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),
            OutcomeReport("o2", "d2", "order", "outcome", 2, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),
        ),
        secondary_reports=(
            SecondaryReport("sr1", "d1", "ret", 0, 5, 7, date(2026, 6, 3), None, DataStatus.CONFIRMED),
            SecondaryReport("sr2", "d2", "ret", 1, 5, 7, date(2026, 6, 3), None, DataStatus.CONFIRMED),
        ),
        ad_limits=(),
        ab_tests=(
            ABTestArmRecord("ab1", "arm_01", "d1", "randomized split", "copy", "audience", date(2026, 6, 4)),
            ABTestArmRecord("ab1", "arm_02", "d2", "randomized split", "copy", "audience", date(2026, 6, 4)),
        ),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(1, 0, 2, 2, 2, 0, 2, 0, 0, 0, 2, 0),
    )
    res = analyze_ab_tests(bundle)
    assert len(res) == 1
    assert res[0].evidence_strength == "insufficient_or_pending"
    assert "inconclusive" in res[0].finding.lower()

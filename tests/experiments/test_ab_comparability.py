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


def test_confounded_ab_test_is_flagged_exploratory():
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
    # Arm 1 ran in s1, Arm 2 ran in s2 (confounded scope) and non-randomized
    bundle = EvidenceBundle(
        request=req,
        brief=CampaignBrief("camp1", "b.md", "Title", "raw"),
        case_scopes=(
            CaseScope("s1", "c1", "US", "Boston", "all", "FB", "feed", None, None, None, None, True, 60.0),
            CaseScope("s2", "c1", "US", "Seattle", "all", "FB", "feed", None, None, None, None, True, 60.0),
        ),
        peer_scopes=(),
        ads={"ad1": AdCreative("ad1", "camp1", "c1", "cta", (), "campaign", "B")},
        deliveries=(
            DeliveryRecord("d1", "s1", "ad1", date(2026, 6, 1), 1000, 50, 10, None, 50.0),
            DeliveryRecord("d2", "s2", "ad1", date(2026, 6, 1), 1000, 50, 10, None, 50.0),
        ),
        outcomes=(
            OutcomeReport("o1", "d1", "order", "outcome", 25, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),
            OutcomeReport("o2", "d2", "order", "outcome", 30, date(2026, 6, 2), None, None, DataStatus.CONFIRMED),
        ),
        secondary_reports=(
            SecondaryReport("sr1", "d1", "ret", 2, 25, 7, date(2026, 6, 3), None, DataStatus.CONFIRMED),
            SecondaryReport("sr2", "d2", "ret", 1, 30, 7, date(2026, 6, 3), None, DataStatus.CONFIRMED),
        ),
        ad_limits=(),
        ab_tests=(
            ABTestArmRecord("ab1", "arm_01", "d1", "manual assignment", "market", "copy", date(2026, 6, 4)),
            ABTestArmRecord("ab1", "arm_02", "d2", "manual assignment", "market", "copy", date(2026, 6, 4)),
        ),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(2, 0, 1, 2, 2, 0, 2, 0, 0, 0, 2, 0),
    )
    res = analyze_ab_tests(bundle)
    assert len(res) == 1
    assert res[0].confounded is True
    assert res[0].evidence_strength == "confounded_exploratory"

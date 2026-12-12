from datetime import date

from adpulse.constraints.eligibility import check_candidate_eligibility
from adpulse.domain.models import (
    AdCreative,
    AdLimit,
    CampaignBrief,
    CaseScope,
    EvidenceBundle,
    MarketingRequest,
    RetrievalDiagnostics,
)


def _bundle_with_scopes_and_limits():
    req = MarketingRequest(
        case_id="c1",
        campaign_id="camp1",
        question="q",
        as_of=date(2026, 6, 5),
        decision_deadline=date(2026, 6, 7),
        budget_usd=200.0,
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
            CaseScope("s_elig", "c1", "US", "Boston", "all", "FB", "feed", None, None, None, None, True, 90.0),
            CaseScope("s_inelig", "c1", "US", "NYC", "all", "FB", "feed", None, None, None, None, False, 90.0),
        ),
        peer_scopes=(),
        ads={
            "ad_camp": AdCreative("ad_camp", "camp1", "copy", "cta", (), "campaign", "Brand"),
            "ad_peer": AdCreative("ad_peer", "camp1", "copy", "cta", (), "peer", "Competitor"),
        },
        deliveries=(),
        outcomes=(),
        secondary_reports=(),
        ad_limits=(
            AdLimit("lim1", "s_elig", "ad_camp", 55.0, 12, date(2026, 6, 5), date(2026, 6, 5), "cap"),
        ),
        ab_tests=(),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(2, 0, 2, 0, 0, 0, 0, 0, 1, 0, 0, 0),
    )


def test_eligibility_and_tightest_cap():
    b = _bundle_with_scopes_and_limits()
    r1 = check_candidate_eligibility(b, "s_elig", "ad_camp")
    assert r1.eligible is True
    assert r1.effective_cap_usd == 55.0

    r2 = check_candidate_eligibility(b, "s_inelig", "ad_camp")
    assert r2.eligible is False

    r3 = check_candidate_eligibility(b, "s_elig", "ad_peer")
    assert r3.eligible is False

    r4 = check_candidate_eligibility(b, "s_unknown", "ad_camp")
    assert r4.eligible is False

from datetime import date

from adpulse.domain.models import (
    CampaignBrief,
    EvidenceBundle,
    MarketingRequest,
    RetrievalDiagnostics,
)
from adpulse.experiments.test_proposer import propose_followup_tests


def test_proposed_test_includes_budget_feasibility_when_priced():
    req = MarketingRequest(
        case_id="c1",
        campaign_id="camp1",
        question="Propose an A/B test costing $12 per arm with a $5 setup fee.",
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
        case_scopes=(),
        peer_scopes=(),
        ads={},
        deliveries=(),
        outcomes=(),
        secondary_reports=(),
        ad_limits=(),
        ab_tests=(),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
    )
    props = propose_followup_tests(bundle, [], [], unallocated_budget_usd=30.0)
    assert len(props) == 1
    p = props[0]
    assert p["status"] == "proposed"
    assert p["comparison_id"] is None
    assert len(p["varied"]) == 1
    assert "decision_rule" in p
    assert p["estimated_cost_usd"] == 29.0  # 2 * 12 + 5
    assert p["available_for_test_usd"] == 30.0
    assert p["fits_budget"] is True
    assert "fits_deadline" not in p


def test_proposed_test_includes_fits_deadline_when_specified():
    req_fit = MarketingRequest(
        case_id="c2",
        campaign_id="camp1",
        question="Run a 3-day test and deliver results by 2026-06-10.",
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
    bundle_fit = EvidenceBundle(
        request=req_fit,
        brief=CampaignBrief("camp1", "b.md", "Title", "raw"),
        case_scopes=(),
        peer_scopes=(),
        ads={},
        deliveries=(),
        outcomes=(),
        secondary_reports=(),
        ad_limits=(),
        ab_tests=(),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
    )
    p_fit = propose_followup_tests(bundle_fit, [], [], 30.0)[0]
    assert p_fit["fits_deadline"] is True

    req_late = MarketingRequest(
        case_id="c3",
        campaign_id="camp1",
        question="Run a 10-day test and deliver results by 2026-06-10.",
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
    bundle_late = EvidenceBundle(
        request=req_late,
        brief=CampaignBrief("camp1", "b.md", "Title", "raw"),
        case_scopes=(),
        peer_scopes=(),
        ads={},
        deliveries=(),
        outcomes=(),
        secondary_reports=(),
        ad_limits=(),
        ab_tests=(),
        video_segments=(),
        evidence_refs=(),
        diagnostics=RetrievalDiagnostics(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
    )
    p_late = propose_followup_tests(bundle_late, [], [], 30.0)[0]
    assert p_late["fits_deadline"] is False

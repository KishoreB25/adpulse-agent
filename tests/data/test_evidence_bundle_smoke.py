from pathlib import Path

from adpulse.data.brief_loader import BriefRepository
from adpulse.data.csv_loader import load_requests
from adpulse.data.evidence_builder import EvidenceBundleBuilder
from adpulse.data.sqlite_repo import SQLiteRepository

DATASET = Path(__file__).resolve().parents[2] / "dataset"


def test_evidence_bundle_smoke_across_objectives():
    reqs = load_requests(DATASET / "sample_marketing_requests.csv")
    by_obj = {}
    for r in reqs:
        by_obj.setdefault(r.objective, r)
    assert set(by_obj.keys()) == {"cost_per_outcome", "net_value", "max_confirmed_outcomes"}

    builder = EvidenceBundleBuilder(
        SQLiteRepository(DATASET),
        BriefRepository(DATASET / "campaign_briefs"),
    )
    for obj, req in by_obj.items():
        bundle = builder.build(req)
        assert bundle.brief.campaign_id == req.campaign_id
        assert bundle.diagnostics.scopes_retrieved > 0
        for d in bundle.deliveries:
            assert d.delivery_date <= req.as_of
        for o in bundle.outcomes:
            assert o.reported_on <= req.as_of
        for s in bundle.secondary_reports:
            assert s.reported_on <= req.as_of
        for lim in bundle.ad_limits:
            assert lim.effective_on <= req.as_of and lim.reported_on <= req.as_of

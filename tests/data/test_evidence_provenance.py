from pathlib import Path

from adpulse.data.brief_loader import BriefRepository
from adpulse.data.csv_loader import load_requests
from adpulse.data.evidence_builder import EvidenceBundleBuilder
from adpulse.data.sqlite_repo import SQLiteRepository

DATASET = Path(__file__).resolve().parents[2] / "dataset"


def test_evidence_bundle_has_provenance_refs():
    reqs = load_requests(DATASET / "sample_marketing_requests.csv")
    req = reqs[0]
    builder = EvidenceBundleBuilder(
        SQLiteRepository(DATASET),
        BriefRepository(DATASET / "campaign_briefs"),
    )
    bundle = builder.build(req)
    assert len(bundle.evidence_refs) > 0
    for ref in bundle.evidence_refs:
        assert ref.source_id
        assert ref.source_table
        assert ref.detail

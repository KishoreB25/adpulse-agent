from pathlib import Path

from adpulse.data.brief_loader import BriefRepository
from adpulse.data.csv_loader import load_requests
from adpulse.data.evidence_builder import EvidenceBundleBuilder
from adpulse.data.sqlite_repo import SQLiteRepository
from adpulse.llm.client import LLMClient
from adpulse.planner.decision_planner import DecisionPlanner

DATASET = Path(__file__).resolve().parents[2] / "dataset"


def test_creative_intelligence_never_alters_numeric_allocations():
    req = load_requests(DATASET / "sample_marketing_requests.csv")[0]
    bundle = EvidenceBundleBuilder(
        SQLiteRepository(DATASET),
        BriefRepository(DATASET / "campaign_briefs"),
    ).build(req)

    plain = DecisionPlanner(LLMClient(enable_llm=False)).plan(bundle)
    with_creative = DecisionPlanner(LLMClient(enable_llm=False), dataset_dir=DATASET).plan(bundle)

    assert plain.allocations == with_creative.allocations
    assert plain.unallocated_budget_usd == with_creative.unallocated_budget_usd
    assert len(with_creative.creative_recommendations) > 0
    assert len(with_creative.comparisons) >= 2  # analyzed ab-test_01 + proposed follow-up

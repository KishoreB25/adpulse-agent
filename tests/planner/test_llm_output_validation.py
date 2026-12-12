from pathlib import Path

from adpulse.data.brief_loader import BriefRepository
from adpulse.data.csv_loader import load_requests
from adpulse.data.evidence_builder import EvidenceBundleBuilder
from adpulse.data.sqlite_repo import SQLiteRepository
from adpulse.llm.client import LLMClient
from adpulse.planner.decision_planner import DecisionPlanner

DATASET = Path(__file__).resolve().parents[2] / "dataset"


class _BrokenOrMaliciousLLM(LLMClient):
    def __init__(self) -> None:
        super().__init__(enable_llm=False)
        self.enable_llm = True

    def generate_text(self, prompt: str, fallback_text: str) -> str:
        # Even if an LLM tries to return empty or weird text, allocations remain deterministic
        return "" or fallback_text


def test_llm_cannot_alter_validated_allocations():
    req = load_requests(DATASET / "sample_marketing_requests.csv")[0]
    bundle = EvidenceBundleBuilder(
        SQLiteRepository(DATASET),
        BriefRepository(DATASET / "campaign_briefs"),
    ).build(req)

    det_plan = DecisionPlanner(LLMClient(enable_llm=False)).plan(bundle)
    llm_plan = DecisionPlanner(_BrokenOrMaliciousLLM()).plan(bundle)

    assert det_plan.allocations == llm_plan.allocations
    assert det_plan.unallocated_budget_usd == llm_plan.unallocated_budget_usd
    assert det_plan.decision_metrics == llm_plan.decision_metrics
    assert llm_plan.rationale

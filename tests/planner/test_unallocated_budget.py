from pathlib import Path

from adpulse.data.brief_loader import BriefRepository
from adpulse.data.csv_loader import load_requests
from adpulse.data.evidence_builder import EvidenceBundleBuilder
from adpulse.data.sqlite_repo import SQLiteRepository
from adpulse.optimizer.allocator import optimize_allocations

DATASET = Path(__file__).resolve().parents[2] / "dataset"


def test_zero_budget_and_insufficient_evidence_leave_budget_unallocated():
    reqs = {r.case_id: r for r in load_requests(DATASET / "sample_marketing_requests.csv")}
    builder = EvidenceBundleBuilder(
        SQLiteRepository(DATASET),
        BriefRepository(DATASET / "campaign_briefs"),
    )

    # case_13 has budget 200 and no qualified candidates in sample_output
    res13 = optimize_allocations(builder.build(reqs["case_13"]))
    assert res13.allocations == ()
    assert res13.unallocated_budget_usd == 200.0

    # case_34 has budget 0
    res34 = optimize_allocations(builder.build(reqs["case_34"]))
    assert res34.allocations == ()
    assert res34.unallocated_budget_usd == 0.0

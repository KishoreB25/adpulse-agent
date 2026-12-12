import csv
import json
from pathlib import Path

from adpulse.constraints.validator import AllocationItem, validate_plan
from adpulse.data.brief_loader import BriefRepository
from adpulse.data.csv_loader import load_requests
from adpulse.data.evidence_builder import EvidenceBundleBuilder
from adpulse.data.sqlite_repo import SQLiteRepository
from adpulse.planner.decision_planner import DecisionPlanner
from adpulse.planner.serializer import OUTPUT_COLUMNS, serialize_plans_to_csv

DATASET = Path(__file__).resolve().parents[2] / "dataset"


def test_golden_sample_cases_and_csv_serialization(tmp_path: Path):
    reqs = {r.case_id: r for r in load_requests(DATASET / "sample_marketing_requests.csv")}
    builder = EvidenceBundleBuilder(
        SQLiteRepository(DATASET),
        BriefRepository(DATASET / "campaign_briefs"),
    )
    planner = DecisionPlanner()

    golden_ids = ["case_01", "case_03", "case_12", "case_13", "case_27", "case_34"]
    plans = []
    for cid in golden_ids:
        bundle = builder.build(reqs[cid])
        plan = planner.plan(bundle)
        plans.append(plan)

        alloc_items = [
            AllocationItem(
                ad_variant_id=a["ad_variant_id"],
                scope_id=a["scope"]["scope_id"],
                allocation_usd=float(a["allocation_usd"]),
            )
            for a in plan.allocations
        ]
        val = validate_plan(bundle, alloc_items, float(plan.unallocated_budget_usd))
        assert val.valid, f"{cid} failed validation: {val.violations}"
        assert plan.rationale
        assert len(plan.evidence_refs) > 0

    # Verify case_01 matches expected allocations from sample_output
    c01_allocs = {(a["ad_variant_id"], a["scope"]["scope_id"]): a["allocation_usd"] for a in plans[0].allocations}
    assert c01_allocs == {("ad_12", "scope_110"): 55, ("ad_13", "scope_29"): 110}
    assert plans[0].unallocated_budget_usd == 15

    out_csv = tmp_path / "golden_output.csv"
    serialize_plans_to_csv(plans, out_csv)
    with out_csv.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == OUTPUT_COLUMNS
        rows = list(reader)
        assert len(rows) == len(golden_ids)
        for r in rows:
            for col in (
                "allocations_json",
                "decision_metrics_json",
                "creative_recommendations_json",
                "comparisons_json",
                "evidence_refs_json",
            ):
                parsed = json.loads(r[col])
                assert isinstance(parsed, list)

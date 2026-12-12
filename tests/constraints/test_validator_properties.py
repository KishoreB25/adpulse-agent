import csv
import json
import random
from pathlib import Path

from adpulse.constraints.validator import AllocationItem, validate_plan
from adpulse.data.brief_loader import BriefRepository
from adpulse.data.csv_loader import load_requests
from adpulse.data.evidence_builder import EvidenceBundleBuilder
from adpulse.data.sqlite_repo import SQLiteRepository

DATASET = Path(__file__).resolve().parents[2] / "dataset"


def test_sample_output_plans_pass_independent_validator():
    reqs = {r.case_id: r for r in load_requests(DATASET / "sample_marketing_requests.csv")}
    builder = EvidenceBundleBuilder(
        SQLiteRepository(DATASET),
        BriefRepository(DATASET / "campaign_briefs"),
    )
    with (DATASET / "sample_output.csv").open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    assert len(rows) == 37
    for row in rows:
        req = reqs[row["case_id"]]
        bundle = builder.build(req)
        allocs_raw = json.loads(row["allocations_json"])
        allocs = [
            AllocationItem(
                ad_variant_id=a["ad_variant_id"],
                scope_id=a["scope"]["scope_id"],
                allocation_usd=float(a["allocation_usd"]),
            )
            for a in allocs_raw
        ]
        unalloc = float(row["unallocated_budget_usd"])
        res = validate_plan(bundle, allocs, unalloc)
        assert res.valid, f"{req.case_id} failed validation: {res.violations}"


def test_random_budget_splits_against_sample_bundle():
    rng = random.Random(42)
    req = load_requests(DATASET / "sample_marketing_requests.csv")[0]
    builder = EvidenceBundleBuilder(
        SQLiteRepository(DATASET),
        BriefRepository(DATASET / "campaign_briefs"),
    )
    bundle = builder.build(req)

    # Known valid allocation in case_01: ad_12@scope_110 (cap 55), ad_13@scope_29 (cap 110)
    for _ in range(25):
        a1 = round(rng.uniform(0.0, 55.0), 2)
        a2 = round(rng.uniform(0.0, 110.0), 2)
        unalloc = round(req.budget_usd - a1 - a2, 4)
        res = validate_plan(
            bundle,
            [AllocationItem("ad_12", "scope_110", a1), AllocationItem("ad_13", "scope_29", a2)],
            unalloc,
        )
        assert res.valid, res.violations

        # Overspending cap must always fail
        bad = validate_plan(
            bundle,
            [AllocationItem("ad_12", "scope_110", 55.01)],
            round(req.budget_usd - 55.01, 4),
        )
        assert not bad.valid

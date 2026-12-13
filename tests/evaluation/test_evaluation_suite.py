import csv
import json
import random
from pathlib import Path

from adpulse.data.brief_loader import BriefRepository
from adpulse.data.csv_loader import load_requests
from adpulse.data.evidence_builder import EvidenceBundleBuilder
from adpulse.data.sqlite_repo import SQLiteRepository
from adpulse.llm.client import LLMClient
from adpulse.planner.decision_planner import DecisionPlanner
from adpulse.planner.serializer import OUTPUT_COLUMNS, serialize_plans_to_csv
from evaluation.evaluator import evaluate_csv_file, evaluate_row

DATASET = Path(__file__).resolve().parents[2] / "dataset"


def test_sample_37_full_evaluation_and_schema(tmp_path: Path):
    reqs = load_requests(DATASET / "sample_marketing_requests.csv")
    builder = EvidenceBundleBuilder(
        SQLiteRepository(DATASET),
        BriefRepository(DATASET / "campaign_briefs"),
    )
    planner = DecisionPlanner(LLMClient(enable_llm=False), dataset_dir=DATASET)
    plans = [planner.plan(builder.build(r)) for r in reqs]

    out_csv = tmp_path / "sample_out.csv"
    serialize_plans_to_csv(plans, out_csv)

    evals = evaluate_csv_file(DATASET / "sample_marketing_requests.csv", out_csv, DATASET)
    assert len(evals) == 37
    assert all(e.verdict == "PASS" for e in evals)


def test_evaluator_catches_tampered_budget_and_evidence(tmp_path: Path):
    reqs = load_requests(DATASET / "sample_marketing_requests.csv")
    req = reqs[0]
    builder = EvidenceBundleBuilder(
        SQLiteRepository(DATASET),
        BriefRepository(DATASET / "campaign_briefs"),
    )
    bundle = builder.build(req)
    planner = DecisionPlanner(LLMClient(enable_llm=False), dataset_dir=DATASET)
    plan = planner.plan(bundle)

    out_csv = tmp_path / "one.csv"
    serialize_plans_to_csv([plan], out_csv)
    with out_csv.open("r", encoding="utf-8", newline="") as f:
        row = next(csv.DictReader(f))

    # Good row passes
    assert evaluate_row(row, bundle).verdict == "PASS"

    # Tamper unallocated_budget_usd -> FAIL
    bad_budget = dict(row, unallocated_budget_usd="999")
    res_b = evaluate_row(bad_budget, bundle)
    assert res_b.verdict == "FAIL" and not res_b.decision_ok

    # Tamper evidence_refs_json with fabricated ID -> FAIL
    bad_ref = dict(row, evidence_refs_json=json.dumps([{"source_id": "fake_999", "detail": "x"}]))
    res_r = evaluate_row(bad_ref, bundle)
    assert res_r.verdict == "FAIL" and not res_r.evidence_ok


def test_shuffled_request_order_determinism():
    reqs = load_requests(DATASET / "sample_marketing_requests.csv")[:10]
    shuffled = list(reqs)
    random.Random(7).shuffle(shuffled)

    builder = EvidenceBundleBuilder(
        SQLiteRepository(DATASET),
        BriefRepository(DATASET / "campaign_briefs"),
    )
    planner = DecisionPlanner(LLMClient(enable_llm=False), dataset_dir=DATASET)

    plans_a = {p.case_id: p for p in (planner.plan(builder.build(r)) for r in reqs)}
    plans_b = {p.case_id: p for p in (planner.plan(builder.build(r)) for r in shuffled)}
    for cid in plans_a:
        assert plans_a[cid].allocations == plans_b[cid].allocations
        assert plans_a[cid].unallocated_budget_usd == plans_b[cid].unallocated_budget_usd
        assert plans_a[cid].decision_metrics == plans_b[cid].decision_metrics

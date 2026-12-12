import csv
from datetime import date
from pathlib import Path

DATASET = Path(__file__).resolve().parents[2] / "dataset"
REQUIRED_REQUEST_COLS = [
    "case_id",
    "campaign_id",
    "question",
    "as_of",
    "decision_deadline",
    "budget_usd",
    "objective",
    "success_event",
    "outcome_value_usd",
    "incentive_cost_usd",
    "secondary_metric",
    "secondary_operator",
    "secondary_limit_pct",
]
REQUIRED_OUTPUT_COLS = [
    "case_id",
    "allocations_json",
    "unallocated_budget_usd",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
    "rationale",
]
VALID_OBJECTIVES = {"cost_per_outcome", "net_value", "max_confirmed_outcomes"}
VALID_OPERATORS = {"<=", ">="}


def _read_csv(path: Path):
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


def test_scored_requests_contract():
    headers, rows = _read_csv(DATASET / "marketing_requests.csv")
    assert headers == REQUIRED_REQUEST_COLS
    assert len(rows) == 500
    case_ids = [r["case_id"] for r in rows]
    assert len(set(case_ids)) == 500
    for r in rows:
        date.fromisoformat(r["as_of"])
        date.fromisoformat(r["decision_deadline"])
        assert float(r["budget_usd"]) >= 0
        assert r["objective"] in VALID_OBJECTIVES
        assert r["secondary_operator"] in VALID_OPERATORS
        float(r["secondary_limit_pct"])


def test_sample_requests_and_output_contract():
    req_headers, req_rows = _read_csv(DATASET / "sample_marketing_requests.csv")
    assert req_headers == REQUIRED_REQUEST_COLS
    assert len(req_rows) == 37
    assert len({r["case_id"] for r in req_rows}) == 37

    out_headers, out_rows = _read_csv(DATASET / "sample_output.csv")
    assert out_headers == REQUIRED_OUTPUT_COLS
    assert len(out_rows) == 37
    assert {r["case_id"] for r in out_rows} == {r["case_id"] for r in req_rows}

    tmpl_headers, tmpl_rows = _read_csv(DATASET / "output.csv")
    assert tmpl_headers == REQUIRED_OUTPUT_COLS
    assert len(tmpl_rows) == 0

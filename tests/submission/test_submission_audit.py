import csv
import json
from pathlib import Path

from adpulse.planner.serializer import OUTPUT_COLUMNS
from evaluation.evaluator import evaluate_csv_file

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "dataset"
OUTPUT_CSV = ROOT / "output.csv"


def test_output_csv_exists_utf8_lf_and_exact_schema():
    assert OUTPUT_CSV.exists(), "output.csv missing at repository root"
    raw = OUTPUT_CSV.read_bytes()
    assert b"\r\n" not in raw, "output.csv must use LF line endings, not CRLF"
    text = raw.decode("utf-8")
    lines = text.splitlines()
    assert len(lines) == 501  # header + 500 cases

    with OUTPUT_CSV.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == OUTPUT_COLUMNS
        rows = list(reader)

    with (DATASET / "marketing_requests.csv").open("r", encoding="utf-8", newline="") as f:
        scored_ids = [r["case_id"] for r in csv.DictReader(f)]

    assert [r["case_id"] for r in rows] == scored_ids

    for r in rows:
        for col in (
            "allocations_json",
            "decision_metrics_json",
            "creative_recommendations_json",
            "comparisons_json",
            "evidence_refs_json",
        ):
            assert "\n" not in r[col]
            parsed = json.loads(r[col])
            assert isinstance(parsed, list)


def test_output_csv_passes_independent_500_case_audit():
    evals = evaluate_csv_file(DATASET / "marketing_requests.csv", OUTPUT_CSV, DATASET)
    assert len(evals) == 500
    failed = [e for e in evals if e.verdict != "PASS"]
    assert not failed, f"Audit failures: {failed[:5]}"


def test_evaluation_and_usage_reports_exist():
    eval_md = ROOT / "code" / "evaluation" / "evaluation.md"
    usage_md = ROOT / "code" / "evaluation" / "usage_report.md"
    assert eval_md.exists() and eval_md.stat().st_size > 0
    assert usage_md.exists() and usage_md.stat().st_size > 0
    assert "| case_500 |" in eval_md.read_text(encoding="utf-8")

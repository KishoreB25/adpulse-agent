import csv
import sqlite3
from pathlib import Path

DATASET = Path(__file__).resolve().parents[2] / "dataset"


def _open_ro(db_name: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{DATASET / db_name}?mode=ro", uri=True)


def test_zero_orphan_foreign_keys():
    conns = {
        name: _open_ro(f"{name}.sqlite")
        for name in (
            "ads",
            "case_scopes",
            "ad_limits",
            "delivery_report",
            "outcome_reports",
            "secondary_reports",
            "ab_tests",
            "video_segment_metrics",
        )
    }
    try:
        ad_ids = {r[0] for r in conns["ads"].execute("SELECT ad_id FROM ads")}
        scope_ids = {r[0] for r in conns["case_scopes"].execute("SELECT scope_id FROM case_scopes")}
        delivery_ids = {r[0] for r in conns["delivery_report"].execute("SELECT delivery_id FROM delivery_report")}

        assert {r[0] for r in conns["delivery_report"].execute("SELECT ad_id FROM delivery_report")} <= ad_ids
        assert {r[0] for r in conns["delivery_report"].execute("SELECT scope_id FROM delivery_report")} <= scope_ids
        assert {r[0] for r in conns["ad_limits"].execute("SELECT ad_id FROM ad_limits")} <= ad_ids
        assert {r[0] for r in conns["ad_limits"].execute("SELECT scope_id FROM ad_limits")} <= scope_ids
        assert {r[0] for r in conns["outcome_reports"].execute("SELECT delivery_id FROM outcome_reports")} <= delivery_ids
        assert {r[0] for r in conns["secondary_reports"].execute("SELECT delivery_id FROM secondary_reports")} <= delivery_ids
        assert {r[0] for r in conns["ab_tests"].execute("SELECT delivery_id FROM ab_tests")} <= delivery_ids
        assert {r[0] for r in conns["video_segment_metrics"].execute("SELECT delivery_id FROM video_segment_metrics")} <= delivery_ids

        cs_cases = {r[0] for r in conns["case_scopes"].execute("SELECT DISTINCT case_id FROM case_scopes WHERE case_id IS NOT NULL")}
        with (DATASET / "marketing_requests.csv").open("r", encoding="utf-8", newline="") as f:
            scored_cases = {r["case_id"] for r in csv.DictReader(f)}
        assert scored_cases <= cs_cases
    finally:
        for c in conns.values():
            c.close()

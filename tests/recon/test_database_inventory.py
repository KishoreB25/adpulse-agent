import sqlite3
from pathlib import Path

DATASET = Path(__file__).resolve().parents[2] / "dataset"

EXPECTED_TABLES = {
    "ab_tests.sqlite": ("ab_tests", 210),
    "ad_limits.sqlite": ("ad_limits", 792),
    "ads.sqlite": ("ads", 221),
    "case_scopes.sqlite": ("case_scopes", 1239),
    "delivery_report.sqlite": ("delivery_report", 2155),
    "outcome_reports.sqlite": ("outcome_reports", 4571),
    "secondary_reports.sqlite": ("secondary_reports", 2193),
    "video_segment_metrics.sqlite": ("video_segment_metrics", 594),
}


def test_all_databases_open_readonly_with_expected_counts():
    for db_name, (table_name, expected_rows) in EXPECTED_TABLES.items():
        db_path = DATASET / db_name
        assert db_path.exists(), f"Missing database: {db_name}"
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                (table_name,),
            )
            assert cur.fetchone() is not None, f"Missing table {table_name} in {db_name}"
            cur.execute(f"SELECT COUNT(*) FROM '{table_name}'")
            assert cur.fetchone()[0] == expected_rows
        finally:
            conn.close()

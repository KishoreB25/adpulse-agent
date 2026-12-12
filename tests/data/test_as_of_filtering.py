import sqlite3
from datetime import date
from pathlib import Path

from adpulse.data.sqlite_repo import SQLiteRepository


def test_as_of_excludes_future_records_and_keeps_boundary(tmp_path: Path):
    c = sqlite3.connect(tmp_path / "delivery_report.sqlite")
    c.execute(
        "CREATE TABLE delivery_report (delivery_id TEXT PRIMARY KEY, scope_id TEXT, delivery_date TEXT, impressions INTEGER, clicks INTEGER, interactions INTEGER, video_starts INTEGER, spend_usd REAL, ad_id TEXT)"
    )
    c.execute("INSERT INTO delivery_report VALUES ('d_past', 's1', '2026-06-04', 100, 10, NULL, NULL, 10.0, 'ad1')")
    c.execute("INSERT INTO delivery_report VALUES ('d_eq', 's1', '2026-06-05', 100, 10, NULL, NULL, 10.0, 'ad1')")
    c.execute("INSERT INTO delivery_report VALUES ('d_future', 's1', '2026-06-06', 100, 10, NULL, NULL, 10.0, 'ad1')")
    c.commit()
    c.close()

    c = sqlite3.connect(tmp_path / "outcome_reports.sqlite")
    c.execute(
        "CREATE TABLE outcome_reports (report_id TEXT PRIMARY KEY, delivery_id TEXT, event TEXT, stage TEXT, count INTEGER, reported_on TEXT, settles_on TEXT, measurement_definition TEXT)"
    )
    c.execute("INSERT INTO outcome_reports VALUES ('o1', 'd_past', 'ord', 'outcome', 2, '2026-06-05', NULL, NULL)")
    c.execute("INSERT INTO outcome_reports VALUES ('o2', 'd_past', 'ord', 'outcome', 99, '2026-06-06', NULL, NULL)")
    c.commit()
    c.close()

    repo = SQLiteRepository(tmp_path)
    deliveries = repo.get_delivery_performance(["s1"], date(2026, 6, 5))
    assert [d.delivery_id for d in deliveries] == ["d_past", "d_eq"]

    outcomes, dropped = repo.get_outcome_reports(["d_past"], date(2026, 6, 5))
    assert len(outcomes) == 1
    assert outcomes[0].count == 2
    assert dropped == 0

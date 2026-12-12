import sqlite3
from datetime import date
from pathlib import Path

from adpulse.data.sqlite_repo import SQLiteRepository


def test_snapshot_deduplication_prevents_double_counting(tmp_path: Path):
    c = sqlite3.connect(tmp_path / "outcome_reports.sqlite")
    c.execute(
        "CREATE TABLE outcome_reports (report_id TEXT PRIMARY KEY, delivery_id TEXT, event TEXT, stage TEXT, count INTEGER, reported_on TEXT, settles_on TEXT, measurement_definition TEXT)"
    )
    c.execute("INSERT INTO outcome_reports VALUES ('o1', 'd1', 'ord', 'outcome', 5, '2026-06-01', NULL, NULL)")
    c.execute("INSERT INTO outcome_reports VALUES ('o2', 'd1', 'ord', 'outcome', 8, '2026-06-03', NULL, NULL)")
    c.commit()
    c.close()

    c = sqlite3.connect(tmp_path / "ad_limits.sqlite")
    c.execute(
        "CREATE TABLE ad_limits (limit_id TEXT PRIMARY KEY, scope_id TEXT, ad_id TEXT, max_spend_usd REAL, remaining_capacity INTEGER, effective_on TEXT, reported_on TEXT, reason TEXT)"
    )
    c.execute("INSERT INTO ad_limits VALUES ('l1', 's1', 'a1', 50.0, 5, '2026-06-01', '2026-06-01', 'initial')")
    c.execute("INSERT INTO ad_limits VALUES ('l2', 's1', 'a1', 80.0, 10, '2026-06-03', '2026-06-03', 'updated')")
    c.commit()
    c.close()

    repo = SQLiteRepository(tmp_path)
    outs, dropped_o = repo.get_outcome_reports(["d1"], date(2026, 6, 5))
    assert len(outs) == 1
    assert dropped_o == 1
    assert outs[0].count == 8

    lims, dropped_l = repo.get_ad_limits(["s1"], date(2026, 6, 5))
    assert len(lims) == 1
    assert dropped_l == 1
    assert lims[0].max_spend_usd == 80.0

import sqlite3
from datetime import date
from pathlib import Path

from adpulse.data.sqlite_repo import SQLiteRepository
from adpulse.domain.models import DataStatus


def test_pending_unavailable_and_measured_zero_remain_distinct(tmp_path: Path):
    c = sqlite3.connect(tmp_path / "outcome_reports.sqlite")
    c.execute(
        "CREATE TABLE outcome_reports (report_id TEXT PRIMARY KEY, delivery_id TEXT, event TEXT, stage TEXT, count INTEGER, reported_on TEXT, settles_on TEXT, measurement_definition TEXT)"
    )
    c.execute("INSERT INTO outcome_reports VALUES ('o_zero', 'd1', 'ord', 'outcome', 0, '2026-06-01', NULL, NULL)")
    c.execute("INSERT INTO outcome_reports VALUES ('o_pend', 'd2', 'ord', 'outcome', NULL, '2026-06-01', '2026-06-10', NULL)")
    c.execute("INSERT INTO outcome_reports VALUES ('o_unavail', 'd3', 'ord', 'outcome', NULL, '2026-06-01', NULL, NULL)")
    c.commit()
    c.close()

    c = sqlite3.connect(tmp_path / "secondary_reports.sqlite")
    c.execute(
        "CREATE TABLE secondary_reports (report_id TEXT PRIMARY KEY, delivery_id TEXT, metric TEXT, numerator INTEGER, denominator INTEGER, window_days INTEGER, reported_on TEXT, settles_on TEXT)"
    )
    c.execute("INSERT INTO secondary_reports VALUES ('s_zero', 'd1', 'ret', 0, 10, 7, '2026-06-01', NULL)")
    c.execute("INSERT INTO secondary_reports VALUES ('s_pend', 'd2', 'ret', NULL, 10, 7, '2026-06-01', '2026-06-10')")
    c.execute("INSERT INTO secondary_reports VALUES ('s_zero_den', 'd3', 'ret', 0, 0, 7, '2026-06-01', NULL)")
    c.commit()
    c.close()

    repo = SQLiteRepository(tmp_path)
    outs, _ = repo.get_outcome_reports(["d1", "d2", "d3"], date(2026, 6, 5))
    by_deliv_o = {o.delivery_id: o for o in outs}
    assert by_deliv_o["d1"].count == 0 and by_deliv_o["d1"].status == DataStatus.CONFIRMED
    assert by_deliv_o["d2"].count is None and by_deliv_o["d2"].status == DataStatus.PENDING
    assert by_deliv_o["d3"].count is None and by_deliv_o["d3"].status == DataStatus.UNAVAILABLE

    secs, _ = repo.get_secondary_metrics(["d1", "d2", "d3"], date(2026, 6, 5))
    by_deliv_s = {s.delivery_id: s for s in secs}
    assert by_deliv_s["d1"].numerator == 0 and by_deliv_s["d1"].status == DataStatus.CONFIRMED
    assert by_deliv_s["d2"].numerator is None and by_deliv_s["d2"].status == DataStatus.PENDING
    assert by_deliv_s["d3"].status == DataStatus.UNAVAILABLE

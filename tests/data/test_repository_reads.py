import sqlite3
from datetime import date
from pathlib import Path

from adpulse.data.sqlite_repo import SQLiteRepository


def _create_fixture_dbs(base: Path) -> None:
    base.mkdir(parents=True, exist_ok=True)

    c = sqlite3.connect(base / "case_scopes.sqlite")
    c.execute(
        "CREATE TABLE case_scopes (scope_id TEXT PRIMARY KEY, case_id TEXT, country TEXT, region TEXT, audience TEXT, platform TEXT, channel TEXT, device TEXT, os TEXT, language TEXT, age_band TEXT, eligible INTEGER, max_spend_usd REAL)"
    )
    c.execute(
        "INSERT INTO case_scopes VALUES ('s1', 'c1', 'US', 'Boston', 'commuters', 'Facebook', 'feed', 'mobile', 'iOS', 'en-US', '18+', 1, 100.0)"
    )
    c.commit()
    c.close()

    c = sqlite3.connect(base / "ads.sqlite")
    c.execute(
        "CREATE TABLE ads (ad_id TEXT PRIMARY KEY, campaign_id TEXT, ad_copy TEXT, cta TEXT, media_path TEXT, ad_source TEXT, brand TEXT)"
    )
    c.execute(
        "INSERT INTO ads VALUES ('ad1', 'camp1', 'Buy coffee', 'Order now', 'media/a.jpg\nmedia/b.jpg', 'campaign', 'BrandX')"
    )
    c.commit()
    c.close()

    c = sqlite3.connect(base / "delivery_report.sqlite")
    c.execute(
        "CREATE TABLE delivery_report (delivery_id TEXT PRIMARY KEY, scope_id TEXT, delivery_date TEXT, impressions INTEGER, clicks INTEGER, interactions INTEGER, video_starts INTEGER, spend_usd REAL, ad_id TEXT)"
    )
    c.execute("INSERT INTO delivery_report VALUES ('d1', 's1', '2026-05-01', 1000, 50, 20, NULL, 40.0, 'ad1')")
    c.commit()
    c.close()

    c = sqlite3.connect(base / "outcome_reports.sqlite")
    c.execute(
        "CREATE TABLE outcome_reports (report_id TEXT PRIMARY KEY, delivery_id TEXT, event TEXT, stage TEXT, count INTEGER, reported_on TEXT, settles_on TEXT, measurement_definition TEXT)"
    )
    c.execute("INSERT INTO outcome_reports VALUES ('o1', 'd1', 'order', 'outcome', 5, '2026-05-02', NULL, 'confirmed')")
    c.commit()
    c.close()

    c = sqlite3.connect(base / "secondary_reports.sqlite")
    c.execute(
        "CREATE TABLE secondary_reports (report_id TEXT PRIMARY KEY, delivery_id TEXT, metric TEXT, numerator INTEGER, denominator INTEGER, window_days INTEGER, reported_on TEXT, settles_on TEXT)"
    )
    c.execute("INSERT INTO secondary_reports VALUES ('sec1', 'd1', 'return_rate', 1, 10, 7, '2026-05-03', NULL)")
    c.commit()
    c.close()

    c = sqlite3.connect(base / "ad_limits.sqlite")
    c.execute(
        "CREATE TABLE ad_limits (limit_id TEXT PRIMARY KEY, scope_id TEXT, ad_id TEXT, max_spend_usd REAL, remaining_capacity INTEGER, effective_on TEXT, reported_on TEXT, reason TEXT)"
    )
    c.execute("INSERT INTO ad_limits VALUES ('lim1', 's1', 'ad1', 60.0, 10, '2026-05-01', '2026-05-01', 'cap')")
    c.commit()
    c.close()

    c = sqlite3.connect(base / "ab_tests.sqlite")
    c.execute(
        "CREATE TABLE ab_tests (comparison_id TEXT, arm_id TEXT, delivery_id TEXT, assignment_method TEXT, changed_element TEXT, held_fixed TEXT, reported_on TEXT)"
    )
    c.execute("INSERT INTO ab_tests VALUES ('ab1', 'arm1', 'd1', 'random', 'copy', 'audience', '2026-05-03')")
    c.commit()
    c.close()

    c = sqlite3.connect(base / "video_segment_metrics.sqlite")
    c.execute(
        "CREATE TABLE video_segment_metrics (segment_report_id TEXT PRIMARY KEY, delivery_id TEXT, segment_start_ms INTEGER, segment_end_ms INTEGER, playbacks_at_start INTEGER, playbacks_at_end INTEGER, cta_clicks INTEGER, reported_on TEXT)"
    )
    c.execute("INSERT INTO video_segment_metrics VALUES ('v1', 'd1', 0, 3000, 100, 80, 5, '2026-05-02')")
    c.commit()
    c.close()


def test_repository_reads_from_fixture(tmp_path: Path):
    _create_fixture_dbs(tmp_path)
    repo = SQLiteRepository(tmp_path)

    scopes = repo.get_case_scopes("c1")
    assert len(scopes) == 1 and scopes[0].scope_id == "s1" and scopes[0].eligible is True

    ads = repo.get_ads_for_campaign("camp1")
    assert len(ads) == 1 and ads[0].media_paths == ("media/a.jpg", "media/b.jpg")

    deliveries = repo.get_delivery_performance(["s1"], date(2026, 5, 5))
    assert len(deliveries) == 1 and deliveries[0].spend_usd == 40.0

    outcomes, dropped = repo.get_outcome_reports(["d1"], date(2026, 5, 5))
    assert len(outcomes) == 1 and dropped == 0 and outcomes[0].count == 5

    sec, _ = repo.get_secondary_metrics(["d1"], date(2026, 5, 5))
    assert len(sec) == 1 and sec[0].numerator == 1

    lims, _ = repo.get_ad_limits(["s1"], date(2026, 5, 5))
    assert len(lims) == 1 and lims[0].max_spend_usd == 60.0

    ab = repo.get_ab_tests(["d1"], date(2026, 5, 5))
    assert len(ab) == 1 and ab[0].comparison_id == "ab1"

    vids = repo.get_video_segment_metrics(["d1"], date(2026, 5, 5))
    assert len(vids) == 1 and vids[0].cta_clicks == 5

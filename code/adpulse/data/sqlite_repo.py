"""Read-only, parameterized, as-of-aware SQLite repository."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Iterator, Sequence

from adpulse.domain.models import (
    ABTestArmRecord,
    AdCreative,
    AdLimit,
    CaseScope,
    DataStatus,
    DeliveryRecord,
    OutcomeReport,
    SecondaryReport,
    VideoSegmentMetric,
)


def _placeholders(items: Sequence[str]) -> str:
    return ",".join("?" for _ in items)


def _parse_bool_int(val: int | None) -> bool | None:
    if val is None:
        return None
    return bool(val)


class SQLiteRepository:
    """Provides typed, read-only access to all 8 AdPulse SQLite databases."""

    def __init__(self, dataset_dir: Path) -> None:
        self._dataset_dir = Path(dataset_dir)

    @contextmanager
    def _connect_ro(self, db_filename: str) -> Iterator[sqlite3.Connection]:
        db_path = self._dataset_dir / db_filename
        if not db_path.exists():
            raise FileNotFoundError(f"SQLite database not found: {db_path}")
        uri = f"file:{db_path.as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def get_case_scopes(self, case_id: str) -> list[CaseScope]:
        """Return all scopes belonging to a specific case_id."""
        with self._connect_ro("case_scopes.sqlite") as conn:
            rows = conn.execute(
                """
                SELECT scope_id, case_id, country, region, audience, platform,
                       channel, device, os, language, age_band, eligible, max_spend_usd
                FROM case_scopes
                WHERE case_id = ?
                ORDER BY scope_id
                """,
                (case_id,),
            ).fetchall()
        return [self._row_to_scope(r) for r in rows]

    def get_scopes_by_ids(self, scope_ids: Sequence[str]) -> list[CaseScope]:
        """Return scopes for a list of scope_ids (used for peer/benchmark scopes)."""
        if not scope_ids:
            return []
        ph = _placeholders(scope_ids)
        with self._connect_ro("case_scopes.sqlite") as conn:
            rows = conn.execute(
                f"""
                SELECT scope_id, case_id, country, region, audience, platform,
                       channel, device, os, language, age_band, eligible, max_spend_usd
                FROM case_scopes
                WHERE scope_id IN ({ph})
                ORDER BY scope_id
                """,
                tuple(scope_ids),
            ).fetchall()
        return [self._row_to_scope(r) for r in rows]

    @staticmethod
    def _row_to_scope(r: sqlite3.Row) -> CaseScope:
        return CaseScope(
            scope_id=r["scope_id"],
            case_id=r["case_id"],
            country=r["country"],
            region=r["region"],
            audience=r["audience"],
            platform=r["platform"],
            channel=r["channel"],
            device=r["device"],
            os=r["os"],
            language=r["language"],
            age_band=r["age_band"],
            eligible=_parse_bool_int(r["eligible"]),
            max_spend_usd=float(r["max_spend_usd"]) if r["max_spend_usd"] is not None else None,
        )

    def get_ads_for_campaign(self, campaign_id: str) -> list[AdCreative]:
        """Return all campaign and peer ads linked to campaign_id."""
        with self._connect_ro("ads.sqlite") as conn:
            rows = conn.execute(
                """
                SELECT ad_id, campaign_id, ad_copy, cta, media_path, ad_source, brand
                FROM ads
                WHERE campaign_id = ?
                ORDER BY ad_id
                """,
                (campaign_id,),
            ).fetchall()
        return [self._row_to_ad(r) for r in rows]

    def get_ads_by_ids(self, ad_ids: Sequence[str]) -> list[AdCreative]:
        """Return ads matching specific ad_ids."""
        if not ad_ids:
            return []
        ph = _placeholders(ad_ids)
        with self._connect_ro("ads.sqlite") as conn:
            rows = conn.execute(
                f"""
                SELECT ad_id, campaign_id, ad_copy, cta, media_path, ad_source, brand
                FROM ads
                WHERE ad_id IN ({ph})
                ORDER BY ad_id
                """,
                tuple(ad_ids),
            ).fetchall()
        return [self._row_to_ad(r) for r in rows]

    @staticmethod
    def _row_to_ad(r: sqlite3.Row) -> AdCreative:
        raw_media = r["media_path"] or ""
        media_paths = tuple(p.strip() for p in raw_media.splitlines() if p.strip())
        return AdCreative(
            ad_id=r["ad_id"],
            campaign_id=r["campaign_id"],
            ad_copy=r["ad_copy"],
            cta=r["cta"],
            media_paths=media_paths,
            ad_source=r["ad_source"],
            brand=r["brand"],
        )

    def get_delivery_performance(
        self,
        scope_ids: Sequence[str],
        as_of: date,
    ) -> list[DeliveryRecord]:
        """Return deliveries for scope_ids with delivery_date <= as_of."""
        if not scope_ids:
            return []
        ph = _placeholders(scope_ids)
        with self._connect_ro("delivery_report.sqlite") as conn:
            rows = conn.execute(
                f"""
                SELECT delivery_id, scope_id, ad_id, delivery_date, impressions,
                       clicks, interactions, video_starts, spend_usd
                FROM delivery_report
                WHERE scope_id IN ({ph}) AND delivery_date <= ?
                ORDER BY delivery_date, delivery_id
                """,
                (*scope_ids, as_of.isoformat()),
            ).fetchall()
        return [self._row_to_delivery(r) for r in rows]

    def get_deliveries_for_ads(
        self,
        ad_ids: Sequence[str],
        as_of: date,
    ) -> list[DeliveryRecord]:
        """Return deliveries for specific ad_ids with delivery_date <= as_of (includes peer deliveries)."""
        if not ad_ids:
            return []
        ph = _placeholders(ad_ids)
        with self._connect_ro("delivery_report.sqlite") as conn:
            rows = conn.execute(
                f"""
                SELECT delivery_id, scope_id, ad_id, delivery_date, impressions,
                       clicks, interactions, video_starts, spend_usd
                FROM delivery_report
                WHERE ad_id IN ({ph}) AND delivery_date <= ?
                ORDER BY delivery_date, delivery_id
                """,
                (*ad_ids, as_of.isoformat()),
            ).fetchall()
        return [self._row_to_delivery(r) for r in rows]

    @staticmethod
    def _row_to_delivery(r: sqlite3.Row) -> DeliveryRecord:
        return DeliveryRecord(
            delivery_id=r["delivery_id"],
            scope_id=r["scope_id"],
            ad_id=r["ad_id"],
            delivery_date=date.fromisoformat(r["delivery_date"]),
            impressions=int(r["impressions"]),
            clicks=int(r["clicks"]),
            interactions=int(r["interactions"]) if r["interactions"] is not None else None,
            video_starts=int(r["video_starts"]) if r["video_starts"] is not None else None,
            spend_usd=float(r["spend_usd"]),
        )

    def get_outcome_reports(
        self,
        delivery_ids: Sequence[str],
        as_of: date,
    ) -> tuple[list[OutcomeReport], int]:
        """Return latest as-of outcome snapshot per (delivery_id, event, stage) and dropped count."""
        if not delivery_ids:
            return [], 0
        ph = _placeholders(delivery_ids)
        with self._connect_ro("outcome_reports.sqlite") as conn:
            rows = conn.execute(
                f"""
                SELECT report_id, delivery_id, event, stage, count,
                       reported_on, settles_on, measurement_definition
                FROM outcome_reports
                WHERE delivery_id IN ({ph}) AND reported_on <= ?
                ORDER BY reported_on ASC, report_id ASC
                """,
                (*delivery_ids, as_of.isoformat()),
            ).fetchall()

        latest: dict[tuple[str, str, str], OutcomeReport] = {}
        for r in rows:
            cnt = int(r["count"]) if r["count"] is not None else None
            settles_on = date.fromisoformat(r["settles_on"]) if r["settles_on"] else None
            if cnt is None:
                status = DataStatus.PENDING if settles_on is not None else DataStatus.UNAVAILABLE
            else:
                status = DataStatus.CONFIRMED
            key = (r["delivery_id"], r["event"], r["stage"])
            latest[key] = OutcomeReport(
                report_id=r["report_id"],
                delivery_id=r["delivery_id"],
                event=r["event"],
                stage=r["stage"],
                count=cnt,
                reported_on=date.fromisoformat(r["reported_on"]),
                settles_on=settles_on,
                measurement_definition=r["measurement_definition"],
                status=status,
            )
        dropped = len(rows) - len(latest)
        return list(latest.values()), dropped

    def get_secondary_metrics(
        self,
        delivery_ids: Sequence[str],
        as_of: date,
    ) -> tuple[list[SecondaryReport], int]:
        """Return latest as-of secondary metric snapshot per (delivery_id, metric) and dropped count."""
        if not delivery_ids:
            return [], 0
        ph = _placeholders(delivery_ids)
        with self._connect_ro("secondary_reports.sqlite") as conn:
            rows = conn.execute(
                f"""
                SELECT report_id, delivery_id, metric, numerator, denominator,
                       window_days, reported_on, settles_on
                FROM secondary_reports
                WHERE delivery_id IN ({ph}) AND reported_on <= ?
                ORDER BY reported_on ASC, report_id ASC
                """,
                (*delivery_ids, as_of.isoformat()),
            ).fetchall()

        latest: dict[tuple[str, str], SecondaryReport] = {}
        for r in rows:
            num = int(r["numerator"]) if r["numerator"] is not None else None
            den = int(r["denominator"]) if r["denominator"] is not None else None
            settles_on = date.fromisoformat(r["settles_on"]) if r["settles_on"] else None
            if num is None:
                status = DataStatus.PENDING if settles_on is not None else DataStatus.UNAVAILABLE
            elif den is None or den == 0:
                status = DataStatus.UNAVAILABLE
            else:
                status = DataStatus.CONFIRMED
            key = (r["delivery_id"], r["metric"])
            latest[key] = SecondaryReport(
                report_id=r["report_id"],
                delivery_id=r["delivery_id"],
                metric=r["metric"],
                numerator=num,
                denominator=den,
                window_days=int(r["window_days"]),
                reported_on=date.fromisoformat(r["reported_on"]),
                settles_on=settles_on,
                status=status,
            )
        dropped = len(rows) - len(latest)
        return list(latest.values()), dropped

    def get_ad_limits(
        self,
        scope_ids: Sequence[str],
        as_of: date,
        ad_ids: Sequence[str] | None = None,
    ) -> tuple[list[AdLimit], int]:
        """Return latest as-of ad_limit per (scope_id, ad_id) and dropped count."""
        if not scope_ids:
            return [], 0
        scope_ph = _placeholders(scope_ids)
        params: list[str] = [*scope_ids, as_of.isoformat(), as_of.isoformat()]
        ad_clause = ""
        if ad_ids is not None:
            if not ad_ids:
                return [], 0
            ad_clause = f" AND ad_id IN ({_placeholders(ad_ids)})"
            params.extend(ad_ids)

        with self._connect_ro("ad_limits.sqlite") as conn:
            rows = conn.execute(
                f"""
                SELECT limit_id, scope_id, ad_id, max_spend_usd, remaining_capacity,
                       effective_on, reported_on, reason
                FROM ad_limits
                WHERE scope_id IN ({scope_ph})
                  AND effective_on <= ?
                  AND reported_on <= ?
                  {ad_clause}
                ORDER BY effective_on ASC, reported_on ASC, limit_id ASC
                """,
                tuple(params),
            ).fetchall()

        latest: dict[tuple[str, str], AdLimit] = {}
        for r in rows:
            key = (r["scope_id"], r["ad_id"])
            latest[key] = AdLimit(
                limit_id=r["limit_id"],
                scope_id=r["scope_id"],
                ad_id=r["ad_id"],
                max_spend_usd=float(r["max_spend_usd"]) if r["max_spend_usd"] is not None else None,
                remaining_capacity=int(r["remaining_capacity"]) if r["remaining_capacity"] is not None else None,
                effective_on=date.fromisoformat(r["effective_on"]),
                reported_on=date.fromisoformat(r["reported_on"]),
                reason=r["reason"],
            )
        dropped = len(rows) - len(latest)
        return list(latest.values()), dropped

    def get_ab_tests(
        self,
        delivery_ids: Sequence[str],
        as_of: date,
    ) -> list[ABTestArmRecord]:
        """Return A/B test arm records for delivery_ids with reported_on <= as_of."""
        if not delivery_ids:
            return []
        ph = _placeholders(delivery_ids)
        with self._connect_ro("ab_tests.sqlite") as conn:
            comp_rows = conn.execute(
                f"""
                SELECT DISTINCT comparison_id
                FROM ab_tests
                WHERE delivery_id IN ({ph}) AND reported_on <= ?
                """,
                (*delivery_ids, as_of.isoformat()),
            ).fetchall()
            comp_ids = [r["comparison_id"] for r in comp_rows]
            if not comp_ids:
                return []
            cph = _placeholders(comp_ids)
            rows = conn.execute(
                f"""
                SELECT comparison_id, arm_id, delivery_id, assignment_method,
                       changed_element, held_fixed, reported_on
                FROM ab_tests
                WHERE comparison_id IN ({cph}) AND reported_on <= ?
                ORDER BY comparison_id, arm_id, delivery_id
                """,
                (*comp_ids, as_of.isoformat()),
            ).fetchall()
        return [
            ABTestArmRecord(
                comparison_id=r["comparison_id"],
                arm_id=r["arm_id"],
                delivery_id=r["delivery_id"],
                assignment_method=r["assignment_method"],
                changed_element=r["changed_element"],
                held_fixed=r["held_fixed"],
                reported_on=date.fromisoformat(r["reported_on"]),
            )
            for r in rows
        ]

    def get_video_segment_metrics(
        self,
        delivery_ids: Sequence[str],
        as_of: date,
    ) -> list[VideoSegmentMetric]:
        """Return video segment metrics for delivery_ids with reported_on <= as_of."""
        if not delivery_ids:
            return []
        ph = _placeholders(delivery_ids)
        with self._connect_ro("video_segment_metrics.sqlite") as conn:
            rows = conn.execute(
                f"""
                SELECT segment_report_id, delivery_id, segment_start_ms, segment_end_ms,
                       playbacks_at_start, playbacks_at_end, cta_clicks, reported_on
                FROM video_segment_metrics
                WHERE delivery_id IN ({ph}) AND reported_on <= ?
                ORDER BY delivery_id, segment_start_ms
                """,
                (*delivery_ids, as_of.isoformat()),
            ).fetchall()
        return [
            VideoSegmentMetric(
                segment_report_id=r["segment_report_id"],
                delivery_id=r["delivery_id"],
                segment_start_ms=int(r["segment_start_ms"]),
                segment_end_ms=int(r["segment_end_ms"]),
                playbacks_at_start=int(r["playbacks_at_start"]),
                playbacks_at_end=int(r["playbacks_at_end"]),
                cta_clicks=int(r["cta_clicks"]) if r["cta_clicks"] is not None else None,
                reported_on=date.fromisoformat(r["reported_on"]),
            )
            for r in rows
        ]

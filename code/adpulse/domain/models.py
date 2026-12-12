"""Typed domain models for requests, briefs, SQLite records, and evidence."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Optional


class DataStatus(str, Enum):
    """Explicit data-quality / settlement status matching output_json.md."""

    CONFIRMED = "confirmed"
    PENDING = "pending"
    UNAVAILABLE = "unavailable"
    PARTIAL_WINDOW = "partial_window"
    PROJECTED = "projected"


@dataclass(frozen=True)
class MarketingRequest:
    case_id: str
    campaign_id: str
    question: str
    as_of: date
    decision_deadline: date
    budget_usd: float
    objective: str
    success_event: str
    outcome_value_usd: Optional[float]
    incentive_cost_usd: Optional[float]
    secondary_metric: str
    secondary_operator: str
    secondary_limit_pct: float


@dataclass(frozen=True)
class CampaignBrief:
    campaign_id: str
    source_file: str
    title: str
    raw_text: str
    primary_metric_text: Optional[str] = None
    qualifying_outcome_text: Optional[str] = None
    total_budget_usd: Optional[float] = None


@dataclass(frozen=True)
class CaseScope:
    scope_id: str
    case_id: Optional[str]
    country: str
    region: Optional[str]
    audience: str
    platform: str
    channel: str
    device: Optional[str]
    os: Optional[str]
    language: Optional[str]
    age_band: Optional[str]
    eligible: Optional[bool]
    max_spend_usd: Optional[float]


@dataclass(frozen=True)
class AdCreative:
    ad_id: str
    campaign_id: str
    ad_copy: Optional[str]
    cta: Optional[str]
    media_paths: tuple[str, ...]
    ad_source: str
    brand: str


@dataclass(frozen=True)
class DeliveryRecord:
    delivery_id: str
    scope_id: str
    ad_id: str
    delivery_date: date
    impressions: int
    clicks: int
    interactions: Optional[int]
    video_starts: Optional[int]
    spend_usd: float


@dataclass(frozen=True)
class OutcomeReport:
    report_id: str
    delivery_id: str
    event: str
    stage: str
    count: Optional[int]
    reported_on: date
    settles_on: Optional[date]
    measurement_definition: Optional[str]
    status: DataStatus


@dataclass(frozen=True)
class SecondaryReport:
    report_id: str
    delivery_id: str
    metric: str
    numerator: Optional[int]
    denominator: Optional[int]
    window_days: int
    reported_on: date
    settles_on: Optional[date]
    status: DataStatus


@dataclass(frozen=True)
class AdLimit:
    limit_id: str
    scope_id: str
    ad_id: str
    max_spend_usd: Optional[float]
    remaining_capacity: Optional[int]
    effective_on: date
    reported_on: date
    reason: str


@dataclass(frozen=True)
class ABTestArmRecord:
    comparison_id: str
    arm_id: str
    delivery_id: str
    assignment_method: str
    changed_element: str
    held_fixed: str
    reported_on: date


@dataclass(frozen=True)
class VideoSegmentMetric:
    segment_report_id: str
    delivery_id: str
    segment_start_ms: int
    segment_end_ms: int
    playbacks_at_start: int
    playbacks_at_end: int
    cta_clicks: Optional[int]
    reported_on: date


@dataclass(frozen=True)
class EvidenceRef:
    source_id: str
    source_table: str
    detail: str
    record_date: Optional[str] = None


@dataclass(frozen=True)
class RetrievalDiagnostics:
    scopes_retrieved: int
    peer_scopes_retrieved: int
    ads_retrieved: int
    deliveries_retrieved: int
    outcomes_retrieved: int
    outcomes_deduped_dropped: int
    secondary_retrieved: int
    secondary_deduped_dropped: int
    limits_retrieved: int
    limits_deduped_dropped: int
    ab_tests_retrieved: int
    video_segments_retrieved: int


@dataclass(frozen=True)
class EvidenceBundle:
    request: MarketingRequest
    brief: CampaignBrief
    case_scopes: tuple[CaseScope, ...]
    peer_scopes: tuple[CaseScope, ...]
    ads: dict[str, AdCreative]
    deliveries: tuple[DeliveryRecord, ...]
    outcomes: tuple[OutcomeReport, ...]
    secondary_reports: tuple[SecondaryReport, ...]
    ad_limits: tuple[AdLimit, ...]
    ab_tests: tuple[ABTestArmRecord, ...]
    video_segments: tuple[VideoSegmentMetric, ...]
    evidence_refs: tuple[EvidenceRef, ...]
    diagnostics: RetrievalDiagnostics

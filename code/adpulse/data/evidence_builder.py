"""Request-scoped, as-of-aware evidence bundle builder."""

from __future__ import annotations

from adpulse.data.brief_loader import BriefRepository
from adpulse.data.sqlite_repo import SQLiteRepository
from adpulse.domain.models import (
    EvidenceBundle,
    EvidenceRef,
    MarketingRequest,
    RetrievalDiagnostics,
)
from adpulse.logging_utils import get_logger

logger = get_logger(__name__)


class EvidenceBundleBuilder:
    """Assembles a traceable, as-of-filtered EvidenceBundle for one MarketingRequest."""

    def __init__(self, sqlite_repo: SQLiteRepository, brief_repo: BriefRepository) -> None:
        self._repo = sqlite_repo
        self._briefs = brief_repo

    def build(self, request: MarketingRequest) -> EvidenceBundle:
        as_of = request.as_of
        brief = self._briefs.get_campaign_brief(request.campaign_id)
        case_scopes = self._repo.get_case_scopes(request.case_id)
        case_scope_ids = [s.scope_id for s in case_scopes]

        campaign_ads = self._repo.get_ads_for_campaign(request.campaign_id)
        ads_by_id = {ad.ad_id: ad for ad in campaign_ads}

        deliveries = self._repo.get_delivery_performance(case_scope_ids, as_of)

        # Also retrieve peer deliveries for peer ads in this campaign (benchmarking)
        peer_ad_ids = [ad.ad_id for ad in campaign_ads if ad.ad_source != "campaign"]
        peer_deliveries = self._repo.get_deliveries_for_ads(peer_ad_ids, as_of)

        seen_delivery_ids = {d.delivery_id for d in deliveries}
        for pd in peer_deliveries:
            if pd.delivery_id not in seen_delivery_ids:
                deliveries.append(pd)
                seen_delivery_ids.add(pd.delivery_id)

        # Fetch any peer scopes referenced by peer deliveries
        case_scope_set = set(case_scope_ids)
        extra_scope_ids = sorted({d.scope_id for d in deliveries if d.scope_id not in case_scope_set})
        peer_scopes = self._repo.get_scopes_by_ids(extra_scope_ids)

        # Ensure any ads referenced by deliveries are in ads_by_id
        missing_ad_ids = sorted({d.ad_id for d in deliveries if d.ad_id not in ads_by_id})
        if missing_ad_ids:
            for ad in self._repo.get_ads_by_ids(missing_ad_ids):
                ads_by_id[ad.ad_id] = ad

        all_delivery_ids = [d.delivery_id for d in deliveries]
        outcomes, outcomes_dropped = self._repo.get_outcome_reports(all_delivery_ids, as_of)
        secondary_reports, sec_dropped = self._repo.get_secondary_metrics(all_delivery_ids, as_of)
        ad_limits, limits_dropped = self._repo.get_ad_limits(
            case_scope_ids, as_of, ad_ids=list(ads_by_id.keys())
        )
        ab_tests = self._repo.get_ab_tests(all_delivery_ids, as_of)
        video_segments = self._repo.get_video_segment_metrics(all_delivery_ids, as_of)

        refs: list[EvidenceRef] = [
            EvidenceRef(
                source_id=request.case_id,
                source_table="marketing_requests",
                detail=f"Request budget=${request.budget_usd}, objective={request.objective}, {request.secondary_metric} {request.secondary_operator} {request.secondary_limit_pct}%",
                record_date=as_of.isoformat(),
            ),
            EvidenceRef(
                source_id=brief.source_file,
                source_table="campaign_briefs",
                detail=f"Campaign brief for {request.campaign_id}: {brief.title}",
            ),
        ]
        for d in deliveries:
            refs.append(
                EvidenceRef(
                    source_id=d.delivery_id,
                    source_table="delivery_report",
                    detail=f"ad={d.ad_id}, scope={d.scope_id}, spend=${d.spend_usd}, clicks={d.clicks}",
                    record_date=d.delivery_date.isoformat(),
                )
            )
        for o in outcomes:
            refs.append(
                EvidenceRef(
                    source_id=o.report_id,
                    source_table="outcome_reports",
                    detail=f"delivery={o.delivery_id}, event={o.event}, stage={o.stage}, count={o.count}, status={o.status.value}",
                    record_date=o.reported_on.isoformat(),
                )
            )
        for s in secondary_reports:
            refs.append(
                EvidenceRef(
                    source_id=s.report_id,
                    source_table="secondary_reports",
                    detail=f"delivery={s.delivery_id}, metric={s.metric}, num={s.numerator}, den={s.denominator}, status={s.status.value}",
                    record_date=s.reported_on.isoformat(),
                )
            )
        for lim in ad_limits:
            refs.append(
                EvidenceRef(
                    source_id=lim.limit_id,
                    source_table="ad_limits",
                    detail=f"scope={lim.scope_id}, ad={lim.ad_id}, max_spend_usd={lim.max_spend_usd}, remaining_capacity={lim.remaining_capacity}",
                    record_date=lim.reported_on.isoformat(),
                )
            )
        for comp_id in sorted({t.comparison_id for t in ab_tests}):
            refs.append(
                EvidenceRef(
                    source_id=comp_id,
                    source_table="ab_tests",
                    detail=f"A/B comparison {comp_id} retrieved as of {as_of.isoformat()}",
                    record_date=as_of.isoformat(),
                )
            )

        diag = RetrievalDiagnostics(
            scopes_retrieved=len(case_scopes),
            peer_scopes_retrieved=len(peer_scopes),
            ads_retrieved=len(ads_by_id),
            deliveries_retrieved=len(deliveries),
            outcomes_retrieved=len(outcomes),
            outcomes_deduped_dropped=outcomes_dropped,
            secondary_retrieved=len(secondary_reports),
            secondary_deduped_dropped=sec_dropped,
            limits_retrieved=len(ad_limits),
            limits_deduped_dropped=limits_dropped,
            ab_tests_retrieved=len(ab_tests),
            video_segments_retrieved=len(video_segments),
        )
        logger.debug("Built bundle for %s (as_of=%s): %s", request.case_id, as_of, diag)

        return EvidenceBundle(
            request=request,
            brief=brief,
            case_scopes=tuple(case_scopes),
            peer_scopes=tuple(peer_scopes),
            ads=ads_by_id,
            deliveries=tuple(deliveries),
            outcomes=tuple(outcomes),
            secondary_reports=tuple(secondary_reports),
            ad_limits=tuple(ad_limits),
            ab_tests=tuple(ab_tests),
            video_segments=tuple(video_segments),
            evidence_refs=tuple(refs),
            diagnostics=diag,
        )

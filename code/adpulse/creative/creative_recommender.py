"""Grounded creative recommendations from video segments, media assets, and ad copy."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

from adpulse.creative.inspector import VisualInspector
from adpulse.creative.media_loader import resolve_ad_media
from adpulse.domain.models import EvidenceBundle, EvidenceRef, VideoSegmentMetric
from adpulse.optimizer.allocator import CandidateEvaluation


def _fmt_ms(ms: int) -> str:
    secs = ms // 1000
    return f"{secs // 60:02d}:{secs % 60:02d}"


def recommend_creatives(
    bundle: EvidenceBundle,
    evaluations: Sequence[CandidateEvaluation],
    dataset_dir: Path,
    inspector: VisualInspector | None = None,
) -> tuple[list[dict[str, Any]], list[EvidenceRef]]:
    """Produce evidence-grounded creative recommendations without altering numeric allocations."""
    recs: list[dict[str, Any]] = []
    extra_refs: list[EvidenceRef] = []
    seen_rec_keys: set[tuple[str, str, str]] = set()

    deliv_to_ad = {d.delivery_id: d.ad_id for d in bundle.deliveries}

    # 1. Video segment analysis: look for strong post-opening segments (segment_start_ms > 0)
    segs_by_deliv: dict[str, list[VideoSegmentMetric]] = {}
    for seg in bundle.video_segments:
        segs_by_deliv.setdefault(seg.delivery_id, []).append(seg)

    for deliv_id, segs in segs_by_deliv.items():
        ad_id = deliv_to_ad.get(deliv_id)
        if not ad_id or ad_id not in bundle.ads:
            continue
        ad = bundle.ads[ad_id]
        if ad.ad_source != "campaign":
            continue
        later_segs = [s for s in segs if s.segment_start_ms > 0 and (s.cta_clicks or 0) > 0]
        if not later_segs:
            continue
        best_seg = max(later_segs, key=lambda s: (s.cta_clicks or 0, s.playbacks_at_end))
        ref_str = f"{_fmt_ms(best_seg.segment_start_ms)}–{_fmt_ms(best_seg.segment_end_ms)}"
        key = (ad_id, "video opening", ref_str)
        if key in seen_rec_keys:
            continue
        seen_rec_keys.add(key)

        assets = resolve_ad_media(dataset_dir, ad)
        if inspector is not None and assets:
            obs = inspector.inspect_asset(assets[0], bundle.request.question, segment_reference=ref_str)
            extra_refs.append(
                EvidenceRef(
                    source_id=f"visual:{ad_id}",
                    source_table="media",
                    detail=obs.summary,
                )
            )

        recs.append(
            {
                "ad_variant_id": ad_id,
                "element": "video opening",
                "reference": ref_str,
                "proposed_change": (
                    f"Test opening with the {ref_str} segment, which generated "
                    f"{best_seg.cta_clicks} CTA clicks across {best_seg.playbacks_at_start} viewers."
                ),
            }
        )
        extra_refs.append(
            EvidenceRef(
                source_id=best_seg.segment_report_id,
                source_table="video_segment_metrics",
                detail=(
                    f"{ad_id} ({deliv_id}) segment {ref_str}: "
                    f"{best_seg.playbacks_at_start}->{best_seg.playbacks_at_end} playbacks, "
                    f"{best_seg.cta_clicks} CTA clicks"
                ),
                record_date=best_seg.reported_on.isoformat(),
            )
        )

    # 2. If no video segment rec and there is a rejected/failed-guardrail campaign ad, suggest copy/CTA test
    if not recs:
        for ev in evaluations:
            ad_id = ev.metrics.ad_id
            ad = bundle.ads.get(ad_id)
            if not ad or ad.ad_source != "campaign":
                continue
            if not ev.qualified and ev.metrics.secondary.meets_limit is False:
                key = (ad_id, "ad copy / CTA", ad.cta or "copy")
                if key in seen_rec_keys:
                    continue
                seen_rec_keys.add(key)
                recs.append(
                    {
                        "ad_variant_id": ad_id,
                        "element": "ad copy / CTA",
                        "reference": ad.cta or (ad.ad_copy[:60] if ad.ad_copy else ad_id),
                        "proposed_change": (
                            f"Revise {ad_id} creative/expectations to improve "
                            f"{ev.metrics.secondary.name} ({ev.metrics.secondary.value}% vs "
                            f"{ev.metrics.secondary.operator} {ev.metrics.secondary.limit}% limit)."
                        ),
                    }
                )
                break

    return recs, extra_refs

"""Methodological A/B test analyzer with confounder and sample-adequacy checks."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from adpulse.domain.models import ABTestArmRecord, DataStatus, EvidenceBundle
from adpulse.metrics.calculator import evaluate_secondary_operator


@dataclass(frozen=True)
class ABComparisonResult:
    comparison_id: str
    arms: tuple[str, ...]
    varied: tuple[str, ...]
    held_fixed: tuple[str, ...]
    confounded: bool
    evidence_strength: str
    finding: str

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "status": "analyzed",
            "comparison_id": self.comparison_id,
            "arms": list(self.arms),
            "varied": list(self.varied),
            "held_fixed": list(self.held_fixed),
            "confounded": self.confounded,
            "evidence_strength": self.evidence_strength,
            "finding": self.finding,
        }


def _two_proportion_z(n1: int, d1: int, n2: int, d2: int) -> float | None:
    if d1 <= 0 or d2 <= 0:
        return None
    p_pool = (n1 + n2) / (d1 + d2)
    denom = math.sqrt(p_pool * (1.0 - p_pool) * (1.0 / d1 + 1.0 / d2))
    if denom == 0:
        return 0.0
    return (n1 / d1 - n2 / d2) / denom


def analyze_ab_tests(bundle: EvidenceBundle) -> list[ABComparisonResult]:
    """Analyze all as-of-available A/B comparisons in EvidenceBundle."""
    if not bundle.ab_tests:
        return []

    req = bundle.request
    by_comp: dict[str, list[ABTestArmRecord]] = {}
    for rec in bundle.ab_tests:
        by_comp.setdefault(rec.comparison_id, []).append(rec)

    deliv_map = {d.delivery_id: d for d in bundle.deliveries}
    results: list[ABComparisonResult] = []

    for comp_id in sorted(by_comp.keys()):
        records = by_comp[comp_id]
        arms_map: dict[str, list[ABTestArmRecord]] = {}
        for r in records:
            arms_map.setdefault(r.arm_id, []).append(r)

        arm_ids = tuple(sorted(arms_map.keys()))
        if len(arm_ids) < 2:
            continue

        arm_summaries: list[str] = []
        arm_scopes: list[set[str]] = []
        any_pending = False
        min_sample = float("inf")
        sec_counts: list[tuple[int, int]] = []
        randomized = all(
            "random" in r.assignment_method.lower() or "split" in r.assignment_method.lower()
            for r in records
        )

        for aid in arm_ids:
            arm_recs = arms_map[aid]
            d_ids = [r.delivery_id for r in arm_recs]
            d_set = set(d_ids)
            deliveries = [deliv_map[did] for did in d_ids if did in deliv_map]
            arm_scopes.append({d.scope_id for d in deliveries})

            spend = round(sum(d.spend_usd for d in deliveries), 2)
            outs = [
                o
                for o in bundle.outcomes
                if o.delivery_id in d_set
                and o.event == req.success_event
                and o.stage == "outcome"
            ]
            if not outs or any(o.status != DataStatus.CONFIRMED or o.count is None for o in outs):
                any_pending = True
                out_str = "pending/unavailable outcomes"
                min_sample = 0
            else:
                tot_out = sum(int(o.count) for o in outs if o.count is not None)
                min_sample = min(min_sample, tot_out)
                if tot_out > 0:
                    cpo = round(spend / tot_out, 2)
                    out_str = f"{tot_out} outcomes on ${spend:g} spend (${cpo}/outcome)"
                else:
                    out_str = f"0 outcomes on ${spend:g} spend"

            secs = [
                s
                for s in bundle.secondary_reports
                if s.delivery_id in d_set and s.metric == req.secondary_metric
            ]
            if not secs or any(s.status != DataStatus.CONFIRMED or s.numerator is None or not s.denominator for s in secs):
                any_pending = True
                sec_str = f"{req.secondary_metric} pending/unavailable"
                min_sample = 0
            else:
                num = sum(int(s.numerator) for s in secs if s.numerator is not None)
                den = sum(int(s.denominator) for s in secs if s.denominator is not None)
                min_sample = min(min_sample, den)
                sec_counts.append((num, den))
                pct = round(100.0 * num / den, 2)
                passed = evaluate_secondary_operator(pct, req.secondary_operator, req.secondary_limit_pct)
                sec_str = (
                    f"{req.secondary_metric}={pct}% ({num}/{den}, "
                    f"{'passes' if passed else 'fails'} {req.secondary_operator} {req.secondary_limit_pct}%)"
                )

            arm_summaries.append(f"{aid} [{', '.join(d_ids)}]: {out_str}; {sec_str}")

        # Confounder check: non-randomized or mismatched scopes when not intended
        confounded = (not randomized) or (len({frozenset(s) for s in arm_scopes}) > 1)

        if any_pending or min_sample < 20:
            strength = "insufficient_or_pending"
        elif confounded:
            strength = "confounded_exploratory"
        elif len(sec_counts) >= 2:
            z = _two_proportion_z(
                sec_counts[0][0], sec_counts[0][1], sec_counts[1][0], sec_counts[1][1]
            )
            strength = "statistically_supported" if (z is not None and abs(z) >= 1.96) else "observed_difference"
        else:
            strength = "observed_difference"

        varied_desc = tuple(dict.fromkeys(r.changed_element[:160] for r in records if r.changed_element))
        fixed_desc = tuple(dict.fromkeys(r.held_fixed[:160] for r in records if r.held_fixed))

        finding = " | ".join(arm_summaries)
        if confounded:
            finding += " (Note: potential confounders across arm scopes or assignment; treat as exploratory.)"
        elif strength == "insufficient_or_pending":
            finding += " (Sample or settlement incomplete; inconclusive for causal claim.)"

        results.append(
            ABComparisonResult(
                comparison_id=comp_id,
                arms=arm_ids,
                varied=varied_desc[:2] if varied_desc else ("creative/delivery variant",),
                held_fixed=fixed_desc[:1] if fixed_desc else ("audience and placement",),
                confounded=confounded,
                evidence_strength=strength,
                finding=finding,
            )
        )

    return results

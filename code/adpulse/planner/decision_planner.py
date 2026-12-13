"""Objective-aware decision planner with deterministic validation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional, Sequence

from adpulse.constraints.validator import validate_plan
from adpulse.creative.creative_recommender import recommend_creatives
from adpulse.creative.inspector import VisualInspector
from adpulse.domain.models import EvidenceBundle, EvidenceRef
from adpulse.experiments.ab_analyzer import analyze_ab_tests
from adpulse.experiments.test_proposer import propose_followup_tests
from adpulse.llm.client import LLMClient
from adpulse.llm.security import build_delimited_prompt, validate_llm_output
from adpulse.optimizer.allocator import CandidateEvaluation, optimize_allocations


def _clean_num(val: float) -> int | float:
    rounded = round(val, 2)
    return int(rounded) if rounded == int(rounded) else rounded


@dataclass(frozen=True)
class DecisionPlan:
    case_id: str
    allocations: list[dict[str, Any]]
    unallocated_budget_usd: int | float
    decision_metrics: list[dict[str, Any]]
    creative_recommendations: list[dict[str, Any]]
    comparisons: list[dict[str, Any]]
    evidence_refs: list[dict[str, str]]
    rationale: str


class DecisionPlanner:
    """Produces validated DecisionPlan objects from an EvidenceBundle."""

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        dataset_dir: Optional[Path] = None,
        inspector: Optional[VisualInspector] = None,
    ) -> None:
        self._llm = llm_client if llm_client is not None else LLMClient(enable_llm=False)
        self._dataset_dir = dataset_dir
        self._inspector = inspector

    def plan(
        self,
        bundle: EvidenceBundle,
        creative_recommendations: Sequence[dict[str, Any]] | None = None,
        comparisons: Sequence[dict[str, Any]] | None = None,
        extra_evidence_refs: Sequence[EvidenceRef] = (),
    ) -> DecisionPlan:
        req = bundle.request
        opt = optimize_allocations(bundle)

        val_res = validate_plan(bundle, opt.allocations, opt.unallocated_budget_usd)
        if not val_res.valid:
            raise ValueError(
                f"Optimizer produced invalid plan for {req.case_id}: {val_res.violations}"
            )

        auto_extra_refs: list[EvidenceRef] = list(extra_evidence_refs)
        if creative_recommendations is None:
            if self._dataset_dir is not None:
                c_recs, c_refs = recommend_creatives(
                    bundle, opt.evaluations, self._dataset_dir, self._inspector
                )
                auto_extra_refs.extend(c_refs)
            else:
                c_recs = []
        else:
            c_recs = list(creative_recommendations)

        if comparisons is None:
            ab_results = analyze_ab_tests(bundle)
            comp_list: list[dict[str, Any]] = [r.to_json_dict() for r in ab_results]
            comp_list.extend(
                propose_followup_tests(
                    bundle, opt.evaluations, c_recs, opt.unallocated_budget_usd
                )
            )
        else:
            comp_list = list(comparisons)

        allocs_json = [
            {
                "ad_variant_id": a.ad_variant_id,
                "scope": {"scope_id": a.scope_id},
                "allocation_usd": _clean_num(a.allocation_usd),
            }
            for a in opt.allocations
        ]

        decision_metrics_json = [self._format_metric_entry(ev) for ev in opt.evaluations]

        # Build concise evidence_refs from relevant sources
        used_source_ids: set[str] = {req.case_id, bundle.brief.source_file}
        for ev in opt.evaluations:
            used_source_ids.update(ev.metrics.evidence_source_ids)
        for lim in bundle.ad_limits:
            used_source_ids.add(lim.limit_id)
        for comp_id in {c.get("comparison_id") for c in comp_list if c.get("comparison_id")}:
            used_source_ids.add(str(comp_id))

        refs_by_id: dict[str, str] = {}
        for ref in bundle.evidence_refs:
            if ref.source_id in used_source_ids and ref.source_id not in refs_by_id:
                refs_by_id[ref.source_id] = ref.detail
        for ref in auto_extra_refs:
            if ref.source_id not in refs_by_id:
                refs_by_id[ref.source_id] = ref.detail

        evidence_refs_json = [
            {"source_id": sid, "detail": detail} for sid, detail in refs_by_id.items()
        ]

        fallback_rationale = self._build_fallback_rationale(bundle, opt)
        rationale = self._maybe_refine_rationale(bundle, opt, fallback_rationale)

        return DecisionPlan(
            case_id=req.case_id,
            allocations=allocs_json,
            unallocated_budget_usd=_clean_num(opt.unallocated_budget_usd),
            decision_metrics=decision_metrics_json,
            creative_recommendations=c_recs,
            comparisons=comp_list,
            evidence_refs=evidence_refs_json,
            rationale=rationale,
        )

    @staticmethod
    def _format_metric_entry(ev: CandidateEvaluation) -> dict[str, Any]:
        m = ev.metrics
        return {
            "ad_variant_id": m.ad_id,
            "scope": {"scope_id": m.scope_id},
            "spend_usd": _clean_num(m.spend_usd),
            "qualifying_outcomes": m.qualifying_outcomes,
            "primary": {
                "name": m.primary.name,
                "value": m.primary.value,
                "unit": m.primary.unit,
                "status": m.primary.status.value,
            },
            "secondary": {
                "name": m.secondary.name,
                "value": m.secondary.value,
                "unit": m.secondary.unit,
                "status": m.secondary.status.value,
                "operator": m.secondary.operator,
                "limit": m.secondary.limit,
                "meets_limit": m.secondary.meets_limit,
            },
        }

    @staticmethod
    def _build_fallback_rationale(bundle: EvidenceBundle, opt) -> str:
        req = bundle.request
        parts: list[str] = []
        if opt.allocations:
            alloc_desc = ", ".join(
                f"{a.ad_variant_id} in {a.scope_id} (${_clean_num(a.allocation_usd)})"
                for a in opt.allocations
            )
            parts.append(
                f"Funded {alloc_desc} to optimize {req.objective} while keeping "
                f"{req.secondary_metric} {req.secondary_operator} {req.secondary_limit_pct}%."
            )
        else:
            parts.append(
                f"Allocated $0 of ${req.budget_usd:g} for {req.objective} ({req.secondary_metric} "
                f"{req.secondary_operator} {req.secondary_limit_pct}%)."
            )

        rejected = [e for e in opt.evaluations if not e.qualified]
        if rejected:
            rej_summary = "; ".join(
                f"{e.metrics.ad_id}@{e.metrics.scope_id}: {e.rejection_reasons[0]}"
                for e in rejected[:4]
            )
            parts.append(f"Excluded/unfunded: {rej_summary}.")

        parts.append(opt.unallocated_reason)
        return " ".join(parts)

    def _maybe_refine_rationale(self, bundle: EvidenceBundle, opt, fallback: str) -> str:
        if not self._llm.enable_llm:
            return fallback
        instruction = (
            f"Summarize this validated marketing budget decision in 2-3 concise sentences. "
            f"Do NOT change any numbers or invent claims.\n"
            f"Validated summary: {fallback}"
        )
        prompt = build_delimited_prompt(instruction, "request_question", bundle.request.question)
        raw = self._llm.generate_text(prompt, fallback)
        return validate_llm_output(raw, fallback)

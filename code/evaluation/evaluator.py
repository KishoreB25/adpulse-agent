"""Independent evaluator for AdPulse output.csv rows."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from adpulse.constraints.validator import AllocationItem, validate_plan
from adpulse.data.brief_loader import BriefRepository
from adpulse.data.csv_loader import load_requests
from adpulse.data.evidence_builder import EvidenceBundleBuilder
from adpulse.data.sqlite_repo import SQLiteRepository
from adpulse.domain.models import EvidenceBundle
from adpulse.metrics.calculator import compute_candidate_metrics
from adpulse.planner.serializer import OUTPUT_COLUMNS

JSON_COLS = (
    "allocations_json",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
)


@dataclass(frozen=True)
class CaseEvaluation:
    case_id: str
    campaign_id: str
    objective: str
    verdict: str  # "PASS" or "FAIL"
    evidence_ok: bool
    reasoning_ok: bool
    decision_ok: bool
    violations: tuple[str, ...]
    allocated_usd: float
    unallocated_usd: float


def evaluate_row(row: dict[str, str], bundle: EvidenceBundle) -> CaseEvaluation:
    """Independently evaluate one output.csv row against its EvidenceBundle."""
    req = bundle.request
    violations: list[str] = []
    evidence_ok = True
    reasoning_ok = True
    decision_ok = True

    # 1. JSON & schema checks
    parsed: dict[str, list[Any]] = {}
    for col in JSON_COLS:
        try:
            val = json.loads(row[col])
            if not isinstance(val, list):
                violations.append(f"{col}: expected JSON array")
                decision_ok = False
                parsed[col] = []
            else:
                parsed[col] = val
        except Exception as exc:
            violations.append(f"{col}: invalid JSON ({exc})")
            decision_ok = False
            parsed[col] = []

    try:
        unalloc = float(row["unallocated_budget_usd"])
    except Exception:
        violations.append("unallocated_budget_usd: not numeric")
        decision_ok = False
        unalloc = -1.0

    if not (row.get("rationale") or "").strip():
        violations.append("rationale: empty")
        reasoning_ok = False

    # 2. Evidence & as-of integrity
    for d in bundle.deliveries:
        if d.delivery_date > req.as_of:
            violations.append(f"AS_OF_LEAK: delivery {d.delivery_id} ({d.delivery_date} > {req.as_of})")
            evidence_ok = False
    for o in bundle.outcomes:
        if o.reported_on > req.as_of:
            violations.append(f"AS_OF_LEAK: outcome {o.report_id}")
            evidence_ok = False

    valid_source_ids = {ref.source_id for ref in bundle.evidence_refs}
    valid_source_ids.update(f"visual:{ad_id}" for ad_id in bundle.ads)
    valid_source_ids.update(v.segment_report_id for v in bundle.video_segments)
    valid_source_ids.update(t.comparison_id for t in bundle.ab_tests)

    refs = parsed["evidence_refs_json"]
    if not refs:
        violations.append("evidence_refs_json: empty")
        evidence_ok = False
    else:
        for ref in refs:
            sid = ref.get("source_id") if isinstance(ref, dict) else None
            if not sid or sid not in valid_source_ids:
                violations.append(f"UNRESOLVED_EVIDENCE_REF: {sid}")
                evidence_ok = False

    # 3. Reasoning: metric recomputation & comparison validity
    for dm in parsed["decision_metrics_json"]:
        if not isinstance(dm, dict):
            continue
        ad_id = dm.get("ad_variant_id")
        scope_id = (dm.get("scope") or {}).get("scope_id")
        if ad_id and scope_id:
            recomp = compute_candidate_metrics(bundle, scope_id, ad_id)
            p_obj = dm.get("primary") or {}
            p_reported = p_obj.get("value")
            p_unit = p_obj.get("unit")
            expected_unit = "USD" if req.objective in ("cost_per_outcome", "net_value") else "count"
            if p_unit != expected_unit:
                violations.append(
                    f"UNIT_MISMATCH: {ad_id}@{scope_id} unit={p_unit} != {expected_unit}"
                )
                reasoning_ok = False
            if recomp.primary.value != p_reported:
                violations.append(
                    f"METRIC_MISMATCH: {ad_id}@{scope_id} primary={p_reported} != {recomp.primary.value}"
                )
                reasoning_ok = False

    for comp in parsed["comparisons_json"]:
        if not isinstance(comp, dict):
            continue
        if comp.get("status") == "proposed":
            if not comp.get("varied") or not comp.get("held_fixed") or not comp.get("decision_rule"):
                violations.append("PROPOSED_TEST_INCOMPLETE")
                reasoning_ok = False

    # 4. Decision: independent plan validation
    alloc_items: list[AllocationItem] = []
    allocated_sum = 0.0
    for a in parsed["allocations_json"]:
        try:
            amt = float(a["allocation_usd"])
            allocated_sum += amt
            alloc_items.append(
                AllocationItem(
                    ad_variant_id=a["ad_variant_id"],
                    scope_id=a["scope"]["scope_id"],
                    allocation_usd=amt,
                )
            )
        except Exception as exc:
            violations.append(f"INVALID_ALLOCATION_ITEM: {exc}")
            decision_ok = False

    val_res = validate_plan(bundle, alloc_items, unalloc)
    if not val_res.valid:
        decision_ok = False
        violations.extend(f"{v.code}: {v.message}" for v in val_res.violations)

    verdict = "PASS" if (evidence_ok and reasoning_ok and decision_ok and not violations) else "FAIL"
    return CaseEvaluation(
        case_id=req.case_id,
        campaign_id=req.campaign_id,
        objective=req.objective,
        verdict=verdict,
        evidence_ok=evidence_ok,
        reasoning_ok=reasoning_ok,
        decision_ok=decision_ok,
        violations=tuple(violations),
        allocated_usd=round(allocated_sum, 2),
        unallocated_usd=round(unalloc, 2),
    )


def evaluate_csv_file(
    requests_csv: Path,
    output_csv: Path,
    dataset_dir: Path,
) -> list[CaseEvaluation]:
    """Evaluate all rows in output_csv against requests_csv."""
    reqs = load_requests(requests_csv)
    req_by_id = {r.case_id: r for r in reqs}

    with output_csv.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != OUTPUT_COLUMNS:
            raise ValueError(f"Header mismatch: {reader.fieldnames} != {OUTPUT_COLUMNS}")
        rows = list(reader)

    row_by_id = {r["case_id"]: r for r in rows}
    if len(rows) != len(reqs) or set(row_by_id.keys()) != set(req_by_id.keys()):
        raise ValueError(
            f"Case coverage mismatch: {len(rows)} rows vs {len(reqs)} requests"
        )

    builder = EvidenceBundleBuilder(
        SQLiteRepository(dataset_dir),
        BriefRepository(dataset_dir / "campaign_briefs"),
    )
    results: list[CaseEvaluation] = []
    for req in reqs:
        bundle = builder.build(req)
        results.append(evaluate_row(row_by_id[req.case_id], bundle))
    return results


def write_evaluation_markdown(results: list[CaseEvaluation], out_path: Path) -> None:
    """Write evaluation/evaluation.md with summary and one verdict per scored case_id."""
    passed = sum(1 for r in results if r.verdict == "PASS")
    failed = len(results) - passed
    lines = [
        "# AdPulse Evaluation Report",
        "",
        f"- **Total cases evaluated:** {len(results)}",
        f"- **Passed:** {passed}",
        f"- **Failed:** {failed}",
        "",
        "## Per-Case Verdicts",
        "",
        "| case_id | campaign_id | objective | verdict | evidence | reasoning | decision | allocated_usd | unallocated_usd | notes |",
        "| --- | --- | --- | --- | --- | --- | --- | ---: | ---: | --- |",
    ]
    for r in results:
        notes = "; ".join(r.violations) if r.violations else "All checks passed"
        lines.append(
            f"| {r.case_id} | {r.campaign_id} | {r.objective} | {r.verdict} | "
            f"{'PASS' if r.evidence_ok else 'FAIL'} | {'PASS' if r.reasoning_ok else 'FAIL'} | "
            f"{'PASS' if r.decision_ok else 'FAIL'} | {r.allocated_usd:g} | {r.unallocated_usd:g} | {notes} |"
        )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

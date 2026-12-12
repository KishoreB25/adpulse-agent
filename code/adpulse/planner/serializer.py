"""Exact output.csv serializer matching problem_statement.md and output_json.md."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Sequence

from adpulse.planner.decision_planner import DecisionPlan

OUTPUT_COLUMNS = [
    "case_id",
    "allocations_json",
    "unallocated_budget_usd",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
    "rationale",
]


def _compact_json(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def serialize_plans_to_csv(plans: Sequence[DecisionPlan], output_path: Path) -> None:
    """Write validated DecisionPlans to CSV with UTF-8 encoding and LF line endings."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(OUTPUT_COLUMNS)
        for p in plans:
            writer.writerow(
                [
                    p.case_id,
                    _compact_json(p.allocations),
                    p.unallocated_budget_usd,
                    _compact_json(p.decision_metrics),
                    _compact_json(p.creative_recommendations),
                    _compact_json(p.comparisons),
                    _compact_json(p.evidence_refs),
                    p.rationale,
                ]
            )

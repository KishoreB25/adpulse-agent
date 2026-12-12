"""CSV loader for marketing request files."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
from typing import Optional

from adpulse.domain.models import MarketingRequest


def _opt_float(raw: str) -> Optional[float]:
    val = (raw or "").strip()
    return float(val) if val != "" else None


def load_requests(csv_path: Path) -> list[MarketingRequest]:
    """Load marketing requests from CSV into typed MarketingRequest objects."""
    requests: list[MarketingRequest] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            requests.append(
                MarketingRequest(
                    case_id=row["case_id"].strip(),
                    campaign_id=row["campaign_id"].strip(),
                    question=row["question"].strip(),
                    as_of=date.fromisoformat(row["as_of"].strip()),
                    decision_deadline=date.fromisoformat(row["decision_deadline"].strip()),
                    budget_usd=float(row["budget_usd"].strip()),
                    objective=row["objective"].strip(),
                    success_event=row["success_event"].strip(),
                    outcome_value_usd=_opt_float(row.get("outcome_value_usd", "")),
                    incentive_cost_usd=_opt_float(row.get("incentive_cost_usd", "")),
                    secondary_metric=row["secondary_metric"].strip(),
                    secondary_operator=row["secondary_operator"].strip(),
                    secondary_limit_pct=float(row["secondary_limit_pct"].strip()),
                )
            )
    return requests

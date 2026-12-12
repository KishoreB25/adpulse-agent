"""Loader for markdown campaign briefs."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from adpulse.domain.models import CampaignBrief


class BriefRepository:
    """Indexes and retrieves campaign briefs from dataset/campaign_briefs/."""

    def __init__(self, briefs_dir: Path) -> None:
        self._briefs_dir = briefs_dir
        self._by_id: dict[str, CampaignBrief] = {}
        self._load_all()

    def _load_all(self) -> None:
        if not self._briefs_dir.exists():
            raise FileNotFoundError(f"Campaign briefs directory not found: {self._briefs_dir}")
        for path in sorted(self._briefs_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            lines = text.splitlines()
            title = lines[0].lstrip("# ").strip() if lines else path.stem
            m_cid = re.search(r"\*\*Campaign ID\*\*\s*`([^`]+)`", text)
            if not m_cid:
                continue
            cid = m_cid.group(1).strip()
            m_pm = re.search(r"\*\*Primary metric\*\*\s*(.+)", text)
            m_qo = re.search(r"\*\*Qualifying outcome\*\*\s*(.+)", text)
            m_bud = re.search(r"\*\*Total budget\*\*\s*USD\s*([0-9]+(?:\.[0-9]+)?)", text)
            self._by_id[cid] = CampaignBrief(
                campaign_id=cid,
                source_file=f"campaign_briefs/{path.name}",
                title=title,
                raw_text=text,
                primary_metric_text=m_pm.group(1).strip() if m_pm else None,
                qualifying_outcome_text=m_qo.group(1).strip() if m_qo else None,
                total_budget_usd=float(m_bud.group(1)) if m_bud else None,
            )

    def get_campaign_brief(self, campaign_id: str) -> CampaignBrief:
        if campaign_id not in self._by_id:
            raise KeyError(f"Unknown campaign_id: {campaign_id}")
        return self._by_id[campaign_id]

    def list_campaign_ids(self) -> list[str]:
        return sorted(self._by_id.keys())

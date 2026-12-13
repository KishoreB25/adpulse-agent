"""Selective, cached visual inspection interface (qualitative evidence only)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from adpulse.creative.media_loader import MediaAsset
from adpulse.llm.client import LLMClient
from adpulse.llm.security import build_delimited_prompt, validate_llm_output


@dataclass(frozen=True)
class VisualObservation:
    asset_id: str
    media_path: str
    content_hash: Optional[str]
    model: str
    prompt_version: str
    inspected_at: str
    summary: str
    segment_reference: Optional[str] = None
    is_qualitative: bool = True


class VisualInspector:
    """Caches visual observations by (content_hash, model, prompt_version)."""

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        cache_dir: Optional[Path] = None,
        prompt_version: str = "v1",
    ) -> None:
        self._llm = llm_client if llm_client is not None else LLMClient(enable_llm=False)
        self._cache_dir = cache_dir
        self._prompt_version = prompt_version
        self._mem_cache: dict[tuple[str, str, str], VisualObservation] = {}
        if self._cache_dir is not None:
            self._cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_key(self, asset: MediaAsset) -> tuple[str, str, str]:
        chash = asset.content_hash or f"missing:{asset.relative_path}"
        model_name = self._llm.model if self._llm.enable_llm else "metadata-fallback"
        return (chash, model_name, self._prompt_version)

    def _disk_path(self, key: tuple[str, str, str]) -> Optional[Path]:
        if self._cache_dir is None:
            return None
        safe_model = key[1].replace("/", "_").replace(":", "_")
        return self._cache_dir / f"{key[0][:16]}_{safe_model}_{key[2]}.json"

    def inspect_asset(
        self,
        asset: MediaAsset,
        question_context: str = "",
        segment_reference: Optional[str] = None,
    ) -> VisualObservation:
        """Inspect a resolved media asset selectively, returning a cached VisualObservation."""
        key = self._cache_key(asset)
        if key in self._mem_cache:
            return self._mem_cache[key]

        dpath = self._disk_path(key)
        if dpath is not None and dpath.exists():
            data = json.loads(dpath.read_text(encoding="utf-8"))
            obs = VisualObservation(**data)
            self._mem_cache[key] = obs
            return obs

        if not asset.exists or asset.media_type == "missing":
            summary = f"Asset {asset.relative_path} is missing on disk; no visual claim made."
        elif asset.media_type == "unsupported":
            summary = f"Asset {asset.relative_path} has unsupported format; no visual claim made."
        else:
            fallback = (
                f"Verified {asset.media_type} asset {asset.relative_path} "
                f"({asset.size_bytes} bytes) for {asset.ad_id}."
            )
            if self._llm.enable_llm:
                prompt = build_delimited_prompt(
                    f"Describe only clearly visible creative details in {asset.relative_path}. Keep it concise.",
                    "question_context",
                    question_context,
                )
                if asset.media_type == "image" and asset.size_bytes <= 4 * 1024 * 1024:
                    try:
                        img_bytes = asset.resolved_path.read_bytes()
                        ext = asset.resolved_path.suffix.lower()
                        mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
                        raw_summary = self._llm.generate_with_image(prompt, img_bytes, mime, fallback)
                    except OSError:
                        raw_summary = fallback
                else:
                    raw_summary = self._llm.generate_text(prompt, fallback)
                summary = validate_llm_output(raw_summary, fallback)
            else:
                summary = fallback

        obs = VisualObservation(
            asset_id=asset.ad_id,
            media_path=asset.relative_path,
            content_hash=asset.content_hash,
            model=key[1],
            prompt_version=self._prompt_version,
            inspected_at=datetime.now(timezone.utc).isoformat(),
            summary=summary,
            segment_reference=segment_reference,
            is_qualitative=True,
        )
        self._mem_cache[key] = obs
        if dpath is not None:
            dpath.write_text(json.dumps(asdict(obs), ensure_ascii=False), encoding="utf-8")
        return obs

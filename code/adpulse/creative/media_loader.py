"""Graceful media asset resolver with content hashing."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from adpulse.domain.models import AdCreative

SUPPORTED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
SUPPORTED_VIDEO_EXTS = {".mp4", ".mov", ".webm"}


@dataclass(frozen=True)
class MediaAsset:
    ad_id: str
    relative_path: str
    resolved_path: Path
    media_type: str  # "image", "video", "unsupported", "missing"
    exists: bool
    size_bytes: int
    content_hash: Optional[str]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_ad_media(dataset_dir: Path, ad: AdCreative) -> list[MediaAsset]:
    """Resolve all media_paths for an ad without crashing on missing or unsupported files."""
    assets: list[MediaAsset] = []
    for rel in ad.media_paths:
        full = (dataset_dir / rel).resolve()
        if not full.exists() or not full.is_file():
            assets.append(
                MediaAsset(
                    ad_id=ad.ad_id,
                    relative_path=rel,
                    resolved_path=full,
                    media_type="missing",
                    exists=False,
                    size_bytes=0,
                    content_hash=None,
                )
            )
            continue

        ext = full.suffix.lower()
        if ext in SUPPORTED_IMAGE_EXTS:
            mtype = "image"
        elif ext in SUPPORTED_VIDEO_EXTS:
            mtype = "video"
        else:
            mtype = "unsupported"

        try:
            size = full.stat().st_size
            digest = _sha256_file(full) if size > 0 else None
        except OSError:
            size = 0
            digest = None

        assets.append(
            MediaAsset(
                ad_id=ad.ad_id,
                relative_path=rel,
                resolved_path=full,
                media_type=mtype,
                exists=True,
                size_bytes=size,
                content_hash=digest,
            )
        )
    return assets

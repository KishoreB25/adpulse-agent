"""Runtime configuration for AdPulse."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    """Resolved non-secret paths and runtime settings."""

    repo_root: Path
    dataset_dir: Path
    log_level: str = "INFO"

    @classmethod
    def from_env(cls, dataset_dir: Path | str | None = None) -> "AppConfig":
        repo_root = Path(__file__).resolve().parents[2]
        if dataset_dir is not None:
            resolved_dataset = Path(dataset_dir).resolve()
        elif os.environ.get("ADPULSE_DATASET_DIR"):
            raw = Path(os.environ["ADPULSE_DATASET_DIR"])
            resolved_dataset = raw if raw.is_absolute() else (repo_root / "code" / raw).resolve()
        else:
            resolved_dataset = (repo_root / "dataset").resolve()
        return cls(
            repo_root=repo_root,
            dataset_dir=resolved_dataset,
            log_level=os.environ.get("ADPULSE_LOG_LEVEL", "INFO"),
        )

import sqlite3
from pathlib import Path

DATASET = Path(__file__).resolve().parents[2] / "dataset"


def test_all_media_paths_resolve_and_are_referenced():
    conn = sqlite3.connect(f"file:{DATASET / 'ads.sqlite'}?mode=ro", uri=True)
    try:
        rows = conn.execute("SELECT ad_id, media_path FROM ads").fetchall()
    finally:
        conn.close()

    referenced = set()
    for ad_id, media_path in rows:
        if not media_path or not media_path.strip():
            # Text-only ads have an empty media_path
            continue
        parts = [p.strip() for p in media_path.splitlines() if p.strip()]
        for part in parts:
            full = (DATASET / part).resolve()
            assert full.exists() and full.is_file(), f"Missing media for {ad_id}: {part}"
            referenced.add(full)

    on_disk = {p.resolve() for p in (DATASET / "media").rglob("*") if p.is_file()}
    assert len(on_disk) == 88
    assert referenced == on_disk

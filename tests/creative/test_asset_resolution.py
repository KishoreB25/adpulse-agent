from pathlib import Path

from adpulse.creative.media_loader import resolve_ad_media
from adpulse.domain.models import AdCreative

DATASET = Path(__file__).resolve().parents[2] / "dataset"


def test_asset_resolution_handles_valid_missing_and_unsupported(tmp_path: Path):
    ad = AdCreative(
        ad_id="ad_test",
        campaign_id="camp1",
        ad_copy="hello",
        cta="Buy",
        media_paths=("ok.jpg", "missing.jpg", "weird.xyz"),
        ad_source="campaign",
        brand="B",
    )
    (tmp_path / "ok.jpg").write_bytes(b"fakejpegdata")
    (tmp_path / "weird.xyz").write_bytes(b"unsupported")

    assets = resolve_ad_media(tmp_path, ad)
    assert [a.media_type for a in assets] == ["image", "missing", "unsupported"]
    assert assets[0].exists is True and assets[0].content_hash is not None
    assert assets[1].exists is False and assets[1].content_hash is None
    assert assets[2].exists is True

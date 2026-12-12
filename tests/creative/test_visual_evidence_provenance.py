from pathlib import Path

from adpulse.creative.inspector import VisualInspector
from adpulse.creative.media_loader import resolve_ad_media
from adpulse.domain.models import AdCreative


def test_visual_observation_has_asset_provenance_and_qualitative_flag(tmp_path: Path):
    (tmp_path / "img.jpg").write_bytes(b"imgbytes")
    ad = AdCreative("ad_1", "camp1", "copy", "cta", ("img.jpg",), "campaign", "Brand")
    asset = resolve_ad_media(tmp_path, ad)[0]

    inspector = VisualInspector(cache_dir=tmp_path / "cache")
    obs = inspector.inspect_asset(asset, question_context="test", segment_reference="00:03–00:04")
    assert obs.asset_id == "ad_1"
    assert obs.media_path == "img.jpg"
    assert obs.content_hash == asset.content_hash
    assert obs.segment_reference == "00:03–00:04"
    assert obs.is_qualitative is True

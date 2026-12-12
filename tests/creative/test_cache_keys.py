from pathlib import Path

from adpulse.creative.inspector import VisualInspector
from adpulse.creative.media_loader import resolve_ad_media
from adpulse.domain.models import AdCreative


def test_cache_invalidates_when_content_or_prompt_version_changes(tmp_path: Path):
    p = tmp_path / "vid.mp4"
    p.write_bytes(b"version1")
    ad = AdCreative("ad_1", "camp1", "copy", "cta", ("vid.mp4",), "campaign", "Brand")

    ins_v1 = VisualInspector(cache_dir=tmp_path / "cache", prompt_version="v1")
    obs1 = ins_v1.inspect_asset(resolve_ad_media(tmp_path, ad)[0])
    obs1_cached = ins_v1.inspect_asset(resolve_ad_media(tmp_path, ad)[0])
    assert obs1.inspected_at == obs1_cached.inspected_at

    # Prompt version change -> new inspection
    ins_v2 = VisualInspector(cache_dir=tmp_path / "cache", prompt_version="v2")
    obs2 = ins_v2.inspect_asset(resolve_ad_media(tmp_path, ad)[0])
    assert obs2.prompt_version == "v2"
    assert obs2.inspected_at != obs1.inspected_at or obs2.prompt_version != obs1.prompt_version

    # Content change -> new content hash
    p.write_bytes(b"version2-different")
    obs3 = ins_v1.inspect_asset(resolve_ad_media(tmp_path, ad)[0])
    assert obs3.content_hash != obs1.content_hash

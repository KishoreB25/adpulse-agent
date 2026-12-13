from pathlib import Path

from adpulse.creative.inspector import VisualInspector
from adpulse.creative.media_loader import resolve_ad_media
from adpulse.domain.models import AdCreative
from adpulse.llm.client import LLMClient


class _MockVisionLLM(LLMClient):
    def __init__(self) -> None:
        super().__init__(enable_llm=False)
        self.enable_llm = True
        self.model = "mock-vision"
        self.saw_bytes = False

    def generate_with_image(self, prompt: str, image_bytes: bytes, mime_type: str, fallback_text: str) -> str:
        self.saw_bytes = len(image_bytes) > 0 and mime_type == "image/jpeg"
        return "Shows product hero shot with bold CTA."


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


def test_visual_inspector_passes_image_bytes_to_vision_llm(tmp_path: Path):
    (tmp_path / "hero.jpg").write_bytes(b"\xff\xd8\xff\xe0fakejpeg")
    ad = AdCreative("ad_2", "camp1", "copy", "cta", ("hero.jpg",), "campaign", "Brand")
    asset = resolve_ad_media(tmp_path, ad)[0]

    mock_llm = _MockVisionLLM()
    inspector = VisualInspector(llm_client=mock_llm, cache_dir=tmp_path / "cache2")
    obs = inspector.inspect_asset(asset, question_context="hero check")
    assert mock_llm.saw_bytes is True
    assert "hero shot" in obs.summary

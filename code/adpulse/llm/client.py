"""LLM client with token/cost tracking and deterministic fallback."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, Optional

from adpulse.logging_utils import get_logger

logger = get_logger(__name__)

# Approximate per-1M-token USD pricing for reporting (Gemini 2.5 Flash defaults)
MODEL_PRICING_PER_1M = {
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.5-pro": (1.25, 10.00),
}


@dataclass
class ModelUsage:
    provider: str
    model: str
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0.0

    def record(self, input_toks: int, output_toks: int) -> None:
        self.calls += 1
        self.input_tokens += input_toks
        self.output_tokens += output_toks
        in_rate, out_rate = MODEL_PRICING_PER_1M.get(self.model, (0.15, 0.60))
        self.estimated_cost_usd += (input_toks / 1_000_000.0) * in_rate + (
            output_toks / 1_000_000.0
        ) * out_rate


@dataclass
class UsageTracker:
    by_model: Dict[str, ModelUsage] = field(default_factory=dict)

    def add(self, provider: str, model: str, input_toks: int, output_toks: int) -> None:
        key = f"{provider}:{model}"
        if key not in self.by_model:
            self.by_model[key] = ModelUsage(provider=provider, model=model)
        self.by_model[key].record(input_toks, output_toks)

    @property
    def total_calls(self) -> int:
        return sum(u.calls for u in self.by_model.values())

    @property
    def total_input_tokens(self) -> int:
        return sum(u.input_tokens for u in self.by_model.values())

    @property
    def total_output_tokens(self) -> int:
        return sum(u.output_tokens for u in self.by_model.values())

    @property
    def total_tokens(self) -> int:
        return self.total_input_tokens + self.total_output_tokens

    @property
    def total_cost_usd(self) -> float:
        return sum(u.estimated_cost_usd for u in self.by_model.values())


class LLMClient:
    """Narrow LLM interface for rationale synthesis and creative inspection."""

    def __init__(
        self,
        enable_llm: bool = False,
        model: Optional[str] = None,
        tracker: Optional[UsageTracker] = None,
    ) -> None:
        self.model = model or os.environ.get("ADPULSE_TEXT_MODEL", "gemini-2.5-flash")
        self.api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        self.enable_llm = enable_llm and bool(self.api_key)
        self.tracker = tracker if tracker is not None else UsageTracker()
        self._client = None

        if self.enable_llm:
            try:
                from google import genai  # type: ignore

                self._client = genai.Client(api_key=self.api_key)
            except Exception as exc:
                logger.warning("google-genai unavailable (%s); using deterministic fallback", exc)
                self.enable_llm = False

    def generate_text(self, prompt: str, fallback_text: str) -> str:
        """Call the configured LLM if enabled, otherwise return fallback_text."""
        if not self.enable_llm or self._client is None:
            return fallback_text
        try:
            resp = self._client.models.generate_content(
                model=self.model,
                contents=prompt,
            )
            usage = getattr(resp, "usage_metadata", None)
            in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
            out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
            self.tracker.add("google", self.model, in_tok, out_tok)
            text = (getattr(resp, "text", None) or "").strip()
            return text if text else fallback_text
        except Exception as exc:
            logger.warning("LLM call failed (%s); using fallback", exc)
            return fallback_text

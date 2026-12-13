"""LLM client with Groq & Gemini model fallback chains, token/cost tracking, and timeout."""

from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional

from adpulse.logging_utils import get_logger

logger = get_logger(__name__)

DEFAULT_GROQ_MODELS = (
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "qwen/qwen3.8-27b",
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
)
DEFAULT_GROQ_VISION_MODELS = (
    "meta-llama/llama-4-scout-17b-16e-instruct",
)
DEFAULT_GEMINI_MODELS = (
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
)

# Approximate per-1M-token USD pricing (input, output)
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.5-flash-lite": (0.10, 0.40),
    "gemini-2.0-flash": (0.10, 0.40),
    "gemini-2.5-pro": (1.25, 10.00),
    "llama-3.3-70b-versatile": (0.59, 0.79),
    "llama-3.1-8b-instant": (0.05, 0.08),
    "openai/gpt-oss-120b": (0.15, 0.60),
    "openai/gpt-oss-20b": (0.10, 0.30),
    "meta-llama/llama-4-scout-17b-16e-instruct": (0.11, 0.34),
}


def load_env_if_present(env_path: Optional[Path] = None) -> None:
    """Load environment variables from code/.env if present, overriding stale OS vars."""
    try:
        from dotenv import load_dotenv  # type: ignore

        target = env_path or (Path(__file__).resolve().parents[2] / ".env")
        if target.exists():
            load_dotenv(dotenv_path=target, override=True)
    except Exception:
        pass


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
        in_rate, out_rate = MODEL_PRICING_PER_1M.get(self.model, (0.20, 0.60))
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
    """Narrow LLM interface with Groq/Gemini model fallback chains, timeouts, and safe fallback."""

    def __init__(
        self,
        enable_llm: bool = False,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        tracker: Optional[UsageTracker] = None,
        timeout_sec: float = 15.0,
    ) -> None:
        load_env_if_present()
        self.tracker = tracker if tracker is not None else UsageTracker()
        self.timeout_sec = timeout_sec
        self.groq_key = os.environ.get("GROQ_API_KEY", "").strip().strip('"').strip("'")
        self.gemini_key = os.environ.get("GEMINI_API_KEY", "").strip().strip('"').strip("'")
        pref = (provider or os.environ.get("ADPULSE_LLM_PROVIDER", "auto")).strip().lower()

        self.routes: list[tuple[str, str]] = []
        if enable_llm:
            if pref in ("auto", "groq") and self.groq_key:
                first = model or os.environ.get("ADPULSE_GROQ_MODEL", "").strip()
                models = ([first] if first else []) + [m for m in DEFAULT_GROQ_MODELS if m != first]
                self.routes.extend(("groq", m) for m in models)
            if pref in ("auto", "gemini") and self.gemini_key:
                first = model or os.environ.get("ADPULSE_TEXT_MODEL", "").strip()
                models = ([first] if first else []) + [m for m in DEFAULT_GEMINI_MODELS if m != first]
                self.routes.extend(("gemini", m) for m in models)

        self.enable_llm = bool(self.routes)
        self.provider = self.routes[0][0] if self.routes else "none"
        self.model = self.routes[0][1] if self.routes else (model or "deterministic-fallback")
        self._dead_routes: set[tuple[str, str]] = set()

    def generate_text(self, prompt: str, fallback_text: str) -> str:
        """Try configured (provider, model) routes in order; return fallback_text if all fail."""
        if not self.enable_llm:
            return fallback_text

        for prov, mod in self.routes:
            if (prov, mod) in self._dead_routes:
                continue
            if prov == "groq":
                out, permanent_fail = self._call_groq(mod, prompt)
            elif prov == "gemini":
                out, permanent_fail = self._call_gemini(mod, prompt)
            else:
                out, permanent_fail = None, True
            if permanent_fail:
                self._dead_routes.add((prov, mod))
            if out:
                return out
        return fallback_text

    def generate_with_image(
        self,
        prompt: str,
        image_bytes: bytes,
        mime_type: str,
        fallback_text: str,
    ) -> str:
        """Inspect an image using vision-capable Groq or Gemini routes, else return fallback_text."""
        if not self.enable_llm or not image_bytes:
            return fallback_text

        b64 = base64.b64encode(image_bytes).decode("ascii")
        vision_routes: list[tuple[str, str]] = []
        if self.gemini_key:
            vision_routes.extend(("gemini", m) for m in DEFAULT_GEMINI_MODELS)
        if self.groq_key:
            vision_routes.extend(("groq", m) for m in DEFAULT_GROQ_VISION_MODELS)

        for prov, mod in vision_routes:
            if (prov, mod) in self._dead_routes:
                continue
            if prov == "gemini":
                out, permanent_fail = self._call_gemini(mod, prompt, image_b64=b64, mime_type=mime_type)
            else:
                out, permanent_fail = self._call_groq(mod, prompt, image_b64=b64, mime_type=mime_type)
            if permanent_fail:
                self._dead_routes.add((prov, mod))
            if out:
                return out
        return fallback_text

    def _call_groq(
        self,
        model: str,
        prompt: str,
        image_b64: Optional[str] = None,
        mime_type: str = "image/jpeg",
    ) -> tuple[Optional[str], bool]:
        if image_b64:
            content: object = [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_b64}"}},
            ]
        else:
            content = prompt
        payload = json.dumps(
            {
                "model": model,
                "messages": [{"role": "user", "content": content}],
                "temperature": 0.1,
                "max_tokens": 220,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.groq_key}",
                "Content-Type": "application/json",
                "User-Agent": "AdPulse-Agent/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            usage = data.get("usage", {})
            in_tok = int(usage.get("prompt_tokens", 0) or 0)
            out_tok = int(usage.get("completion_tokens", 0) or 0)
            self.tracker.add("groq", model, in_tok, out_tok)
            choices = data.get("choices", [])
            if choices:
                text = (choices[0].get("message", {}).get("content") or "").strip()
                if text:
                    return text, False
        except urllib.error.HTTPError as exc:
            logger.warning("Groq model %s failed (HTTP %s); trying next route", model, exc.code)
            return None, exc.code in (401, 403, 404)
        except Exception as exc:
            logger.warning("Groq model %s failed (%s); trying next route", model, exc)
        return None, False

    def _call_gemini(
        self,
        model: str,
        prompt: str,
        image_b64: Optional[str] = None,
        mime_type: str = "image/jpeg",
    ) -> tuple[Optional[str], bool]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={self.gemini_key}"
        )
        parts_payload: list[dict[str, object]] = [{"text": prompt}]
        if image_b64:
            parts_payload.append({"inlineData": {"mimeType": mime_type, "data": image_b64}})
        payload = json.dumps(
            {
                "contents": [{"parts": parts_payload}],
                "generationConfig": {"temperature": 0.1, "maxOutputTokens": 220},
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "AdPulse-Agent/1.0"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            usage = data.get("usageMetadata", {})
            in_tok = int(usage.get("promptTokenCount", 0) or 0)
            out_tok = int(usage.get("candidatesTokenCount", 0) or 0)
            self.tracker.add("google", model, in_tok, out_tok)
            cands = data.get("candidates", [])
            if cands:
                parts = cands[0].get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts).strip()
                if text:
                    return text, False
        except urllib.error.HTTPError as exc:
            logger.warning("Gemini model %s failed (HTTP %s); trying next route", model, exc.code)
            return None, exc.code in (400, 401, 403, 404)
        except Exception as exc:
            logger.warning("Gemini model %s failed (%s); trying next route", model, exc)
        return None, False

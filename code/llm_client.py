"""Unified LLM client with support for Google Gemini and Groq fallback."""
import os
import base64
from code.config import LLM_PROVIDER, VISION_MODEL, TEXT_MODEL


class LLMClient:
    def __init__(self):
        self.provider = LLM_PROVIDER
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_calls = 0
        self.google_client = None
        self.groq_client = None
        
        # Init Google
        if os.getenv("GOOGLE_API_KEY"):
            from google import genai
            self.google_client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
            
        # Init Groq
        if os.getenv("GROQ_API_KEY"):
            from groq import Groq
            self.groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    def _track_tokens(self, input_tokens: int, output_tokens: int):
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.total_calls += 1

    def vision_extract(self, image_path: str, prompt: str) -> str:
        # Try Google first
        if self.google_client:
            try:
                from google.genai import types
                with open(image_path, "rb") as f:
                    image_data = f.read()

                response = self.google_client.models.generate_content(
                    model=VISION_MODEL,
                    contents=[
                        types.Content(
                            role="user",
                            parts=[
                                types.Part.from_bytes(data=image_data, mime_type="image/png"),
                                types.Part.from_text(text=prompt),
                            ],
                        )
                    ],
                )
                if hasattr(response, "usage_metadata") and response.usage_metadata:
                    self._track_tokens(
                        response.usage_metadata.prompt_token_count or 0,
                        response.usage_metadata.candidates_token_count or 0,
                    )
                return response.text
            except Exception as e:
                print(f"    [Google API Error] {e} - Falling back to Groq...")

        # Fallback to Groq
        if self.groq_client:
            with open(image_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")
            
            response = self.groq_client.chat.completions.create(
                model=os.getenv("GROQ_VISION_MODEL", "llama-3.2-90b-vision-preview"),
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                    ],
                }],
                max_tokens=500,
            )
            if response.usage:
                self._track_tokens(response.usage.prompt_tokens, response.usage.completion_tokens)
            return response.choices[0].message.content
            
        raise Exception("No available LLM provider for vision extraction.")


    def text_generate(self, prompt: str, system: str = "") -> str:
        import time
        if self.google_client:
            retries = 10
            for attempt in range(retries):
                try:
                    from google.genai import types
                    config = types.GenerateContentConfig(
                        system_instruction=system if system else None,
                    )
                    response = self.google_client.models.generate_content(
                        model=TEXT_MODEL,
                        contents=prompt,
                        config=config,
                    )
                    if hasattr(response, "usage_metadata") and response.usage_metadata:
                        self._track_tokens(
                            response.usage_metadata.prompt_token_count or 0,
                            response.usage_metadata.candidates_token_count or 0,
                        )
                    time.sleep(4.5)
                    return response.text
                except Exception as e:
                    err_str = str(e)
                    if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                        delay = 15.0
                        match = __import__('re').search(r'retry in ([0-9.]+)s', err_str)
                        if match:
                            delay = float(match.group(1)) + 1
                        print(f"    [Google Rate Limit] Sleeping {delay:.1f}s... (Attempt {attempt+1}/{retries})")
                        time.sleep(delay)
                    else:
                        print(f"    [Google API Error] {e} - Falling back to Groq...")
                        break
        raise Exception("No available LLM provider for text generation.")
    def get_usage_report(self) -> dict:
        return {
            "provider": self.provider,
            "vision_model": VISION_MODEL,
            "text_model": TEXT_MODEL,
            "total_calls": self.total_calls,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_tokens": self.total_input_tokens + self.total_output_tokens,
        }

# Phase 2: Image Amount Extraction (Vision AI)

## Objective
Use a Vision AI model to extract the financial amount from each of the **16 PNG images** that correspond to events with blank `amount` fields in `financial_events.csv`. Cache results to `code/cache/image_amounts.json`.

---

## What We Build in This Phase

1. **`code/llm_client.py`** — Unified LLM client (supports Google Gemini / OpenAI / Anthropic)
2. **`code/image_extractor.py`** — Vision AI pipeline to process 16 images
3. **`code/cache/image_amounts.json`** — Cached extraction results

---

## Context: The 16 Images

These events have blank amounts in `financial_events.csv`:

| event_id | user_id | image_id | description | type |
|---|---|---|---|---|
| event_253 | user_03 | image_01 | August 2019 net salary | **Payslip** (IDR 4,365,000 net pay) |
| event_1442 | user_16 | image_02 | Outstanding rent balance | **Rent receipt** (INR balance due) |
| event_1545 | user_17 | image_03 | Bulk groceries and pantry purchase | **Invoice** |
| event_1700 | user_19 | image_04 | Delivered grocery order | **Order receipt** |
| event_1786 | user_20 | image_05 | Outstanding telecom bill | **Bill** |
| event_3051 | user_33 | image_06 | Grocery tax invoice | **Tax invoice** (INR 1,995) |
| event_3231 | user_35 | image_07 | Restaurant tax invoice | **Invoice** |
| event_4535 | user_48 | image_08 | Property maintenance invoice | **Invoice** |
| event_5170 | user_55 | image_09 | Water bill due | **Utility bill** |
| event_6033 | user_64 | image_10 | Large grocery tax invoice | **Invoice** |
| event_6859 | user_73 | image_11 | Hospital bill payable | **Medical bill** |
| event_7307 | user_78 | image_12 | Taxi fare | **Receipt** |
| event_7941 | user_84 | image_13 | Tote bag order | **Order receipt** (INR 2,298) |
| event_9421 | user_101 | image_14 | Pharmacy purchase | **Receipt** |
| event_9806 | user_105 | image_15 | Airline ticket purchase | **Booking receipt** |
| event_10521 | user_113 | image_16 | EV charging wallet payment | **Receipt** |

---

## Agent Instructions

### Step 2.1: Create `code/llm_client.py`

```python
"""Unified LLM client with support for Google Gemini, OpenAI, and Anthropic."""
import os
import json
import base64
from pathlib import Path
from code.config import LLM_PROVIDER, VISION_MODEL, TEXT_MODEL


class LLMClient:
    """Wrapper for LLM API calls with token tracking."""

    def __init__(self):
        self.provider = LLM_PROVIDER
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_calls = 0
        self._init_client()

    def _init_client(self):
        if self.provider == "google":
            from google import genai
            self.client = genai.Client(
                api_key=os.getenv("GOOGLE_API_KEY")
            )
        elif self.provider == "openai":
            from openai import OpenAI
            self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        elif self.provider == "anthropic":
            import anthropic
            self.client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        else:
            raise ValueError(f"Unknown LLM provider: {self.provider}")

    def _track_tokens(self, input_tokens: int, output_tokens: int):
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.total_calls += 1

    def vision_extract(self, image_path: str, prompt: str) -> str:
        """Send an image + prompt to the vision model and return text response."""
        if self.provider == "google":
            from google.genai import types
            with open(image_path, "rb") as f:
                image_data = f.read()

            response = self.client.models.generate_content(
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
            # Track tokens
            if hasattr(response, "usage_metadata") and response.usage_metadata:
                self._track_tokens(
                    response.usage_metadata.prompt_token_count or 0,
                    response.usage_metadata.candidates_token_count or 0,
                )
            return response.text

        elif self.provider == "openai":
            with open(image_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")
            response = self.client.chat.completions.create(
                model=VISION_MODEL,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                        {"type": "text", "text": prompt},
                    ],
                }],
                max_tokens=500,
            )
            if response.usage:
                self._track_tokens(response.usage.prompt_tokens, response.usage.completion_tokens)
            return response.choices[0].message.content

        elif self.provider == "anthropic":
            with open(image_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")
            response = self.client.messages.create(
                model=VISION_MODEL,
                max_tokens=500,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}},
                        {"type": "text", "text": prompt},
                    ],
                }],
            )
            self._track_tokens(response.usage.input_tokens, response.usage.output_tokens)
            return response.content[0].text

    def text_generate(self, prompt: str, system: str = "") -> str:
        """Send a text prompt and return response."""
        if self.provider == "google":
            from google.genai import types
            config = types.GenerateContentConfig(
                system_instruction=system if system else None,
            )
            response = self.client.models.generate_content(
                model=TEXT_MODEL,
                contents=prompt,
                config=config,
            )
            if hasattr(response, "usage_metadata") and response.usage_metadata:
                self._track_tokens(
                    response.usage_metadata.prompt_token_count or 0,
                    response.usage_metadata.candidates_token_count or 0,
                )
            return response.text

        elif self.provider == "openai":
            msgs = []
            if system:
                msgs.append({"role": "system", "content": system})
            msgs.append({"role": "user", "content": prompt})
            response = self.client.chat.completions.create(
                model=TEXT_MODEL,
                messages=msgs,
                max_tokens=1000,
            )
            if response.usage:
                self._track_tokens(response.usage.prompt_tokens, response.usage.completion_tokens)
            return response.choices[0].message.content

        elif self.provider == "anthropic":
            response = self.client.messages.create(
                model=TEXT_MODEL,
                max_tokens=1000,
                system=system if system else "",
                messages=[{"role": "user", "content": prompt}],
            )
            self._track_tokens(response.usage.input_tokens, response.usage.output_tokens)
            return response.content[0].text

    def get_usage_report(self) -> dict:
        """Return usage statistics."""
        return {
            "provider": self.provider,
            "vision_model": VISION_MODEL,
            "text_model": TEXT_MODEL,
            "total_calls": self.total_calls,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_tokens": self.total_input_tokens + self.total_output_tokens,
        }
```

### Step 2.2: Create `code/image_extractor.py`

```python
"""Extract financial amounts from images using Vision AI."""
import json
import re
from pathlib import Path
from code.config import MEDIA_DIR, CACHE_DIR
from code.data_loader import load_images, load_events
from code.llm_client import LLMClient

CACHE_FILE = CACHE_DIR / "image_amounts.json"

EXTRACTION_PROMPT = """You are a financial document analyst. Extract the TOTAL AMOUNT that the user paid or received from this document.

Rules:
1. Look for the final/total/net amount — not subtotals or line items.
2. For payslips: extract the NET PAY (take-home amount after deductions).
3. For invoices/bills: extract the TOTAL AMOUNT DUE or TOTAL PAID.
4. For receipts: extract the TOTAL PAID amount.
5. For rent receipts: extract the BALANCE DUE if present, otherwise the TOTAL AMOUNT.
6. Return ONLY the numeric amount as a plain number (no currency symbols, no commas, no text).
7. Use decimal point (.) not comma for decimal separator.
8. If multiple amounts are shown, pick the one that represents the actual cash flow.

Examples of valid responses:
4365000
1995.00
2298
100000

What is the total amount in this document? Return ONLY the number."""


def extract_image_amounts(llm_client: LLMClient) -> dict[str, float]:
    """
    Extract amounts from all 16 images.
    Returns: {event_id: amount} mapping.
    Uses cache if available.
    """
    # Check cache first
    if CACHE_FILE.exists():
        print("  Using cached image amounts")
        with open(CACHE_FILE, "r") as f:
            return json.load(f)

    image_refs = load_images()
    results = {}

    for img_ref in image_refs:
        image_path = MEDIA_DIR / f"{img_ref.image_id}.png"
        if not image_path.exists():
            print(f"  WARNING: Image not found: {image_path}")
            continue

        print(f"  Extracting amount from {img_ref.image_id} (event={img_ref.related_event_id})...")
        try:
            response = llm_client.vision_extract(str(image_path), EXTRACTION_PROMPT)
            # Parse the numeric response
            amount = _parse_amount(response)
            if amount is not None:
                results[img_ref.related_event_id] = amount
                print(f"    → {amount}")
            else:
                print(f"    WARNING: Could not parse amount from response: {response}")
        except Exception as e:
            print(f"    ERROR: {e}")

    # Cache results
    with open(CACHE_FILE, "w") as f:
        json.dump(results, f, indent=2)
    print(f"  Cached {len(results)} image amounts to {CACHE_FILE}")

    return results


def _parse_amount(response: str) -> float | None:
    """Parse a numeric amount from LLM response text."""
    if not response:
        return None
    # Clean the response - extract first number
    text = response.strip()
    # Remove currency symbols, commas, spaces
    text = re.sub(r'[₹$€£R]', '', text)
    text = text.replace(',', '').replace(' ', '')
    # Find the first valid number
    match = re.search(r'(\d+\.?\d*)', text)
    if match:
        return float(match.group(1))
    return None
```

### Step 2.3: Integrate into `main.py`

Add to the Phase 2 section of `main.py`:

```python
    # Phase 2: Extract image amounts (cached)
    print("\n[Phase 2] Extracting image amounts...")
    from code.llm_client import LLMClient
    from code.image_extractor import extract_image_amounts

    llm_client = LLMClient()
    image_amounts = extract_image_amounts(llm_client)
    print(f"  Extracted {len(image_amounts)} image amounts")

    # Fill blank amounts in events
    filled_count = 0
    for event in events:
        if event.amount is None and event.event_id in image_amounts:
            event.amount = image_amounts[event.event_id]
            filled_count += 1
    print(f"  Filled {filled_count} blank event amounts from images")
```

---

## Verification Checklist

After completing Phase 2, verify:

- [ ] `code/cache/image_amounts.json` exists with 16 entries
- [ ] Each entry maps an event_id to a numeric amount
- [ ] Cross-check a few against the images visually:
  - `image_01.png` (payslip) → `event_253` should be ~4365000 (IDR)
  - `image_06.png` (grocery invoice) → `event_3051` should be ~1995 (INR)
  - `image_13.png` (tote bag order) → `event_7941` should be ~2298 (INR)
- [ ] No events still have `amount=None` after filling

```bash
# Verify cache
python -c "import json; d=json.load(open('code/cache/image_amounts.json')); print(f'{len(d)} amounts extracted'); [print(f'  {k}: {v}') for k,v in d.items()]"
```

---

## Token Cost Estimate

| Item | Count | Est. Input Tokens | Est. Output Tokens | Est. Cost |
|---|---|---|---|---|
| Vision calls | 16 | ~1,600/call (image) | ~20/call | ~$0.05 (Gemini Flash) |
| **Total Phase 2** | 16 | ~25,600 | ~320 | **~$0.05** |

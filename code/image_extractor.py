"""Extract financial amounts from images using Vision AI."""
import json
import re
from pathlib import Path
from code.config import MEDIA_DIR, CACHE_DIR
from code.data_loader import load_images
from code.llm_client import LLMClient

CACHE_FILE = CACHE_DIR / "image_amounts.json"

EXTRACTION_PROMPT = """You are a financial document analyst. Extract the TOTAL AMOUNT that the user paid or received from this document.

Rules:
1. Look for the final/total/net amount - not subtotals or line items.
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
            amount = _parse_amount(response)
            if amount is not None:
                results[img_ref.related_event_id] = amount
                print(f"    -> {amount}")
            else:
                print(f"    WARNING: Could not parse amount from response: {response}")
        except Exception as e:
            print(f"    ERROR: {e}")

    with open(CACHE_FILE, "w") as f:
        json.dump(results, f, indent=2)
    print(f"  Cached {len(results)} image amounts to {CACHE_FILE}")

    return results

def _parse_amount(response: str) -> float | None:
    if not response:
        return None
    text = response.strip()
    text = re.sub(r'[₹$€£R]', '', text)
    text = text.replace(',', '').replace(' ', '')
    match = re.search(r'(\d+\.?\d*)', text)
    if match:
        return float(match.group(1))
    return None

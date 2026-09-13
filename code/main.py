"""
Buy or Wait? AI-powered financial decision agent.
Entry point: python code/main.py
"""
import sys
import time
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from code.config import OUTPUT_FILE, CACHE_DIR
from code.data_loader import (
    load_requests, load_profiles, load_events, load_exchange_rates,
    load_payment_options, load_messages, load_images, load_sample_requests,
)
from code.models import OutputRow

def main():
    start_time = time.time()
    print("=" * 60)
    print("Buy or Wait? - Financial Decision Agent")
    print("=" * 60)

    # Phase 1: Load all data
    print("\n[Phase 1] Loading data...")
    requests = load_requests()
    profiles = load_profiles()
    events = load_events()
    exchange_rates = load_exchange_rates()
    payment_options = load_payment_options()
    messages = load_messages()
    images = load_images()
    samples = load_sample_requests()

    print(f"  Loaded {len(requests)} requests, {len(profiles)} profiles, "
          f"{len(events)} events, {len(exchange_rates)} rates, "
          f"{len(payment_options)} payment options, {len(messages)} messages, "
          f"{len(images)} images")

    # Phase 2: Extract image amounts (cached)
    print("\n[Phase 2] Extracting image amounts...")
    from code.llm_client import LLMClient
    from code.image_extractor import extract_image_amounts

    llm_client = LLMClient()
    image_amounts = extract_image_amounts(llm_client)

    filled_count = 0
    for event in events:
        if event.amount is None and event.event_id in image_amounts:
            event.amount = image_amounts[event.event_id]
            filled_count += 1
    print(f"  Filled {filled_count} blank event amounts from images")

    # Phase 3: Parse message effects (cached)
    print("\n[Phase 3] Parsing message effects...")
    from code.message_parser import parse_all_messages

    message_effects = parse_all_messages(llm_client)
    total_effects = sum(len(v) for v in message_effects.values())
    relevant = sum(
        1 for effects in message_effects.values()
        for e in effects
        if e["effect_type"] != "no_relevant_effect"
    )
    print(f"  Parsed {total_effects} effects for {len(message_effects)} users ({relevant} relevant)")

    # Phase 4-8 placeholders
    print("\n[Phase 4-8] Not implemented yet in this phase")

    elapsed = time.time() - start_time
    print(f"\nDone in {elapsed:.1f}s")

if __name__ == "__main__":
    main()

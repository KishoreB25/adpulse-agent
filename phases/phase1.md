# Phase 1: Project Setup & Data Ingestion

## Objective
Set up the complete project infrastructure — environment, dependencies, `.gitignore`, `.env`, data loaders, and Python data models. By the end of this phase, every CSV file is loadable into typed Python objects and ready for processing.

---

## What We Build in This Phase

1. **`.gitignore`** — Exclude secrets, caches, outputs, logs
2. **`.env`** and `.env.example` — API key configuration
3. **`requirements.txt`** — All Python dependencies
4. **`code/models.py`** — Typed dataclasses for all entities
5. **`code/data_loader.py`** — CSV → Python object loaders for all 9 data files
6. **`code/config.py`** — Configuration constants and paths
7. **`code/main.py`** — Entry point skeleton that orchestrates all phases

---

## Agent Instructions

### Step 1.1: Create `.gitignore`

Create this file at the repo root:

```gitignore
# Secrets
.env
*.key

# Python
__pycache__/
*.pyc
*.pyo
.venv/
venv/
env/

# IDE
.vscode/
.idea/
*.swp
*.swo

# Log (per AGENTS.md)
log.txt

# Cached LLM outputs
code/cache/

# Output (generated, not source)
output.csv

# Submission artifacts
code.zip

# OS
.DS_Store
Thumbs.db
```

### Step 1.2: Create `.env.example` and `.env`

`.env.example` (committed to repo):
```env
# LLM API Key — used for image extraction (Phase 2) and message parsing (Phase 3)
# Supports: OpenAI, Google Gemini, or Anthropic
LLM_PROVIDER=google           # google | openai | anthropic
GOOGLE_API_KEY=your-key-here
# OPENAI_API_KEY=your-key-here
# ANTHROPIC_API_KEY=your-key-here

# Model names
VISION_MODEL=gemini-2.5-flash  # For image amount extraction
TEXT_MODEL=gemini-2.5-flash    # For message effect parsing
```

`.env` (NOT committed — in `.gitignore`):
```env
LLM_PROVIDER=google
GOOGLE_API_KEY=<actual-key>
VISION_MODEL=gemini-2.5-flash
TEXT_MODEL=gemini-2.5-flash
```

### Step 1.3: Create `requirements.txt`

```txt
python-dotenv>=1.0.0
google-genai>=1.0.0
Pillow>=10.0.0
```

> [!NOTE]
> We keep dependencies minimal. `google-genai` is for Gemini API calls. `Pillow` is for image loading. Add `openai` or `anthropic` only if the user picks those providers.

### Step 1.4: Create `code/config.py`

```python
"""Configuration constants and path resolution."""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from repo root
REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(REPO_ROOT / ".env")

# Paths
DATASET_DIR = REPO_ROOT / "dataset"
MEDIA_DIR = DATASET_DIR / "media" / "images"
CACHE_DIR = Path(__file__).resolve().parent / "cache"
OUTPUT_FILE = REPO_ROOT / "output.csv"

# Data files
REQUESTS_CSV = DATASET_DIR / "requests.csv"
SAMPLE_REQUESTS_CSV = DATASET_DIR / "sample_requests.csv"
FINANCIAL_PROFILES_CSV = DATASET_DIR / "financial_profiles.csv"
FINANCIAL_EVENTS_CSV = DATASET_DIR / "financial_events.csv"
EXCHANGE_RATES_CSV = DATASET_DIR / "exchange_rates.csv"
PAYMENT_OPTIONS_CSV = DATASET_DIR / "request_payment_options.csv"
MESSAGES_CSV = DATASET_DIR / "messages.csv"
IMAGES_CSV = DATASET_DIR / "images.csv"

# LLM config
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "google")
VISION_MODEL = os.getenv("VISION_MODEL", "gemini-2.5-flash")
TEXT_MODEL = os.getenv("TEXT_MODEL", "gemini-2.5-flash")

# Ensure cache dir exists
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Valid output values
VALID_STATUSES = {"affordable_now", "affordable_with_plan", "affordable_later", "not_affordable"}
VALID_METHODS = {"full_payment", "partial_payment", "installments", "wait", "not_recommended"}
```

### Step 1.5: Create `code/models.py`

```python
"""Data models for all entities."""
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional
from decimal import Decimal


@dataclass
class Request:
    request_id: str
    user_id: str
    request_date: date
    request_type: str
    requested_amount: float
    desired_completion_date: date
    allows_partial_payment: bool
    request_text: str


@dataclass
class FinancialProfile:
    user_id: str
    home_currency: str
    current_available_balance: float
    minimum_balance_to_keep: float
    financial_priorities: list[str]
    expense_categories_to_protect: list[str]
    expense_categories_user_is_willing_to_reduce: list[str]
    expense_categories_user_is_willing_to_stop: list[str]
    payment_methods_user_will_consider: list[str]
    max_installment_months: Optional[int]


@dataclass
class FinancialEvent:
    event_id: str
    user_id: str
    event_type: str
    description: str
    category: str
    direction: str  # "debit" or "credit"
    amount: Optional[float]  # None when blank (needs image extraction)
    currency: str
    event_date: date
    settlement_date: date
    status: str  # settled, pending, scheduled, unrealized, failed, cancelled
    linked_event_id: Optional[str]
    flexibility: str  # fixed, flexible, reducible, stoppable, reducible_or_stoppable
    minimum_allowed_amount: Optional[float]


@dataclass
class ExchangeRate:
    rate_date: date
    from_currency: str
    to_currency: str
    rate: float


@dataclass
class PaymentOption:
    payment_option_id: str
    request_id: str
    payment_method: str  # "full_payment" or "installments"
    payment_amount: float
    number_of_payments: int
    first_payment_date: Optional[date]
    payment_frequency_days: Optional[int]
    financing_fee: float
    total_payable_amount: float


@dataclass
class Message:
    message_id: str
    user_id: str
    request_id: Optional[str]
    related_event_id: Optional[str]
    sent_at: datetime
    source_type: str
    message_text: str


@dataclass
class ImageRef:
    image_id: str
    user_id: str
    request_id: Optional[str]
    related_event_id: Optional[str]


@dataclass
class OutputRow:
    """One row of the final output.csv."""
    request_id: str
    amount_safe_to_pay: float
    affordability_status: str
    recommended_payment_method: str
    payment_plan: str  # "YYYY-MM-DD:amount|..." or "none"
    earliest_date_for_full_payment: str  # "YYYY-MM-DD" or ""
    spending_changes_needed: str  # "stop:event_id|reduce_to:event_id:amount" or "none"
    decision_explanation: str


@dataclass
class MessageEffect:
    """Structured effect extracted from a message by the LLM."""
    message_id: str
    user_id: str
    effect_type: str  # salary_change, salary_delay, contract_end, bonus_pending, etc.
    details: dict = field(default_factory=dict)
    # details varies by type:
    # salary_change: {new_amount, effective_date, currency}
    # salary_delay: {new_date, event_id}
    # contract_end: {end_date}
    # bonus_pending: {amount, status}  (status=unconfirmed → ignore)
    # refund_pending: {amount, status}
    # cancellation: {event_id}
    # rent_increase: {percentage, effective_date}
    # internal_transfer: {event_ids}
    # new_deduction: {category, amount, start_date}
```

### Step 1.6: Create `code/data_loader.py`

```python
"""Load all CSV files into typed Python objects."""
import csv
from datetime import date, datetime
from typing import Optional
from code.config import (
    REQUESTS_CSV, SAMPLE_REQUESTS_CSV, FINANCIAL_PROFILES_CSV,
    FINANCIAL_EVENTS_CSV, EXCHANGE_RATES_CSV, PAYMENT_OPTIONS_CSV,
    MESSAGES_CSV, IMAGES_CSV,
)
from code.models import (
    Request, FinancialProfile, FinancialEvent, ExchangeRate,
    PaymentOption, Message, ImageRef,
)


def _parse_date(s: str) -> Optional[date]:
    """Parse YYYY-MM-DD date string."""
    if not s or not s.strip():
        return None
    return date.fromisoformat(s.strip())


def _parse_float(s: str) -> Optional[float]:
    """Parse float, returning None for blank."""
    if not s or not s.strip():
        return None
    return float(s.strip())


def _parse_int(s: str) -> Optional[int]:
    """Parse int, returning None for blank."""
    if not s or not s.strip():
        return None
    return int(float(s.strip()))


def _parse_bool(s: str) -> bool:
    return s.strip().lower() == "true"


def _parse_pipe_list(s: str) -> list[str]:
    """Parse pipe-delimited list, returning empty list for blank."""
    if not s or not s.strip():
        return []
    return [x.strip() for x in s.split("|") if x.strip()]


def _parse_datetime(s: str) -> Optional[datetime]:
    if not s or not s.strip():
        return None
    return datetime.fromisoformat(s.strip().replace("Z", "+00:00"))


def _opt_str(s: str) -> Optional[str]:
    if not s or not s.strip():
        return None
    return s.strip()


def load_requests() -> list[Request]:
    with open(REQUESTS_CSV, "r", encoding="utf-8") as f:
        return [
            Request(
                request_id=row["request_id"],
                user_id=row["user_id"],
                request_date=_parse_date(row["request_date"]),
                request_type=row["request_type"],
                requested_amount=float(row["requested_amount"]),
                desired_completion_date=_parse_date(row["desired_completion_date"]),
                allows_partial_payment=_parse_bool(row["allows_partial_payment"]),
                request_text=row["request_text"],
            )
            for row in csv.DictReader(f)
        ]


def load_sample_requests() -> list[dict]:
    """Load sample requests with ground truth output columns."""
    with open(SAMPLE_REQUESTS_CSV, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_profiles() -> dict[str, FinancialProfile]:
    with open(FINANCIAL_PROFILES_CSV, "r", encoding="utf-8") as f:
        profiles = {}
        for row in csv.DictReader(f):
            p = FinancialProfile(
                user_id=row["user_id"],
                home_currency=row["home_currency"],
                current_available_balance=float(row["current_available_balance"]),
                minimum_balance_to_keep=float(row["minimum_balance_to_keep"]),
                financial_priorities=_parse_pipe_list(row["financial_priorities"]),
                expense_categories_to_protect=_parse_pipe_list(row["expense_categories_to_protect"]),
                expense_categories_user_is_willing_to_reduce=_parse_pipe_list(
                    row["expense_categories_user_is_willing_to_reduce"]
                ),
                expense_categories_user_is_willing_to_stop=_parse_pipe_list(
                    row["expense_categories_user_is_willing_to_stop"]
                ),
                payment_methods_user_will_consider=_parse_pipe_list(
                    row["payment_methods_user_will_consider"]
                ),
                max_installment_months=_parse_int(row["max_installment_months"]),
            )
            profiles[p.user_id] = p
        return profiles


def load_events() -> list[FinancialEvent]:
    with open(FINANCIAL_EVENTS_CSV, "r", encoding="utf-8") as f:
        return [
            FinancialEvent(
                event_id=row["event_id"],
                user_id=row["user_id"],
                event_type=row["event_type"],
                description=row["description"],
                category=row["category"],
                direction=row["direction"],
                amount=_parse_float(row["amount"]),
                currency=row["currency"],
                event_date=_parse_date(row["event_date"]),
                settlement_date=_parse_date(row["settlement_date"]),
                status=row["status"],
                linked_event_id=_opt_str(row["linked_event_id"]),
                flexibility=row["flexibility"],
                minimum_allowed_amount=_parse_float(row["minimum_allowed_amount"]),
            )
            for row in csv.DictReader(f)
        ]


def load_exchange_rates() -> list[ExchangeRate]:
    with open(EXCHANGE_RATES_CSV, "r", encoding="utf-8") as f:
        return [
            ExchangeRate(
                rate_date=_parse_date(row["rate_date"]),
                from_currency=row["from_currency"],
                to_currency=row["to_currency"],
                rate=float(row["rate"]),
            )
            for row in csv.DictReader(f)
        ]


def load_payment_options() -> list[PaymentOption]:
    with open(PAYMENT_OPTIONS_CSV, "r", encoding="utf-8") as f:
        return [
            PaymentOption(
                payment_option_id=row["payment_option_id"],
                request_id=row["request_id"],
                payment_method=row["payment_method"],
                payment_amount=float(row["payment_amount"]),
                number_of_payments=int(row["number_of_payments"]),
                first_payment_date=_parse_date(row["first_payment_date"]),
                payment_frequency_days=_parse_int(row["payment_frequency_days"]),
                financing_fee=float(row["financing_fee"]),
                total_payable_amount=float(row["total_payable_amount"]),
            )
            for row in csv.DictReader(f)
        ]


def load_messages() -> list[Message]:
    with open(MESSAGES_CSV, "r", encoding="utf-8") as f:
        return [
            Message(
                message_id=row["message_id"],
                user_id=row["user_id"],
                request_id=_opt_str(row["request_id"]),
                related_event_id=_opt_str(row["related_event_id"]),
                sent_at=_parse_datetime(row["sent_at"]),
                source_type=row["source_type"],
                message_text=row["message_text"],
            )
            for row in csv.DictReader(f)
        ]


def load_images() -> list[ImageRef]:
    with open(IMAGES_CSV, "r", encoding="utf-8") as f:
        return [
            ImageRef(
                image_id=row["image_id"],
                user_id=row["user_id"],
                request_id=_opt_str(row["request_id"]),
                related_event_id=_opt_str(row["related_event_id"]),
            )
            for row in csv.DictReader(f)
            if row["image_id"].strip()  # skip empty rows
        ]
```

### Step 1.7: Create `code/main.py` Skeleton

```python
"""
Buy or Wait? — AI-powered financial decision agent.
Entry point: python code/main.py
"""
import sys
import csv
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
    print("Buy or Wait? — Financial Decision Agent")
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
    # TODO: Implement in Phase 2

    # Phase 3: Parse message effects (cached)
    print("\n[Phase 3] Parsing message effects...")
    # TODO: Implement in Phase 3

    # Phase 4-7: Process each request
    print("\n[Phase 4-7] Processing requests...")
    results: list[OutputRow] = []
    for req in requests:
        # TODO: Implement in Phases 4-7
        pass

    # Phase 8: Write output and validate
    print("\n[Phase 8] Writing output...")
    # TODO: Implement in Phase 8

    elapsed = time.time() - start_time
    print(f"\nDone in {elapsed:.1f}s")


if __name__ == "__main__":
    main()
```

---

## Verification Checklist

After completing Phase 1, verify:

- [ ] `python code/main.py` runs without errors
- [ ] All CSV files load correctly (check counts match expectations)
- [ ] Expected counts: 250 requests, 276 profiles, 25343 events, 135 rates, 790 options, 215 messages, 16 images
- [ ] `.gitignore` is in place
- [ ] `.env.example` exists with placeholder keys
- [ ] `code/cache/` directory is created automatically

```bash
# Quick test
python code/main.py
# Expected: prints loaded counts and completes without errors
```

---

## File Tree After Phase 1

```
hackerrank-orchestrate-september26/
├── .gitignore                    # NEW
├── .env.example                  # NEW
├── .env                          # NEW (gitignored)
├── requirements.txt              # NEW
├── code/
│   ├── __init__.py               # NEW (empty)
│   ├── config.py                 # NEW
│   ├── models.py                 # NEW
│   ├── data_loader.py            # NEW
│   ├── main.py                   # UPDATED (skeleton)
│   ├── cache/                    # NEW (auto-created, gitignored)
│   └── evaluation/
│       └── usage_report.md       # EXISTS (will update in Phase 8)
├── dataset/                      # EXISTS (read-only)
├── phases/                       # NEW (this plan)
└── output.csv                    # EXISTS (blank template)
```

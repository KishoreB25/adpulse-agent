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

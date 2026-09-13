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
    if not s or not s.strip():
        return None
    return date.fromisoformat(s.strip())


def _parse_float(s: str) -> Optional[float]:
    if not s or not s.strip():
        return None
    return float(s.strip())


def _parse_int(s: str) -> Optional[int]:
    if not s or not s.strip():
        return None
    return int(float(s.strip()))


def _parse_bool(s: str) -> bool:
    return s.strip().lower() == "true"


def _parse_pipe_list(s: str) -> list[str]:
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
            if row["image_id"].strip()
        ]

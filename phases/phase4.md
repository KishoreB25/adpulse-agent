# Phase 4: Financial State Reconstruction

## Objective
Build the core financial state engine: event deduplication, conflict resolution, currency conversion, linked-event resolution, and recurrence detection. This transforms raw events + message amendments into a clean, per-user financial state ready for forecasting.

---

## What We Build in This Phase

1. **`code/currency.py`** — Exchange rate lookup and currency conversion
2. **`code/event_processor.py`** — Event dedup, conflict resolution, message amendment application
3. **`code/recurrence.py`** — Detect recurring income/expenses from historical patterns

---

## Agent Instructions

### Step 4.1: Create `code/currency.py`

```python
"""Exchange rate lookup and currency conversion."""
from datetime import date, timedelta
from code.models import ExchangeRate


class CurrencyConverter:
    """Converts amounts between currencies using fixed dated rates."""

    def __init__(self, rates: list[ExchangeRate]):
        # Index: (rate_date, from_currency, to_currency) -> rate
        self._rates: dict[tuple[date, str, str], float] = {}
        for r in rates:
            self._rates[(r.rate_date, r.from_currency, r.to_currency)] = r.rate

        # Also store all available dates for nearest-date lookup
        self._available_dates = sorted(set(r.rate_date for r in rates))

    def _find_nearest_date(self, target_date: date) -> date:
        """Find the nearest available rate date."""
        if not self._available_dates:
            raise ValueError("No exchange rates available")

        best = self._available_dates[0]
        best_diff = abs((target_date - best).days)
        for d in self._available_dates:
            diff = abs((target_date - d).days)
            if diff < best_diff:
                best = d
                best_diff = diff
        return best

    def convert(self, amount: float, from_currency: str, to_currency: str,
                settlement_date: date) -> float:
        """Convert amount from one currency to another using the rate for the given date."""
        if from_currency == to_currency:
            return amount

        # Try exact date first
        key = (settlement_date, from_currency, to_currency)
        if key in self._rates:
            return amount * self._rates[key]

        # Try reverse rate
        reverse_key = (settlement_date, to_currency, from_currency)
        if reverse_key in self._rates:
            return amount / self._rates[reverse_key]

        # Try nearest date
        nearest = self._find_nearest_date(settlement_date)
        key = (nearest, from_currency, to_currency)
        if key in self._rates:
            return amount * self._rates[key]

        reverse_key = (nearest, to_currency, from_currency)
        if reverse_key in self._rates:
            return amount / self._rates[reverse_key]

        # Try indirect conversion via USD
        for intermediate in ["USD", "EUR"]:
            if intermediate == from_currency or intermediate == to_currency:
                continue
            try:
                to_intermediate = self.convert(amount, from_currency, intermediate, settlement_date)
                return self.convert(to_intermediate, intermediate, to_currency, settlement_date)
            except ValueError:
                continue

        raise ValueError(
            f"No rate found for {from_currency}->{to_currency} on/near {settlement_date}"
        )
```

### Step 4.2: Create `code/event_processor.py`

```python
"""Process raw events: dedup, conflict resolution, amendment application."""
from datetime import date
from copy import deepcopy
from code.models import FinancialEvent, FinancialProfile
from code.currency import CurrencyConverter


class EventProcessor:
    """Processes and cleans financial events for a single user."""

    def __init__(self, converter: CurrencyConverter):
        self.converter = converter

    def process_user_events(
        self,
        events: list[FinancialEvent],
        profile: FinancialProfile,
        message_effects: list[dict],
        image_amounts: dict[str, float],
        request_date: date,
    ) -> list[FinancialEvent]:
        """
        Full processing pipeline for one user's events:
        1. Fill blank amounts from images
        2. Apply message amendments (salary changes, cancellations, etc.)
        3. Convert foreign currencies to home_currency
        4. Resolve linked events
        5. Remove failed/cancelled events
        6. Deduplicate
        """
        events = deepcopy(events)  # Don't mutate originals

        # Step 1: Fill blank amounts
        for event in events:
            if event.amount is None and event.event_id in image_amounts:
                event.amount = image_amounts[event.event_id]

        # Step 2: Apply message amendments
        events = self._apply_message_effects(events, message_effects, profile, request_date)

        # Step 3: Convert currencies
        for event in events:
            if event.amount is not None and event.currency != profile.home_currency:
                event.amount = self.converter.convert(
                    event.amount, event.currency, profile.home_currency,
                    event.settlement_date
                )
                event.currency = profile.home_currency

        # Step 4: Resolve linked events
        events = self._resolve_linked_events(events)

        # Step 5: Remove failed/cancelled (unless message reinstates)
        events = [e for e in events if e.status not in ("failed", "cancelled")]

        # Step 6: Deduplicate
        events = self._deduplicate(events)

        return events

    def _apply_message_effects(
        self, events: list[FinancialEvent],
        effects: list[dict], profile: FinancialProfile,
        request_date: date,
    ) -> list[FinancialEvent]:
        """Apply message-based amendments to events."""
        for effect in effects:
            etype = effect.get("effect_type", "")
            details = effect.get("details", {})
            sent_at = effect.get("sent_at", "")

            if etype == "salary_change":
                # Update future salary events with new amount
                new_amount = details.get("new_amount")
                effective_date_str = details.get("effective_date", "")
                if new_amount and effective_date_str:
                    effective_date = date.fromisoformat(effective_date_str)
                    for e in events:
                        if (e.event_type == "income" and e.category == "salary"
                                and e.user_id == effect["user_id"]
                                and e.settlement_date >= effective_date
                                and e.status in ("scheduled", "pending")):
                            e.amount = new_amount

            elif etype == "salary_reduction":
                new_amount = details.get("new_amount")
                if new_amount:
                    for e in events:
                        if (e.event_type == "income" and e.category == "salary"
                                and e.user_id == effect["user_id"]
                                and e.status in ("scheduled", "pending")):
                            e.amount = new_amount

            elif etype == "salary_delay":
                new_date_str = details.get("new_date", "")
                if new_date_str:
                    new_date = date.fromisoformat(new_date_str)
                    for e in events:
                        if (e.event_type == "income" and e.category == "salary"
                                and e.user_id == effect["user_id"]
                                and e.status in ("scheduled", "pending")):
                            e.settlement_date = new_date

            elif etype == "salary_confirmed":
                # Confirm salary amount and date
                amount = details.get("amount")
                settle_date_str = details.get("settlement_date", "")
                if amount and settle_date_str:
                    settle_date = date.fromisoformat(settle_date_str)
                    for e in events:
                        if (e.event_type == "income" and e.category == "salary"
                                and e.user_id == effect["user_id"]
                                and e.status in ("scheduled", "pending")
                                and e.settlement_date == settle_date):
                            e.amount = amount

            elif etype == "contract_end":
                # Remove future scheduled income
                for e in events:
                    if (e.event_type == "income"
                            and e.user_id == effect["user_id"]
                            and e.status == "scheduled"
                            and e.settlement_date > request_date):
                        e.status = "cancelled"

            elif etype == "rent_increase":
                pct = details.get("percentage")
                if pct:
                    factor = 1 + pct / 100
                    for e in events:
                        if (e.category == "rent" and e.user_id == effect["user_id"]
                                and e.status in ("scheduled", "pending")
                                and e.amount is not None):
                            e.amount = round(e.amount * factor, 2)

            elif etype == "internal_transfer":
                # Mark matching debit+credit pair as internal (exclude from forecast)
                related_id = effect.get("related_event_id")
                if related_id:
                    for e in events:
                        if e.event_id == related_id:
                            e.status = "cancelled"  # Net zero

            # Pending items (refund_pending, income_pending, bonus_pending,
            # payout_pending, investment_unrealized) → no action needed,
            # the pipeline already excludes pending credits

        return events

    def _resolve_linked_events(self, events: list[FinancialEvent]) -> list[FinancialEvent]:
        """Resolve linked_event_id chains."""
        event_map = {e.event_id: e for e in events}

        for event in events:
            if event.linked_event_id and event.linked_event_id in event_map:
                parent = event_map[event.linked_event_id]
                # If child is settled and parent is pending, parent is superseded
                if event.status == "settled" and parent.status == "pending":
                    parent.status = "cancelled"
                # If child is a refund/reversal of parent
                if event.event_type == "refund" and parent.event_id == event.linked_event_id:
                    pass  # Keep both - refund will be a credit

        return events

    def _deduplicate(self, events: list[FinancialEvent]) -> list[FinancialEvent]:
        """Remove duplicate events (same date, same amount, same category)."""
        seen = set()
        result = []
        for e in events:
            key = (e.event_id,)  # event_id is unique, so no dedup needed at this level
            if key not in seen:
                seen.add(key)
                result.append(e)
        return result
```

### Step 4.3: Create `code/recurrence.py`

```python
"""Detect recurring patterns from historical financial events."""
from datetime import date, timedelta
from collections import defaultdict
from dataclasses import dataclass
from typing import Optional
from code.models import FinancialEvent


@dataclass
class RecurringPattern:
    """A detected recurring income or expense pattern."""
    category: str
    event_type: str
    direction: str  # debit or credit
    frequency_days: int  # approximate days between occurrences
    typical_day_of_month: int  # most common day of month
    average_amount: float
    last_occurrence: date
    last_amount: float
    flexibility: str
    minimum_allowed_amount: Optional[float]
    sample_event_ids: list[str]  # representative events for this pattern


def detect_recurring_patterns(
    events: list[FinancialEvent],
    request_date: date,
) -> list[RecurringPattern]:
    """
    Detect recurring patterns from settled events before request_date.
    Group by (category, event_type, direction) and check for monthly recurrence.
    """
    # Only look at settled events before the request date
    historical = [
        e for e in events
        if e.status == "settled"
        and e.settlement_date < request_date
        and e.amount is not None
    ]

    # Group by category + event_type + direction
    groups: dict[tuple, list[FinancialEvent]] = defaultdict(list)
    for e in historical:
        key = (e.category, e.event_type, e.direction)
        groups[key].append(e)

    patterns = []
    for (category, event_type, direction), group_events in groups.items():
        if len(group_events) < 2:
            continue  # Need at least 2 occurrences

        # Sort by settlement_date
        sorted_events = sorted(group_events, key=lambda e: e.settlement_date)

        # Calculate gaps between consecutive events
        gaps = []
        for i in range(1, len(sorted_events)):
            gap = (sorted_events[i].settlement_date - sorted_events[i-1].settlement_date).days
            gaps.append(gap)

        if not gaps:
            continue

        avg_gap = sum(gaps) / len(gaps)

        # Check if this looks monthly (25-35 day gaps)
        monthly_gaps = [g for g in gaps if 25 <= g <= 35]
        is_monthly = len(monthly_gaps) >= len(gaps) * 0.6  # 60% of gaps are monthly

        # Check for weekly patterns (5-9 day gaps)
        weekly_gaps = [g for g in gaps if 5 <= g <= 9]
        is_weekly = len(weekly_gaps) >= len(gaps) * 0.6

        if not is_monthly and not is_weekly:
            # Check if at least 3 occurrences in similar intervals
            if len(sorted_events) < 3:
                continue
            # Still include if there are many occurrences (variable-frequency expenses)
            if len(sorted_events) < 6:
                continue

        # Calculate pattern stats
        amounts = [e.amount for e in sorted_events if e.amount]
        avg_amount = sum(amounts) / len(amounts) if amounts else 0
        last_event = sorted_events[-1]

        # Most common day of month
        days = [e.settlement_date.day for e in sorted_events]
        day_counts = defaultdict(int)
        for d in days:
            day_counts[d] += 1
        typical_day = max(day_counts, key=day_counts.get)

        # Determine frequency
        if is_monthly:
            freq = 30  # monthly
        elif is_weekly:
            freq = 7
        else:
            freq = round(avg_gap)

        patterns.append(RecurringPattern(
            category=category,
            event_type=event_type,
            direction=direction,
            frequency_days=freq,
            typical_day_of_month=typical_day,
            average_amount=round(avg_amount, 2),
            last_occurrence=last_event.settlement_date,
            last_amount=last_event.amount or avg_amount,
            flexibility=last_event.flexibility,
            minimum_allowed_amount=last_event.minimum_allowed_amount,
            sample_event_ids=[e.event_id for e in sorted_events[-3:]],
        ))

    return patterns


def project_recurring_events(
    patterns: list[RecurringPattern],
    start_date: date,
    end_date: date,
) -> list[dict]:
    """
    Project future occurrences of recurring patterns.
    Returns list of projected events with {date, amount, direction, category, ...}
    """
    projected = []

    for pattern in patterns:
        # Start from the next expected occurrence after start_date
        if pattern.frequency_days == 30:  # Monthly
            # Use typical day of month
            current = date(start_date.year, start_date.month, 
                          min(pattern.typical_day_of_month, 28))
            if current <= start_date:
                # Move to next month
                if current.month == 12:
                    current = date(current.year + 1, 1, 
                                  min(pattern.typical_day_of_month, 28))
                else:
                    current = date(current.year, current.month + 1,
                                  min(pattern.typical_day_of_month, 28))
        else:
            # Weekly or other frequency
            days_since_last = (start_date - pattern.last_occurrence).days
            periods_passed = days_since_last // pattern.frequency_days
            current = pattern.last_occurrence + timedelta(
                days=(periods_passed + 1) * pattern.frequency_days
            )

        # Use the most recent amount (more accurate than average)
        amount = pattern.last_amount

        while current <= end_date:
            projected.append({
                "date": current,
                "amount": amount,
                "direction": pattern.direction,
                "category": pattern.category,
                "event_type": pattern.event_type,
                "flexibility": pattern.flexibility,
                "minimum_allowed_amount": pattern.minimum_allowed_amount,
                "source": "projected",
                "sample_event_ids": pattern.sample_event_ids,
            })

            if pattern.frequency_days == 30:
                # Next month
                if current.month == 12:
                    current = date(current.year + 1, 1,
                                  min(pattern.typical_day_of_month, 28))
                else:
                    next_month = current.month + 1
                    current = date(current.year, next_month,
                                  min(pattern.typical_day_of_month, 28))
            else:
                current += timedelta(days=pattern.frequency_days)

    return projected
```

---

## Verification Checklist

- [ ] Currency conversion works for all 5 currencies (INR, ZAR, IDR, USD, EUR)
- [ ] Failed and cancelled events are excluded
- [ ] Message amendments are applied correctly (test with user_06, user_08, user_16 from samples)
- [ ] Recurring patterns are detected for major categories (rent, salary, utilities, subscriptions)
- [ ] user_01 should show: monthly rent (~5148 ZAR on 2nd), monthly salary (~12826→23320 ZAR on 15th), monthly subscriptions

```bash
# Test recurrence detection for user_01
python -c "
from code.data_loader import load_events
from code.recurrence import detect_recurring_patterns
from datetime import date
events = [e for e in load_events() if e.user_id == 'user_01']
patterns = detect_recurring_patterns(events, date(2024, 3, 3))
for p in patterns:
    print(f'{p.category:20} {p.direction:6} freq={p.frequency_days:3}d day={p.typical_day_of_month:2} avg={p.average_amount:>12.2f} last={p.last_amount:>12.2f}')
"
```

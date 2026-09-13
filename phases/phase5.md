# Phase 5: 90-Day Balance Forecasting

## Objective
Build the **90-day balance forecasting engine** — the heart of the safety check. This projects the user's balance forward from `request_date` through `request_date + 90 days`, applying all confirmed income, recurring expenses, pending debits, and scheduled payments. The balance must never fall below `minimum_balance_to_keep`.

---

## What We Build in This Phase

1. **`code/forecaster.py`** — 90-day balance projection engine
2. Compute `amount_safe_to_pay` — the max the user can pay today while maintaining the minimum balance

---

## Critical Financial Rules (from Problem Statement)

> [!CAUTION]
> These rules MUST be followed exactly:

### DO Count (subtract from available balance):
- ✅ Settled debits (already reflected in balance)
- ✅ Pending debits — **reserve** these (money is going out)
- ✅ Scheduled debits (future confirmed payments)
- ✅ Recurring expenses projected forward (detected in Phase 4)
- ✅ Confirmed salary on its **settlement_date** only

### DO NOT Count (do not add to available balance):
- ❌ Pending credits (bonuses, commissions, refunds until settled)
- ❌ Unconfirmed future income
- ❌ Unrealized investment gains
- ❌ Failed or cancelled transactions
- ❌ Lottery proceeds until settled

### Balance Must:
- Never fall below `minimum_balance_to_keep` at any point in the 90-day window
- Account for the request payment itself in the projection

---

## Agent Instructions

### Step 5.1: Create `code/forecaster.py`

```python
"""90-day balance forecasting engine."""
from datetime import date, timedelta
from dataclasses import dataclass, field
from typing import Optional
from code.models import FinancialEvent, FinancialProfile
from code.recurrence import RecurringPattern, detect_recurring_patterns, project_recurring_events


@dataclass
class BalanceForecast:
    """Result of a 90-day balance forecast."""
    start_date: date
    end_date: date
    start_balance: float
    minimum_balance_to_keep: float
    daily_balances: dict[date, float] = field(default_factory=dict)
    min_projected_balance: float = 0.0
    min_balance_date: date = None
    amount_safe_to_pay: float = 0.0  # max payable today while maintaining min balance
    events_in_window: list[dict] = field(default_factory=list)


class BalanceForecaster:
    """Projects user balance forward for 90 days."""

    def __init__(self):
        pass

    def forecast(
        self,
        profile: FinancialProfile,
        processed_events: list[FinancialEvent],
        request_date: date,
        additional_payment: float = 0.0,  # hypothetical payment on request_date
        spending_changes: list[dict] = None,  # optional spending changes
    ) -> BalanceForecast:
        """
        Project balance from request_date to request_date + 90 days.

        Args:
            profile: User's financial profile
            processed_events: Cleaned events from Phase 4
            request_date: The date of the request
            additional_payment: A hypothetical payment on request_date (for plan testing)
            spending_changes: Optional list of spending changes to apply

        Returns:
            BalanceForecast with daily balances and safety metrics
        """
        end_date = request_date + timedelta(days=90)

        # Step 1: Detect recurring patterns from history
        patterns = detect_recurring_patterns(processed_events, request_date)

        # Step 2: Apply spending changes to patterns if provided
        if spending_changes:
            patterns = self._apply_spending_changes_to_patterns(
                patterns, spending_changes
            )

        # Step 3: Project recurring events into the forecast window
        projected_events = project_recurring_events(patterns, request_date, end_date)

        # Step 4: Gather confirmed future events in the window
        # Include: pending debits, scheduled events, confirmed income
        future_events = []
        for e in processed_events:
            if e.settlement_date is None:
                continue
            if e.settlement_date < request_date or e.settlement_date > end_date:
                continue
            if e.status in ("failed", "cancelled"):
                continue
            if e.amount is None:
                continue

            # Apply spending changes to individual future events too
            amount = e.amount
            if spending_changes:
                amount = self._apply_event_spending_change(e, spending_changes)
                if amount == 0:  # Event was stopped
                    continue

            future_events.append({
                "date": e.settlement_date,
                "amount": amount,
                "direction": e.direction,
                "category": e.category,
                "event_type": e.event_type,
                "event_id": e.event_id,
                "source": "confirmed",
                "status": e.status,
            })

        # Step 5: Merge projected and confirmed events
        # Remove projected events that overlap with confirmed ones
        all_events = self._merge_events(future_events, projected_events)

        # Step 6: Calculate daily balances
        balance = profile.current_available_balance

        # Adjust for events between profile snapshot and request_date
        # The current_available_balance is a snapshot - we need to account for
        # events that may have already occurred
        # For settled events before request_date, they're already in the balance
        # For pending/scheduled events on or after request_date, apply them

        # Apply the hypothetical payment on request_date
        if additional_payment > 0:
            balance -= additional_payment

        daily_balances = {}
        events_applied = []

        for day_offset in range(91):  # 0 to 90 inclusive
            current_date = request_date + timedelta(days=day_offset)

            # Apply events on this date
            for event in all_events:
                if event["date"] == current_date:
                    if event["direction"] == "debit":
                        balance -= event["amount"]
                    elif event["direction"] == "credit":
                        # Only count confirmed/settled credits
                        if event.get("source") == "confirmed":
                            # For pending credits, be conservative
                            if event.get("status") in ("settled", "scheduled"):
                                balance += event["amount"]
                            # Skip pending credits (conservative)
                        elif event.get("source") == "projected":
                            # Projected income (salary) - count if it's income
                            if event["direction"] == "credit":
                                balance += event["amount"]

                    events_applied.append({
                        **event,
                        "date": current_date.isoformat(),
                        "balance_after": round(balance, 2),
                    })

            daily_balances[current_date] = round(balance, 2)

        # Step 7: Calculate metrics
        min_balance = min(daily_balances.values())
        min_date = min(
            (d for d, b in daily_balances.items() if b == min_balance),
            default=request_date
        )

        # Step 8: Calculate amount_safe_to_pay
        # = min(projected_balance) - minimum_balance_to_keep, capped at 0
        surplus = min_balance - profile.minimum_balance_to_keep
        # But we need to consider the balance WITHOUT the additional_payment
        # to determine what's actually safe to pay
        if additional_payment == 0:
            amount_safe = max(0.0, surplus)
        else:
            amount_safe = max(0.0, surplus + additional_payment)

        result = BalanceForecast(
            start_date=request_date,
            end_date=end_date,
            start_balance=profile.current_available_balance,
            minimum_balance_to_keep=profile.minimum_balance_to_keep,
            daily_balances=daily_balances,
            min_projected_balance=min_balance,
            min_balance_date=min_date,
            amount_safe_to_pay=amount_safe,
            events_in_window=events_applied,
        )

        return result

    def find_earliest_full_payment_date(
        self,
        profile: FinancialProfile,
        processed_events: list[FinancialEvent],
        request_date: date,
        requested_amount: float,
    ) -> Optional[date]:
        """
        Find the earliest date when the user can pay the full requested_amount
        as a single payment while maintaining the minimum balance for 90 days
        from THAT payment date.

        Returns None if never safe within the forecast window.
        """
        end_date = request_date + timedelta(days=90)

        # Check each day from request_date to end_date
        for day_offset in range(91):
            test_date = request_date + timedelta(days=day_offset)

            # Simulate paying on this date
            forecast = self.forecast(
                profile=profile,
                processed_events=processed_events,
                request_date=test_date,
                additional_payment=requested_amount,
            )

            # Check if balance stays above minimum throughout
            if forecast.min_projected_balance >= profile.minimum_balance_to_keep:
                return test_date

        return None  # Never safe within 90 days

    def _apply_spending_changes_to_patterns(
        self,
        patterns: list[RecurringPattern],
        changes: list[dict],
    ) -> list[RecurringPattern]:
        """Apply spending changes to recurring patterns."""
        result = []
        stop_ids = set()
        reduce_map = {}

        for change in changes:
            if change["type"] == "stop":
                stop_ids.add(change["event_id"])
            elif change["type"] == "reduce_to":
                reduce_map[change["event_id"]] = change["new_amount"]

        for pattern in patterns:
            # Check if any sample event is in stop list
            if any(eid in stop_ids for eid in pattern.sample_event_ids):
                continue  # Skip this pattern entirely

            # Check if any sample event is in reduce list
            new_pattern = pattern
            for eid in pattern.sample_event_ids:
                if eid in reduce_map:
                    from copy import deepcopy
                    new_pattern = deepcopy(pattern)
                    new_pattern.last_amount = reduce_map[eid]
                    new_pattern.average_amount = reduce_map[eid]
                    break

            result.append(new_pattern)

        return result

    def _apply_event_spending_change(
        self,
        event: FinancialEvent,
        changes: list[dict],
    ) -> float:
        """Apply spending change to a specific event. Returns 0 if stopped."""
        for change in changes:
            if change["event_id"] == event.event_id:
                if change["type"] == "stop":
                    return 0
                elif change["type"] == "reduce_to":
                    return change["new_amount"]
        return event.amount

    def _merge_events(
        self,
        confirmed: list[dict],
        projected: list[dict],
    ) -> list[dict]:
        """
        Merge confirmed and projected events, removing projected events
        that overlap with confirmed ones (same category, same approximate date).
        """
        # Build a set of (category, date) pairs from confirmed events
        confirmed_keys = set()
        for e in confirmed:
            confirmed_keys.add((e["category"], e["date"]))

        # Only add projected events that don't overlap
        merged = list(confirmed)
        for p in projected:
            # Check if there's a confirmed event within 3 days for same category
            dominated = False
            for delta in range(-3, 4):
                check_date = p["date"] + timedelta(days=delta)
                if (p["category"], check_date) in confirmed_keys:
                    dominated = True
                    break
            if not dominated:
                merged.append(p)

        return sorted(merged, key=lambda e: e["date"])
```

### Step 5.2: Integrate into `main.py`

```python
    # Phase 4-5: Process each request
    from code.event_processor import EventProcessor
    from code.currency import CurrencyConverter
    from code.forecaster import BalanceForecaster

    converter = CurrencyConverter(exchange_rates)
    processor = EventProcessor(converter)
    forecaster = BalanceForecaster()

    # Index events by user
    events_by_user = {}
    for e in events:
        events_by_user.setdefault(e.user_id, []).append(e)

    for req in requests:
        profile = profiles[req.user_id]
        user_events = events_by_user.get(req.user_id, [])
        user_msg_effects = message_effects.get(req.user_id, [])

        # Phase 4: Process events
        processed = processor.process_user_events(
            user_events, profile, user_msg_effects, image_amounts, req.request_date
        )

        # Phase 5: Forecast
        forecast = forecaster.forecast(profile, processed, req.request_date)
        amount_safe = min(forecast.amount_safe_to_pay, req.requested_amount)

        # Find earliest date for full payment
        earliest = forecaster.find_earliest_full_payment_date(
            profile, processed, req.request_date, req.requested_amount
        )
```

---

## Key Algorithm: `amount_safe_to_pay` Calculation

```
amount_safe_to_pay = min(
    max(0, min_projected_balance_over_90_days - minimum_balance_to_keep),
    requested_amount
)
```

This means: "What's the most we can subtract from today's balance such that even at the tightest point in the next 90 days, we still stay above the minimum?"

---

## Verification Against Sample Requests

Test with these known correct values:

| request_id | user_id | requested_amount | expected amount_safe_to_pay | expected earliest_date |
|---|---|---|---|---|
| request_01 | user_01 | 25,256 | 25,256 | 2024-03-03 |
| request_05 | user_05 | 15,488 | 737 | (empty) |
| request_09 | user_09 | 166.61 | 166.61 | 2026-07-04 |
| request_10 | user_10 | 266,700 | 12,700 | (empty) |
| request_19 | user_19 | 39,660 | 28,820 | 2024-09-15 |

```bash
# Test forecasting for user_01
python -c "
from code.data_loader import *
from code.event_processor import EventProcessor
from code.currency import CurrencyConverter
from code.forecaster import BalanceForecaster
from datetime import date

profiles = load_profiles()
events = load_events()
rates = load_exchange_rates()

p = profiles['user_01']
user_events = [e for e in events if e.user_id == 'user_01']

converter = CurrencyConverter(rates)
processor = EventProcessor(converter)
forecaster = BalanceForecaster()

processed = processor.process_user_events(user_events, p, [], {}, date(2024,3,3))
forecast = forecaster.forecast(p, processed, date(2024,3,3))

print(f'Balance: {p.current_available_balance}')
print(f'Min balance: {p.minimum_balance_to_keep}')
print(f'Min projected: {forecast.min_projected_balance}')
print(f'Amount safe: {forecast.amount_safe_to_pay}')
print(f'Expected: 25256')
"
```

---

## Verification Checklist

- [ ] `amount_safe_to_pay` matches sample values within 5% for at least 20/25 samples
- [ ] `earliest_date_for_full_payment` matches sample values
- [ ] Balance never goes below `minimum_balance_to_keep` in any forecast
- [ ] Pending debits are correctly reserved
- [ ] Projected recurring expenses appear at expected dates
- [ ] Salary credits appear on correct settlement dates

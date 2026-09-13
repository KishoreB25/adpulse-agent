# Phase 7: Spending Changes, Final Decision & Output

## Objective
Implement the spending-change logic, determine the final `affordability_status`, generate the `decision_explanation`, perform deterministic verification, and write `output.csv`.

---

## What We Build in This Phase

1. **`code/spending_changes.py`** — Identify eligible spending changes when no plan is safe without them
2. **`code/decision_engine.py`** — Final decision logic combining everything
3. **`code/output_writer.py`** — Write verified output.csv
4. Complete integration in `code/main.py`

---

## Spending Changes Rules

> [!IMPORTANT]
> Only these events can be changed:
> - **Stoppable**: Events with `flexibility = "stoppable"` or `"reducible_or_stoppable"`, in categories the user is willing to stop
> - **Reducible**: Events with `flexibility = "reducible"` or `"reducible_or_stoppable"`, in categories the user is willing to reduce
> - **Protected categories CANNOT be touched** (from `expense_categories_to_protect`)
> - Maximum **3 changes** total
> - `stop` and `reduce_to` for the **same** event are mutually exclusive

---

## Agent Instructions

### Step 7.1: Create `code/spending_changes.py`

```python
"""Identify eligible spending changes to make a plan feasible."""
from datetime import date
from typing import Optional
from itertools import combinations
from code.models import FinancialEvent, FinancialProfile
from code.recurrence import RecurringPattern


def find_spending_changes(
    profile: FinancialProfile,
    patterns: list[RecurringPattern],
    events: list[FinancialEvent],
    shortfall: float,  # How much more the user needs
) -> list[list[dict]]:
    """
    Find combinations of up to 3 spending changes that can free up
    enough recurring savings to cover the shortfall.

    Returns list of change combos, each combo is a list of:
      {"type": "stop", "event_id": "event_X"}
      {"type": "reduce_to", "event_id": "event_X", "new_amount": Y}
    """
    if shortfall <= 0:
        return [[]]  # No changes needed

    # Find stoppable and reducible recurring expenses
    stoppable_categories = set(profile.expense_categories_user_is_willing_to_stop)
    reducible_categories = set(profile.expense_categories_user_is_willing_to_reduce)
    protected_categories = set(profile.expense_categories_to_protect)

    candidates = []

    for pattern in patterns:
        if pattern.direction != "debit":
            continue
        if pattern.category in protected_categories:
            continue

        # Check if stoppable
        if (pattern.category in stoppable_categories and
                pattern.flexibility in ("stoppable", "reducible_or_stoppable")):
            monthly_savings = pattern.last_amount
            candidates.append({
                "type": "stop",
                "event_id": pattern.sample_event_ids[-1],  # Most recent event
                "category": pattern.category,
                "monthly_savings": monthly_savings,
                "description": f"Stop {pattern.category}",
            })

        # Check if reducible
        if (pattern.category in reducible_categories and
                pattern.flexibility in ("reducible", "reducible_or_stoppable")):
            min_amount = pattern.minimum_allowed_amount or 0
            if min_amount < pattern.last_amount:
                monthly_savings = pattern.last_amount - min_amount
                candidates.append({
                    "type": "reduce_to",
                    "event_id": pattern.sample_event_ids[-1],
                    "new_amount": min_amount,
                    "category": pattern.category,
                    "monthly_savings": monthly_savings,
                    "description": f"Reduce {pattern.category} to {min_amount}",
                })

    # Also check individual future events
    for event in events:
        if event.direction != "debit" or event.amount is None:
            continue
        if event.category in protected_categories:
            continue
        if event.status not in ("scheduled", "pending"):
            continue

        if (event.category in stoppable_categories and
                event.flexibility in ("stoppable", "reducible_or_stoppable")):
            candidates.append({
                "type": "stop",
                "event_id": event.event_id,
                "category": event.category,
                "monthly_savings": event.amount,
                "description": f"Stop {event.description}",
            })

        if (event.category in reducible_categories and
                event.flexibility in ("reducible", "reducible_or_stoppable")):
            min_amount = event.minimum_allowed_amount or 0
            if min_amount < event.amount:
                candidates.append({
                    "type": "reduce_to",
                    "event_id": event.event_id,
                    "new_amount": min_amount,
                    "category": event.category,
                    "monthly_savings": event.amount - min_amount,
                    "description": f"Reduce {event.description} to {min_amount}",
                })

    # Remove duplicates by event_id + type
    seen = set()
    unique_candidates = []
    for c in candidates:
        key = (c["type"], c["event_id"])
        if key not in seen:
            seen.add(key)
            unique_candidates.append(c)

    # Ensure stop and reduce for same event are not both included
    # Generate combos of up to 3
    valid_combos = []
    for r in range(1, min(4, len(unique_candidates) + 1)):
        for combo in combinations(unique_candidates, r):
            # Check mutual exclusivity
            event_ids_in_combo = set()
            valid = True
            total_savings = 0

            for change in combo:
                if change["event_id"] in event_ids_in_combo:
                    valid = False
                    break
                event_ids_in_combo.add(change["event_id"])
                total_savings += change["monthly_savings"]

            if valid and total_savings >= shortfall:
                valid_combos.append([
                    {k: v for k, v in c.items() if k in ("type", "event_id", "new_amount")}
                    for c in combo
                ])

    # Sort by fewest changes, then by most savings
    valid_combos.sort(key=lambda c: len(c))

    return valid_combos if valid_combos else []
```

### Step 7.2: Create `code/decision_engine.py`

```python
"""Final decision engine — determines affordability status and builds output."""
from datetime import date
from typing import Optional
from code.models import Request, FinancialProfile, FinancialEvent, PaymentOption, OutputRow
from code.forecaster import BalanceForecaster
from code.plan_generator import PlanGenerator, PaymentPlan
from code.plan_ranker import select_best_plan


class DecisionEngine:
    """Makes the final financial decision for each request."""

    def __init__(self, forecaster: BalanceForecaster):
        self.forecaster = forecaster
        self.plan_generator = PlanGenerator(forecaster)

    def decide(
        self,
        request: Request,
        profile: FinancialProfile,
        processed_events: list[FinancialEvent],
        payment_options: list[PaymentOption],
        amount_safe: float,
        earliest_full_date: Optional[date],
    ) -> OutputRow:
        """Produce the final output row for a request."""

        # Cap amount_safe at requested_amount
        amount_safe = min(amount_safe, request.requested_amount)
        amount_safe = max(0.0, amount_safe)
        amount_safe = round(amount_safe, 2)

        # Generate all feasible plans
        req_options = [o for o in payment_options if o.request_id == request.request_id]
        plans = self.plan_generator.generate_plans(
            request, profile, processed_events, req_options,
            amount_safe, earliest_full_date,
        )

        # Select best plan
        best = select_best_plan(plans)

        # Determine affordability_status
        status = self._determine_status(best, request, amount_safe, earliest_full_date)

        # Format earliest_date
        earliest_str = ""
        if earliest_full_date:
            earliest_str = earliest_full_date.isoformat()

        # For affordable_now, earliest must equal request_date
        if status == "affordable_now":
            earliest_str = request.request_date.isoformat()

        # Format spending_changes
        changes_str = self._format_spending_changes(best.spending_changes)

        # Generate explanation
        explanation = self._generate_explanation(
            request, profile, best, status, amount_safe
        )

        return OutputRow(
            request_id=request.request_id,
            amount_safe_to_pay=amount_safe,
            affordability_status=status,
            recommended_payment_method=best.method,
            payment_plan=best.payment_plan_str,
            earliest_date_for_full_payment=earliest_str,
            spending_changes_needed=changes_str,
            decision_explanation=explanation,
        )

    def _determine_status(
        self, plan: PaymentPlan, request: Request,
        amount_safe: float, earliest_full_date: Optional[date],
    ) -> str:
        """Determine the affordability_status."""
        if plan.method == "not_recommended":
            return "not_affordable"

        if plan.method == "full_payment" and not plan.spending_changes:
            if amount_safe >= request.requested_amount:
                return "affordable_now"

        if plan.method == "wait":
            return "affordable_later"

        if plan.method in ("full_payment", "installments", "partial_payment"):
            if plan.spending_changes:
                return "affordable_with_plan"
            if plan.method == "installments":
                return "affordable_with_plan"
            if plan.method == "partial_payment":
                return "affordable_with_plan"
            if plan.method == "full_payment" and amount_safe >= request.requested_amount:
                return "affordable_now"

        # Default
        if earliest_full_date and earliest_full_date > request.request_date:
            return "affordable_later"

        return "not_affordable"

    def _format_spending_changes(self, changes: list[dict]) -> str:
        if not changes:
            return "none"
        parts = []
        for c in changes:
            if c["type"] == "stop":
                parts.append(f"stop:{c['event_id']}")
            elif c["type"] == "reduce_to":
                parts.append(f"reduce_to:{c['event_id']}:{c['new_amount']}")
        return "|".join(parts)

    def _generate_explanation(
        self, request, profile, plan, status, amount_safe
    ) -> str:
        """Generate a concise decision explanation."""
        currency = profile.home_currency
        min_bal = profile.minimum_balance_to_keep

        if status == "affordable_now":
            return (
                f"Pay {currency} {request.requested_amount:,.2f} today. "
                f"This leaves at least {currency} {min_bal:,.0f} available "
                f"over the next 90 days."
            )

        elif status == "affordable_with_plan":
            if plan.method == "installments":
                n = plan.num_payments
                amt = plan.payments[0][1] if plan.payments else 0
                start = plan.payments[0][0].isoformat() if plan.payments else ""
                return (
                    f"Use {n} installments of {currency} {amt:,.2f}, "
                    f"starting {start}. "
                    f"This leaves at least {currency} {min_bal:,.0f} available."
                )
            elif plan.method == "partial_payment":
                p1_amt = plan.payments[0][1]
                p2_amt = plan.payments[1][1]
                p2_date = plan.payments[1][0].isoformat()
                return (
                    f"Pay {currency} {p1_amt:,.2f} today and the remaining "
                    f"{currency} {p2_amt:,.2f} on {p2_date}. "
                    f"This completes the full request and keeps the "
                    f"{currency} {min_bal:,.0f} minimum protected."
                )
            elif plan.method == "full_payment" and plan.spending_changes:
                changes_desc = self._describe_spending_changes(plan.spending_changes)
                return (
                    f"{changes_desc}, then pay {currency} "
                    f"{request.requested_amount:,.2f} today. "
                    f"This leaves at least {currency} {min_bal:,.0f} available."
                )

        elif status == "affordable_later":
            pay_date = plan.payments[0][0].isoformat() if plan.payments else ""
            return (
                f"Pay {currency} {request.requested_amount:,.2f} in full "
                f"on {pay_date}. Paying earlier would take the balance "
                f"below the {currency} {min_bal:,.0f} minimum."
            )

        elif status == "not_affordable":
            if amount_safe > 0:
                return (
                    f"Do not proceed with the {currency} "
                    f"{request.requested_amount:,.2f} request. "
                    f"Although {currency} {amount_safe:,.2f} is available today, "
                    f"the full amount cannot be completed safely within 90 days."
                )
            else:
                return (
                    f"Do not make this payment by "
                    f"{request.desired_completion_date.isoformat()}. "
                    f"None of the available options keeps the "
                    f"{currency} {min_bal:,.0f} minimum protected."
                )

        return f"Review needed for {request.request_id}."

    def _describe_spending_changes(self, changes: list[dict]) -> str:
        parts = []
        for c in changes:
            if c["type"] == "stop":
                parts.append(f"Stop {c.get('description', c['event_id'])}")
            elif c["type"] == "reduce_to":
                parts.append(
                    f"Reduce {c.get('description', c['event_id'])} "
                    f"to {c['new_amount']}"
                )
        return ", ".join(parts)
```

### Step 7.3: Create `code/output_writer.py`

```python
"""Write and verify output.csv."""
import csv
from code.config import OUTPUT_FILE, VALID_STATUSES, VALID_METHODS
from code.models import OutputRow


def write_output(rows: list[OutputRow]):
    """Write output.csv to the repo root."""
    fieldnames = [
        "request_id", "amount_safe_to_pay", "affordability_status",
        "recommended_payment_method", "payment_plan",
        "earliest_date_for_full_payment", "spending_changes_needed",
        "decision_explanation",
    ]

    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                "request_id": row.request_id,
                "amount_safe_to_pay": row.amount_safe_to_pay,
                "affordability_status": row.affordability_status,
                "recommended_payment_method": row.recommended_payment_method,
                "payment_plan": row.payment_plan,
                "earliest_date_for_full_payment": row.earliest_date_for_full_payment,
                "spending_changes_needed": row.spending_changes_needed,
                "decision_explanation": row.decision_explanation,
            })

    print(f"  Written {len(rows)} rows to {OUTPUT_FILE}")


def verify_output(rows: list[OutputRow], requests: list) -> list[str]:
    """Verify output meets all deterministic constraints. Returns list of errors."""
    errors = []

    # Check row count
    if len(rows) != len(requests):
        errors.append(f"Expected {len(requests)} rows, got {len(rows)}")

    req_map = {r.request_id: r for r in requests}

    for row in rows:
        rid = row.request_id

        # Check request_id exists
        if rid not in req_map:
            errors.append(f"{rid}: Unknown request_id")
            continue

        req = req_map[rid]

        # Check amount bounds
        if row.amount_safe_to_pay < 0:
            errors.append(f"{rid}: amount_safe_to_pay < 0: {row.amount_safe_to_pay}")
        if row.amount_safe_to_pay > req.requested_amount:
            errors.append(f"{rid}: amount_safe_to_pay > requested_amount: "
                         f"{row.amount_safe_to_pay} > {req.requested_amount}")

        # Check valid status
        if row.affordability_status not in VALID_STATUSES:
            errors.append(f"{rid}: Invalid status: {row.affordability_status}")

        # Check valid method
        if row.recommended_payment_method not in VALID_METHODS:
            errors.append(f"{rid}: Invalid method: {row.recommended_payment_method}")

        # Check affordable_now → earliest = request_date
        if row.affordability_status == "affordable_now":
            if row.earliest_date_for_full_payment != req.request_date.isoformat():
                errors.append(f"{rid}: affordable_now but earliest != request_date")

        # Check partial_payment constraints
        if row.recommended_payment_method == "partial_payment":
            if row.affordability_status != "affordable_with_plan":
                errors.append(f"{rid}: partial_payment but status != affordable_with_plan")
            if not req.allows_partial_payment:
                errors.append(f"{rid}: partial_payment but request doesn't allow it")

    return errors
```

---

## Complete `main.py` Integration

```python
    # Process each request
    from code.decision_engine import DecisionEngine
    from code.output_writer import write_output, verify_output

    engine = DecisionEngine(forecaster)
    results = []

    for i, req in enumerate(requests):
        profile = profiles[req.user_id]
        user_events = events_by_user.get(req.user_id, [])
        user_msg_effects = message_effects.get(req.user_id, [])

        processed = processor.process_user_events(
            user_events, profile, user_msg_effects, image_amounts, req.request_date
        )

        forecast = forecaster.forecast(profile, processed, req.request_date)
        amount_safe = min(forecast.amount_safe_to_pay, req.requested_amount)

        earliest = forecaster.find_earliest_full_payment_date(
            profile, processed, req.request_date, req.requested_amount
        )

        result = engine.decide(req, profile, processed, payment_options, amount_safe, earliest)
        results.append(result)

        if (i + 1) % 25 == 0:
            print(f"  Processed {i+1}/{len(requests)} requests")

    # Write and verify
    write_output(results)
    errors = verify_output(results, requests)
    if errors:
        print(f"\n  ⚠️  {len(errors)} verification errors:")
        for err in errors[:10]:
            print(f"    {err}")
    else:
        print("  ✅ All verification checks passed!")
```

---

## Verification Checklist

- [ ] All 250 requests produce valid output rows
- [ ] 0 verification errors
- [ ] Every `affordability_status` is a valid enum value
- [ ] Every `recommended_payment_method` is a valid enum value
- [ ] `affordable_now` rows have `earliest_date == request_date`
- [ ] `partial_payment` rows have exactly 2 payments summing to `requested_amount`
- [ ] Spending changes only target flexible/stoppable events
- [ ] Maximum 3 spending changes per request

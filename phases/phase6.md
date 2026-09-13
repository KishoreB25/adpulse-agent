# Phase 6: Plan Generation & Ranking

## Objective
Generate all feasible payment plans for each request and rank them according to the problem's tie-breaking rules. This phase evaluates full payment, partial payment, installments, and wait options.

---

## What We Build in This Phase

1. **`code/plan_generator.py`** — Generate all candidate plans
2. **`code/plan_ranker.py`** — Rank plans by the prescribed criteria

---

## Plan Types Recap

| Plan Type | When to Use | Constraints |
|---|---|---|
| `full_payment` | User can pay full amount today | Must be in `payment_methods_user_will_consider` |
| `partial_payment` | Pay part today, rest later | `allows_partial_payment=true`, user accepts it, `0 < safe < requested` |
| `installments` | Split per supplier schedule | Must match a supplied `payment_option`, within `max_installment_months` |
| `wait` | Pay full amount on a future date | Full payment becomes safe later, user accepts `full_payment` |
| `not_recommended` | No safe plan exists | Fallback when nothing works |

## Ranking Rules (in priority order)

1. ✅ Completes the full request by `desired_completion_date`
2. ✅ Requires no spending changes
3. 💰 Minimizes total amount paid (lower financing fees)
4. ⏰ Starts payment earlier
5. 📊 Uses fewer payments
6. 🔢 Lowest `payment_option_id` as final tiebreaker

---

## Agent Instructions

### Step 6.1: Create `code/plan_generator.py`

```python
"""Generate all candidate payment plans for a request."""
from datetime import date, timedelta
from dataclasses import dataclass, field
from typing import Optional
from code.models import Request, FinancialProfile, PaymentOption, FinancialEvent
from code.forecaster import BalanceForecaster


@dataclass
class PaymentPlan:
    """A candidate payment plan."""
    method: str  # full_payment, partial_payment, installments, wait, not_recommended
    payments: list[tuple[date, float]] = field(default_factory=list)  # (date, amount)
    total_payable: float = 0.0
    payment_option_id: Optional[str] = None  # for installments
    spending_changes: list[dict] = field(default_factory=list)
    completes_by_deadline: bool = False
    earliest_full_payment_date: Optional[date] = None
    amount_safe_to_pay: float = 0.0

    @property
    def payment_plan_str(self) -> str:
        if not self.payments:
            return "none"
        return "|".join(f"{d.isoformat()}:{amt}" for d, amt in self.payments)

    @property
    def first_payment_date(self) -> Optional[date]:
        return self.payments[0][0] if self.payments else None

    @property
    def num_payments(self) -> int:
        return len(self.payments)


class PlanGenerator:
    """Generate all feasible payment plans."""

    def __init__(self, forecaster: BalanceForecaster):
        self.forecaster = forecaster

    def generate_plans(
        self,
        request: Request,
        profile: FinancialProfile,
        processed_events: list[FinancialEvent],
        payment_options: list[PaymentOption],
        amount_safe: float,
        earliest_full_date: Optional[date],
    ) -> list[PaymentPlan]:
        """Generate all candidate plans for a request."""
        plans = []
        accepted_methods = set(profile.payment_methods_user_will_consider)

        # Plan A: Full payment today
        if "full_payment" in accepted_methods:
            plan = self._try_full_payment(
                request, profile, processed_events, amount_safe, earliest_full_date
            )
            if plan:
                plans.append(plan)

        # Plan B: Installments (from supplier options)
        if "installments" in accepted_methods:
            installment_plans = self._try_installments(
                request, profile, processed_events, payment_options,
                amount_safe, earliest_full_date,
            )
            plans.extend(installment_plans)

        # Plan C: Partial payment
        if "partial_payment" in accepted_methods and request.allows_partial_payment:
            plan = self._try_partial_payment(
                request, profile, processed_events, amount_safe, earliest_full_date
            )
            if plan:
                plans.append(plan)

        # Plan D: Wait (pay full amount later)
        if "full_payment" in accepted_methods and earliest_full_date:
            plan = self._try_wait(
                request, profile, processed_events, amount_safe, earliest_full_date
            )
            if plan:
                plans.append(plan)

        # If no plans, add not_recommended
        if not plans:
            plans.append(PaymentPlan(
                method="not_recommended",
                payments=[],
                total_payable=0,
                completes_by_deadline=False,
                earliest_full_payment_date=earliest_full_date,
                amount_safe_to_pay=amount_safe,
            ))

        return plans

    def _try_full_payment(
        self, request, profile, events, amount_safe, earliest_full_date
    ) -> Optional[PaymentPlan]:
        """Try paying the full amount on request_date."""
        if amount_safe >= request.requested_amount:
            return PaymentPlan(
                method="full_payment",
                payments=[(request.request_date, request.requested_amount)],
                total_payable=request.requested_amount,
                completes_by_deadline=True,
                earliest_full_payment_date=request.request_date,
                amount_safe_to_pay=amount_safe,
            )
        return None

    def _try_installments(
        self, request, profile, events, payment_options, amount_safe, earliest_full_date
    ) -> list[PaymentPlan]:
        """Try each installment option from payment_options."""
        plans = []

        installment_options = [
            opt for opt in payment_options
            if opt.payment_method == "installments"
        ]

        for opt in installment_options:
            # Check max_installment_months constraint
            if profile.max_installment_months:
                duration_months = (opt.number_of_payments * (opt.payment_frequency_days or 30)) / 30
                if duration_months > profile.max_installment_months:
                    continue

            # Build the payment schedule
            payments = []
            current_date = opt.first_payment_date
            for i in range(opt.number_of_payments):
                payments.append((current_date, opt.payment_amount))
                if opt.payment_frequency_days and i < opt.number_of_payments - 1:
                    current_date = current_date + timedelta(days=opt.payment_frequency_days)

            # Check if all payments complete by deadline
            last_payment_date = payments[-1][0] if payments else None
            completes = last_payment_date and last_payment_date <= request.desired_completion_date

            # Check if each payment is safe using the forecaster
            # (simplified check: is the first payment safe?)
            first_amount = payments[0][1] if payments else 0
            is_safe = self._verify_plan_safety(
                profile, events, request.request_date, payments
            )

            if is_safe:
                plans.append(PaymentPlan(
                    method="installments",
                    payments=payments,
                    total_payable=opt.total_payable_amount,
                    payment_option_id=opt.payment_option_id,
                    completes_by_deadline=completes,
                    earliest_full_payment_date=earliest_full_date,
                    amount_safe_to_pay=amount_safe,
                ))

        return plans

    def _try_partial_payment(
        self, request, profile, events, amount_safe, earliest_full_date
    ) -> Optional[PaymentPlan]:
        """
        Try partial payment: pay amount_safe today, rest on earliest_full_date.
        Requirements:
        - allows_partial_payment = true (checked before calling)
        - 0 < amount_safe < requested_amount
        - earliest_full_date <= desired_completion_date
        - Exactly 2 payments summing to requested_amount
        """
        if amount_safe <= 0 or amount_safe >= request.requested_amount:
            return None
        if not earliest_full_date:
            return None
        if earliest_full_date > request.desired_completion_date:
            return None

        remainder = round(request.requested_amount - amount_safe, 2)

        return PaymentPlan(
            method="partial_payment",
            payments=[
                (request.request_date, amount_safe),
                (earliest_full_date, remainder),
            ],
            total_payable=request.requested_amount,
            completes_by_deadline=True,
            earliest_full_payment_date=earliest_full_date,
            amount_safe_to_pay=amount_safe,
        )

    def _try_wait(
        self, request, profile, events, amount_safe, earliest_full_date
    ) -> Optional[PaymentPlan]:
        """Try waiting until earliest_full_date to pay in full."""
        if not earliest_full_date:
            return None
        if earliest_full_date <= request.request_date:
            return None  # Can pay now, not a "wait"

        return PaymentPlan(
            method="wait",
            payments=[(earliest_full_date, request.requested_amount)],
            total_payable=request.requested_amount,
            completes_by_deadline=earliest_full_date <= request.desired_completion_date,
            earliest_full_payment_date=earliest_full_date,
            amount_safe_to_pay=amount_safe,
        )

    def _verify_plan_safety(
        self, profile, events, request_date, payments
    ) -> bool:
        """Verify that all payments in a plan maintain the minimum balance."""
        # For a rigorous check, simulate the forecast with all payments applied
        total_additional = sum(amt for _, amt in payments)
        forecast = self.forecaster.forecast(
            profile, events, request_date,
            additional_payment=total_additional,
        )
        return forecast.min_projected_balance >= profile.minimum_balance_to_keep
```

### Step 6.2: Create `code/plan_ranker.py`

```python
"""Rank payment plans according to the specified criteria."""
from code.plan_generator import PaymentPlan


def rank_plans(plans: list[PaymentPlan]) -> list[PaymentPlan]:
    """
    Rank plans by (in priority order):
    1. Completes by deadline (True > False)
    2. No spending changes needed (fewer is better)
    3. Minimum total payable amount
    4. Earlier first payment date
    5. Fewer payments
    6. Lowest payment_option_id (as string sort)
    """
    def sort_key(plan: PaymentPlan):
        return (
            not plan.completes_by_deadline,       # True first (not True = False, sorts first)
            len(plan.spending_changes),            # Fewer changes first
            plan.total_payable,                    # Lower cost first
            plan.first_payment_date or "9999-12-31",  # Earlier first
            plan.num_payments,                     # Fewer payments first
            plan.payment_option_id or "zzz",       # Lowest ID first
        )

    return sorted(plans, key=sort_key)


def select_best_plan(plans: list[PaymentPlan]) -> PaymentPlan:
    """Select the best plan after ranking."""
    ranked = rank_plans(plans)
    return ranked[0]
```

---

## Integration Flow

```python
# In main.py for each request:
from code.plan_generator import PlanGenerator
from code.plan_ranker import select_best_plan

gen = PlanGenerator(forecaster)
req_options = [o for o in payment_options if o.request_id == req.request_id]
plans = gen.generate_plans(req, profile, processed, req_options, amount_safe, earliest)
best = select_best_plan(plans)
```

---

## Verification Against Samples

| request_id | Expected Method | Expected Plan |
|---|---|---|
| request_01 | full_payment | 2024-03-03:25256 |
| request_02 | installments | 2025-08-08:15952906.67\|2025-09-07:15952906.67\|2025-10-07:15952906.67 |
| request_03 | wait | 2019-11-15:5491000 |
| request_05 | not_recommended | none |
| request_19 | partial_payment | 2024-09-04:28820\|2024-09-15:10840 |

- [ ] All 5 method types appear correctly in at least one sample
- [ ] Installment plans match supplied payment options exactly
- [ ] Partial payment has exactly 2 payments summing to requested_amount
- [ ] Wait plans have a single future payment

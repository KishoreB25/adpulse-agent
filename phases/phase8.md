# Phase 8: Validation, Scoring, Packaging & Submission

## Objective
Validate the solution against the 25 sample requests, generate the token usage report, package the code as `code.zip`, and prepare for submission.

---

## What We Build in This Phase

1. **`code/scorer.py`** — Score output against sample ground truth
2. **`code/evaluation/usage_report.md`** — Token usage summary
3. **`code.zip`** — Packaged solution for submission
4. Final output verification and submission checklist

---

## Agent Instructions

### Step 8.1: Create `code/scorer.py`

```python
"""Score output against sample ground truth."""
import csv
from datetime import date
from code.config import SAMPLE_REQUESTS_CSV
from code.models import OutputRow


def load_ground_truth() -> dict[str, dict]:
    """Load sample_requests.csv as ground truth."""
    with open(SAMPLE_REQUESTS_CSV, "r", encoding="utf-8") as f:
        return {row["request_id"]: row for row in csv.DictReader(f)}


def score_against_samples(results: list[OutputRow]) -> dict:
    """
    Score our output against the 25 sample requests.
    Returns detailed comparison and overall accuracy.
    """
    truth = load_ground_truth()
    our_map = {r.request_id: r for r in results}

    total = 0
    correct_status = 0
    correct_method = 0
    correct_plan = 0
    amount_errors = []
    date_matches = 0
    date_total = 0
    details = []

    for rid, gt in truth.items():
        if rid not in our_map:
            continue
        total += 1
        ours = our_map[rid]

        # Status match
        status_match = ours.affordability_status == gt["affordability_status"]
        if status_match:
            correct_status += 1

        # Method match
        method_match = ours.recommended_payment_method == gt["recommended_payment_method"]
        if method_match:
            correct_method += 1

        # Amount error
        gt_amount = float(gt["amount_safe_to_pay"])
        our_amount = ours.amount_safe_to_pay
        if gt_amount > 0:
            pct_error = abs(our_amount - gt_amount) / gt_amount * 100
        else:
            pct_error = 0 if our_amount == 0 else 100
        amount_errors.append(pct_error)

        # Plan match
        plan_match = ours.payment_plan == gt["payment_plan"]
        if plan_match:
            correct_plan += 1

        # Earliest date match
        gt_date = gt["earliest_date_for_full_payment"]
        our_date = ours.earliest_date_for_full_payment
        if gt_date or our_date:
            date_total += 1
            if gt_date == our_date:
                date_matches += 1

        details.append({
            "request_id": rid,
            "status": "✅" if status_match else "❌",
            "method": "✅" if method_match else "❌",
            "amount_error": f"{pct_error:.1f}%",
            "plan": "✅" if plan_match else "❌",
            "gt_status": gt["affordability_status"],
            "our_status": ours.affordability_status,
            "gt_method": gt["recommended_payment_method"],
            "our_method": ours.recommended_payment_method,
            "gt_amount": gt_amount,
            "our_amount": our_amount,
        })

    avg_amount_error = sum(amount_errors) / len(amount_errors) if amount_errors else 0

    report = {
        "total_samples": total,
        "status_accuracy": correct_status / total * 100 if total else 0,
        "method_accuracy": correct_method / total * 100 if total else 0,
        "plan_accuracy": correct_plan / total * 100 if total else 0,
        "avg_amount_error_pct": avg_amount_error,
        "date_accuracy": date_matches / date_total * 100 if date_total else 0,
        "details": details,
    }

    return report


def print_score_report(report: dict):
    """Pretty-print the scoring report."""
    print("\n" + "=" * 70)
    print("  SCORING REPORT — Against 25 Sample Requests")
    print("=" * 70)
    print(f"  Affordability Status Accuracy:  {report['status_accuracy']:.0f}%")
    print(f"  Payment Method Accuracy:        {report['method_accuracy']:.0f}%")
    print(f"  Payment Plan Accuracy:          {report['plan_accuracy']:.0f}%")
    print(f"  Average Amount Error:           {report['avg_amount_error_pct']:.1f}%")
    print(f"  Earliest Date Accuracy:         {report['date_accuracy']:.0f}%")
    print("-" * 70)

    for d in report["details"]:
        status_icon = d["status"]
        method_icon = d["method"]
        print(
            f"  {d['request_id']:12} "
            f"Status: {status_icon} ({d['our_status']:20} vs {d['gt_status']:20}) "
            f"Method: {method_icon} "
            f"Amount: {d['our_amount']:>12.2f} vs {d['gt_amount']:>12.2f} ({d['amount_error']})"
        )
    print("=" * 70)
```

### Step 8.2: Generate Token Usage Report

After running the full pipeline, generate `code/evaluation/usage_report.md`:

```python
def generate_usage_report(llm_client, num_requests: int):
    """Generate evaluation/usage_report.md from LLM client stats."""
    usage = llm_client.get_usage_report()

    # Estimate costs based on provider
    if usage["provider"] == "google":
        # Gemini Flash pricing (approximate)
        input_cost_per_1k = 0.00001  # Very cheap
        output_cost_per_1k = 0.00004
    elif usage["provider"] == "openai":
        input_cost_per_1k = 0.005
        output_cost_per_1k = 0.015
    elif usage["provider"] == "anthropic":
        input_cost_per_1k = 0.003
        output_cost_per_1k = 0.015
    else:
        input_cost_per_1k = 0.01
        output_cost_per_1k = 0.03

    total_input = usage["total_input_tokens"]
    total_output = usage["total_output_tokens"]
    total_cost = (total_input / 1000 * input_cost_per_1k +
                  total_output / 1000 * output_cost_per_1k)
    per_request_cost = total_cost / num_requests if num_requests else 0

    report = f"""# Token Usage Report

## Model Information

| Field | Value |
|---|---|
| Provider | {usage['provider']} |
| Vision Model | {usage['vision_model']} |
| Text Model | {usage['text_model']} |

## Usage Summary

| Metric | Value |
|---|---|
| Total API Calls | {usage['total_calls']} |
| Total Input Tokens | {total_input:,} |
| Total Output Tokens | {total_output:,} |
| Total Tokens | {usage['total_tokens']:,} |
| Average Tokens per Request | {usage['total_tokens'] / num_requests if num_requests else 0:,.0f} |

## Cost Estimate

| Metric | Value |
|---|---|
| Estimated Total Cost | ${total_cost:.4f} |
| Estimated Cost per Request | ${per_request_cost:.6f} |

## Breakdown by Phase

| Phase | Calls | Purpose |
|---|---|---|
| Phase 2: Image Extraction | 16 | Extract amounts from PNG documents |
| Phase 3: Message Parsing | ~215 | Parse financial message effects |
| **Total** | **{usage['total_calls']}** | |

## Notes

- LLM calls are limited to Phases 2 (image extraction) and 3 (message parsing)
- All financial computation (Phases 4-7) is deterministic Python with zero LLM calls
- Results are cached in `code/cache/` for reproducibility
- No API keys or credentials are included in this report
"""

    report_path = Path(__file__).resolve().parent / "evaluation" / "usage_report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"  Written usage report to {report_path}")
```

### Step 8.3: Package `code.zip`

```python
import zipfile
import os

def create_code_zip():
    """Create code.zip for submission."""
    zip_path = Path(__file__).resolve().parent.parent / "code.zip"
    code_dir = Path(__file__).resolve().parent

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(code_dir):
            # Skip cache and __pycache__
            dirs[:] = [d for d in dirs if d not in ("cache", "__pycache__", ".git")]
            for file in files:
                if file.endswith((".pyc", ".pyo")):
                    continue
                filepath = Path(root) / file
                arcname = filepath.relative_to(code_dir.parent)
                zf.write(filepath, arcname)

        # Include .env.example and requirements.txt
        for extra in ["requirements.txt", ".env.example", "README.md"]:
            extra_path = code_dir.parent / extra
            if extra_path.exists():
                zf.write(extra_path, extra)

    print(f"  Created {zip_path} ({zip_path.stat().st_size / 1024:.1f} KB)")
```

### Step 8.4: Final Integration in `main.py`

```python
    # Phase 8: Score, verify, package
    print("\n[Phase 8] Scoring and packaging...")

    # Score against samples
    from code.scorer import score_against_samples, print_score_report
    report = score_against_samples(results)
    print_score_report(report)

    # Generate usage report
    generate_usage_report(llm_client, len(requests))

    # Create code.zip
    create_code_zip()

    elapsed = time.time() - start_time
    print(f"\n✅ Done in {elapsed:.1f}s")
    print(f"   Output: {OUTPUT_FILE}")
    print(f"   Score: Status={report['status_accuracy']:.0f}%, "
          f"Method={report['method_accuracy']:.0f}%, "
          f"Amount Error={report['avg_amount_error_pct']:.1f}%")
```

---

## Pre-Submission Checklist

### Output Validation
- [ ] `output.csv` exists at repo root
- [ ] Has exactly 250 data rows + 1 header
- [ ] Columns are in exact required order
- [ ] Every `request_id` from `dataset/requests.csv` is present
- [ ] Every `amount_safe_to_pay` satisfies `0 <= value <= requested_amount`
- [ ] Every `affordability_status` is one of the 4 valid values
- [ ] Every `recommended_payment_method` is one of the 5 valid values
- [ ] Installment plans match a supplied payment option
- [ ] Partial payment plans have exactly 2 payments summing to `requested_amount`
- [ ] Spending changes target only flexible/stoppable events (max 3)

### Files to Submit
- [ ] `output.csv` — 250 predictions
- [ ] `code.zip` — contains:
  - [ ] `code/main.py` and all modules
  - [ ] `code/evaluation/usage_report.md`
  - [ ] `requirements.txt`
  - [ ] `.env.example` (NOT `.env` with actual keys)
  - [ ] `README.md` with run instructions
- [ ] `chat_transcript` — `log.txt` from repo root

### Submission URL
https://www.hackerrank.com/contests/hackerrank-orchestrate-september26/challenges/buy-or-wait/submission

### Quick Verification Commands

```bash
# Check output row count
python -c "import csv; r=list(csv.DictReader(open('output.csv'))); print(f'Rows: {len(r)}')"

# Check all request_ids present
python -c "
import csv
reqs = {r['request_id'] for r in csv.DictReader(open('dataset/requests.csv'))}
outs = {r['request_id'] for r in csv.DictReader(open('output.csv'))}
missing = reqs - outs
extra = outs - reqs
print(f'Missing: {len(missing)}', missing if missing else '')
print(f'Extra: {len(extra)}', extra if extra else '')
"

# Check value ranges
python -c "
import csv
reqs = {r['request_id']: float(r['requested_amount']) for r in csv.DictReader(open('dataset/requests.csv'))}
errors = 0
for r in csv.DictReader(open('output.csv')):
    amt = float(r['amount_safe_to_pay'])
    req_amt = reqs[r['request_id']]
    if amt < 0 or amt > req_amt:
        print(f'  ERROR: {r[\"request_id\"]}: {amt} not in [0, {req_amt}]')
        errors += 1
print(f'Amount range errors: {errors}')
"

# Run full solution
python code/main.py
```

---

## Sample Scoring Targets

| Metric | Target | Stretch Goal |
|---|---|---|
| Status accuracy | ≥ 80% (20/25) | ≥ 92% (23/25) |
| Method accuracy | ≥ 76% (19/25) | ≥ 88% (22/25) |
| Amount error | ≤ 15% avg | ≤ 5% avg |
| Date accuracy | ≥ 70% | ≥ 85% |

If scores are below targets, iterate on:
1. Recurrence detection (Phase 4)
2. Balance forecast accuracy (Phase 5)
3. Plan ranking logic (Phase 6)
4. Message parsing quality (Phase 3)

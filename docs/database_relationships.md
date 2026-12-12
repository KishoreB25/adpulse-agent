# Database Relationships & Temporal Semantics

## Verified Joins (0 Orphan Keys)

```text
marketing_requests.case_id ──▶ case_scopes.case_id (1:N; 45 peer scopes have case_id IS NULL)
marketing_requests.campaign_id ──▶ ads.campaign_id (1:N) + dataset/campaign_briefs/*.md

case_scopes.scope_id ──▶ delivery_report.scope_id (1:N)
ads.ad_id            ──▶ delivery_report.ad_id    (1:N)

case_scopes.scope_id + ads.ad_id ──▶ ad_limits.(scope_id, ad_id) (1:N time-versioned)

delivery_report.delivery_id ──▶ outcome_reports.delivery_id       (1:N snapshots by reported_on)
delivery_report.delivery_id ──▶ secondary_reports.delivery_id     (1:N snapshots by reported_on)
delivery_report.delivery_id ──▶ ab_tests.delivery_id              (1:N; arm_id groups deliveries)
delivery_report.delivery_id ──▶ video_segment_metrics.delivery_id (1:N by segment_start_ms)
```

## Critical Aggregation & `as_of` Rules

1. **Snapshot Deduplication (Prevent Double-Counting):**
   - `outcome_reports` has 4,571 rows for 4,402 `(delivery_id, event, stage)` keys.
   - `secondary_reports` has 2,193 rows for 2,116 `(delivery_id, metric)` keys.
   - `ad_limits` has 792 rows for 424 `(scope_id, ad_id)` keys.
   - **Rule:** Always filter `reported_on <= as_of` (and `effective_on <= as_of` for `ad_limits`), then select the **latest** record per natural key rather than summing across snapshots.
2. **Delivery Cutoff:** Filter `delivery_report.delivery_date <= as_of`.
3. **A/B & Video Cutoffs:** Filter `ab_tests.reported_on <= as_of` and `video_segment_metrics.reported_on <= as_of`.
4. **Pending vs. Measured Zero:**
   - In `outcome_reports`, `count IS NULL` (62 rows, all with `settles_on IS NOT NULL`) means **pending**, never `0`.
   - In `secondary_reports`, `numerator IS NULL` (77 rows, all with `settles_on IS NOT NULL`) means **pending**, never `0`.

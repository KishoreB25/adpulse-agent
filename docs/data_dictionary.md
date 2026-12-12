# Data Dictionary

## CSV Inputs and Outputs

| File | Rows | Key Columns / Notes |
| --- | --- | --- |
| `dataset/marketing_requests.csv` | 500 | `case_id` (unique), `campaign_id` (30 distinct), `question`, `as_of` (2026-01-13..2026-12-20), `decision_deadline`, `budget_usd`, `objective` (`cost_per_outcome`: 418, `net_value`: 52, `max_confirmed_outcomes`: 30), `success_event`, `outcome_value_usd` (36 non-empty), `incentive_cost_usd` (10 non-empty), `secondary_metric` (33 distinct), `secondary_operator` (`<=`, `>=`), `secondary_limit_pct` |
| `dataset/sample_marketing_requests.csv` | 37 | Same schema as `marketing_requests.csv`; disjoint `case_id`s from scored set (`cost_per_outcome`: 34, `net_value`: 2, `max_confirmed_outcomes`: 1) |
| `dataset/sample_output.csv` | 37 | Worked reference plans matching `output.csv` schema |
| `dataset/output.csv` | 0 | Header-only template for submission |

## SQLite Tables

- `ads.sqlite` -> `ads` (221 rows): `ad_id` (PK), `campaign_id`, `ad_copy`, `cta`, `media_path` (newline-separated for multi-image carousels), `ad_source` (`campaign` or peer), `brand`
- `case_scopes.sqlite` -> `case_scopes` (1,239 rows): `scope_id` (PK), `case_id` (nullable; 45 null rows are peer/benchmark scopes), `country`, `region`, `audience`, `platform`, `channel`, `device`, `os`, `language`, `age_band`, `eligible` (0/1/NULL), `max_spend_usd` (REAL/NULL)
- `ad_limits.sqlite` -> `ad_limits` (792 rows): `limit_id` (PK), `scope_id`, `ad_id`, `max_spend_usd`, `remaining_capacity`, `effective_on`, `reported_on`, `reason` (multiple time-versioned rows per `(scope_id, ad_id)` — 424 distinct pairs)
- `delivery_report.sqlite` -> `delivery_report` (2,155 rows): `delivery_id` (PK), `scope_id`, `delivery_date`, `impressions`, `clicks`, `interactions`, `video_starts`, `spend_usd`, `ad_id`
- `outcome_reports.sqlite` -> `outcome_reports` (4,571 rows): `report_id` (PK), `delivery_id`, `event`, `stage` (`funnel` or `outcome`), `count` (NULL when pending; 62 rows), `reported_on`, `settles_on` (non-NULL when pending; 62 rows), `measurement_definition` (multiple snapshots per `(delivery_id, event, stage)` — 4,402 distinct)
- `secondary_reports.sqlite` -> `secondary_reports` (2,193 rows): `report_id` (PK), `delivery_id`, `metric`, `numerator` (NULL when pending; 77 rows), `denominator` (0 nulls), `window_days`, `reported_on`, `settles_on` (non-NULL when pending; 77 rows) (multiple snapshots per `(delivery_id, metric)` — 2,116 distinct)
- `ab_tests.sqlite` -> `ab_tests` (210 rows): `(comparison_id, arm_id, delivery_id)` (composite PK), `assignment_method`, `changed_element`, `held_fixed`, `reported_on`
- `video_segment_metrics.sqlite` -> `video_segment_metrics` (594 rows): `segment_report_id` (PK), `delivery_id`, `segment_start_ms`, `segment_end_ms`, `playbacks_at_start`, `playbacks_at_end`, `cta_clicks`, `reported_on`

# Phase 1 — Data Access and Evidence Retrieval

## Objective

Implement a reliable data layer that retrieves the right campaign, scope, ad, performance, outcome, secondary-metric, limit, experiment and creative records for a request. Every returned fact must retain provenance and obey the request's `as_of` cutoff.

## Dependencies

Phase 0 must pass. Use only verified schemas and relationships documented in `docs/`.

## Workflow

1. Establish the project runtime, dependency management, configuration and logging conventions. Add a safe `.env.example`; never commit credentials.
2. Create a read-only SQLite repository layer with explicit connection lifecycle, parameterized SQL and predictable error handling.
3. Define typed domain models for request, campaign brief, scope, ad, delivery record, outcome, secondary metric, ad limit, A/B test, creative and evidence reference.
4. Implement retrieval functions around verified data relationships. Candidate interfaces:
   - `get_campaign_brief(campaign_id)`
   - `get_eligible_scopes(campaign_id, as_of)`
   - `get_ads_for_scopes(scope_ids, as_of)`
   - `get_delivery_performance(entity_ids, as_of)`
   - `get_outcome_reports(entity_ids, as_of)`
   - `get_secondary_metrics(entity_ids, as_of)`
   - `get_ad_limits(entity_ids, as_of)`
   - `get_ab_tests(campaign_id, as_of)`
   - `get_creative_metadata(entity_ids)`
   - `get_video_segment_metrics(creative_ids, as_of)`
5. Apply temporal filtering consistently. A record published, observed or available after `as_of` must not leak into the evidence bundle. Distinguish event time, report time, ingestion/publication time and effective date where the schema provides them.
6. Return evidence objects with source database/table, primary key or stable record ID, relevant timestamps and the fields used in reasoning.
7. Separate missing, pending, unavailable, partial, stale and measured-zero data. Never collapse these states into the same numeric value.
8. Add a request-scoped evidence bundle builder that retrieves only relevant records and avoids unrelated campaign data.
9. Add structured logs for retrieval decisions, row counts, filtering and errors. Do not log secrets or unnecessarily dump personal/sensitive data.

## Tests

- `tests/data/test_repository_reads.py`: each repository method reads expected records from a small temporary fixture database.
- `tests/data/test_parameterized_queries.py`: malicious-looking input values are treated as data; SQL is not concatenated from user strings.
- `tests/data/test_as_of_filtering.py`: records after the cutoff are excluded; boundary timestamps behave correctly.
- `tests/data/test_evidence_provenance.py`: every returned fact has a stable source reference and timestamp metadata where available.
- `tests/data/test_missing_vs_zero.py`: pending, null, unavailable and measured-zero states remain distinct.
- `tests/data/test_join_cardinality.py`: one-to-many joins do not silently multiply spend, conversions or outcome counts.
- Integration smoke test: retrieve evidence for representative requests from different campaigns and objectives.

## Expected outcomes

- Reusable typed data-access layer.
- Request-scoped evidence bundle with provenance.
- Consistent as-of filtering.
- Explicit data-quality states and retrieval diagnostics.
- No allocation recommendation logic yet.

## Exit criteria

- All retrieval unit tests pass.
- Integration tests cover all verified source databases.
- No future-dated evidence is returned for historical requests.
- Aggregates are protected against duplicate-row inflation.
- Every evidence item can be traced to a real source record.

**Stop condition:** Do not proceed if source references are unstable, as-of filtering is inconsistent, or a join can inflate decision metrics.

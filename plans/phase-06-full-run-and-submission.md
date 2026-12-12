# Phase 6 — Full Run, Audit and Submission Packaging

## Objective

Run the validated agent on all 500 scored requests, audit the final CSV and package the required source code and agent-work artifacts without changing the challenge contract.

## Dependencies

Phases 0–5 must pass. Freeze the code/configuration used for the final run.

## Workflow

1. Confirm the exact scored input path and output path from the current challenge instructions. Do not overwrite source data or the sample output.
2. Record Git commit, dependency lockfile, runtime version, model/provider identifiers, prompt versions and non-secret configuration.
3. Run the full 500-case batch. Support resumability safely, keyed by case ID and input/config hash; never mix outputs from different code versions.
4. Capture structured logs and per-case diagnostics. Keep secrets and unnecessary raw media out of logs.
5. Validate the final CSV independently:
   - exact header and column order;
   - exactly one output row per required case;
   - no duplicate or missing case IDs;
   - valid JSON in every JSON column;
   - required null/empty/zero semantics;
   - allocation sum plus unallocated amount reconciles to the request budget within the specified currency precision;
   - every allocation is eligible and within its caps;
   - evidence references resolve;
   - as-of and secondary constraints pass.
6. Generate a concise evaluation summary and usage/cost report. Include failures and unresolved limitations rather than hiding them.
7. Inspect the final output manually across objective types, campaigns, edge cases, zero-allocation cases, pending evidence and creative/test recommendations.
8. Prepare the code archive according to `SUBMISSION.md`. Exclude virtual environments, caches, local databases not required by the submission, secrets and unrelated files.
9. Prepare `chat_transcript.zip` according to `agent_trace_instructions.md`: include the required log and actual supported agent session exports. Do not fabricate or reconstruct session logs.
10. Verify archive contents, file names, readability and checksums. Re-open the generated archives and inspect their listings before submission.
11. Produce a final manifest with artifact paths, sizes, hashes, commit SHA and validation results.
12. Do not submit or upload to an external challenge portal unless the user explicitly asks and confirms the final action.

## Tests and audit commands

- `tests/submission/test_exact_schema.py`
- `tests/submission/test_all_case_ids.py`
- `tests/submission/test_json_serialization.py`
- `tests/submission/test_budget_reconciliation.py`
- `tests/submission/test_allocation_eligibility.py`
- `tests/submission/test_evidence_integrity.py`
- `tests/submission/test_archive_contents.py`
- Full regression suite from Phase 5.
- Full-batch audit script that exits non-zero on any hard failure.

## Expected outcomes

- Final output CSV covering all 500 requests.
- Code archive matching the challenge packaging rules.
- Chat transcript archive containing genuine required logs/session exports.
- Evaluation summary, usage report and final artifact manifest.
- Reproducible record of the exact code/configuration used.

## Exit criteria

- All 500 requests are covered exactly once.
- Independent audit reports zero hard schema, arithmetic, eligibility, cap, date-cutoff or evidence-reference violations.
- Every remaining limitation is disclosed.
- Both archives pass integrity and contents checks.
- Final artifacts match the current submission instructions.

**Stop condition:** If any hard audit fails, do not label the output final and do not submit it. Fix the cause, rerun affected cases and repeat the full audit.

# Phase 0 — Repository and Dataset Reconnaissance

## Objective

Build a verified understanding of the challenge contract and every data source before implementing decision logic. The agent must know what each table/file represents, how records join, which timestamps control historical availability, and what evidence can support a budget decision.

## Inputs to inspect

- `AGENTS.md`
- `problem_statement.md`
- `dataset/output_json.md`
- `SUBMISSION.md`
- `agent_trace_instructions.md`
- `marketing_requests.csv` and `sample_marketing_requests.csv`
- `sample_output.csv` and blank output template
- All 30 campaign briefs
- SQLite databases under `dataset/`
- Creative/media assets under `dataset/media/`
- Existing code and evaluation directories

## Workflow

1. Read the challenge instructions and extract mandatory behavior, forbidden shortcuts, output schema, submission requirements and evaluation expectations.
2. Inventory files recursively. Record file types, sizes, row counts, encoding and missing/empty files. Do not assume a file is complete because its name looks authoritative.
3. Inspect every SQLite database using read-only connections:
   - list tables and views;
   - capture `PRAGMA table_info` for each table;
   - inspect indexes and foreign-key declarations;
   - count rows and nulls;
   - inspect representative records;
   - identify primary/foreign-key candidates and timestamp columns.
4. Verify joins empirically. Check key uniqueness, orphan rows, duplicate records and one-to-many relationships. Document joins that are inferred rather than declared.
5. Inspect CSV headers, data types, null distributions, distinct values and date ranges. Confirm all 500 scored cases and all 37 development examples are readable.
6. Read all campaign briefs and extract campaign objective, success event, metric definitions, guardrails, allowed channels/scopes, exclusions and campaign-specific caveats. Preserve source locations.
7. Inventory media assets by ID, type, dimensions/duration and associated campaign/ad/creative IDs where available. Generate contact sheets or metadata summaries where useful; do not infer visual content from filenames alone.
8. Inspect the worked sample output. Treat it as an example of the contract, not as permission to hardcode its answers.
9. Produce a data lineage map: request → campaign brief → eligible scope/ad → delivery/performance → outcome → secondary metric/guardrail → creative/test evidence.
10. Identify unresolved ambiguities and design a safe fallback for each. Do not resolve ambiguity by guessing.

## Suggested files to create

- `docs/data_dictionary.md`
- `docs/database_relationships.md`
- `docs/campaign_brief_summary.md`
- `docs/media_inventory.md`
- `docs/decision_contract.md`

## Tests and verification

Create or run:

- `tests/recon/test_csv_contract.py`: required columns, row counts, unique case IDs, parseable dates and valid enumerated objectives/operators.
- `tests/recon/test_database_inventory.py`: every database opens read-only; table/schema inventory is reproducible.
- `tests/recon/test_key_integrity.py`: documented join keys, uniqueness assumptions and orphan counts.
- `tests/recon/test_media_inventory.py`: all media files are discoverable and metadata extraction handles unsupported/corrupt files without crashing.
- Manual review: compare the documented output contract against `dataset/output_json.md` and sample output.

## Expected outcomes

- A source-of-truth map for every dataset and table.
- Verified schemas, joins, key cardinalities and timestamp semantics.
- Campaign-level objective and guardrail definitions with citations/paths to source files.
- Media inventory linked to available creative identifiers.
- Explicit list of unknowns and safe handling rules.
- No production allocation logic yet.

## Exit criteria

- All source files have been inventoried.
- Every SQLite database and table has a recorded schema and row count.
- Critical joins are validated against real records.
- The exact output schema and JSON semantics are documented.
- As-of / publication-time filtering rules are understood or explicitly flagged as unresolved.
- No unsupported assumptions remain hidden.

**Stop condition:** If a critical table cannot be read, a key relationship is unclear, or the output contract is ambiguous, document the blocker and resolve it before Phase 1.

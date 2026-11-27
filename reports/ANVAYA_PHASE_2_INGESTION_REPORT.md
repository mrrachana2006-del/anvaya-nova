# ANVAYA PHASE 2 INGESTION REPORT

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Source
- AGMARKNET / OGD India resource `9ef84268-d588-465a-a308-a864a43d0070`.
- API key present in backend environment; never logged or exposed to frontend.

## Runs executed (real API calls)
| Run | Trigger | Fetched | Inserted | Duplicates | Rejected | Failed requests | Latest observation | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | CLI dry-run | 14 | 0 | 0 | 0 | 0 | 2026-11-18 | success |
| 2 | CLI (first real) | 14 | 14 | 0 | 0 | 0 | 2026-11-18 | failed (NOT NULL arrivals — rolled back) |
| 3 | CLI (retry) | 14 | 0 | 0 | 0 | 0 | — | failed (code defect `flags`) |
| 4 | CLI (fixed) | 14 | 14 | 0 | 0 | 0 | 2026-11-18 | success |
| 5 | CLI (repeat) | 14 | 0 | 14 | 0 | 0 | 2026-11-18 | success |

Note: runs 2 and 3 were development failures. Both rolled back cleanly; the 50 pre-existing records were never modified. Final state is correct.

## Final database state
- `market_records`: 64 rows (50 historical + 14 new official observations).
- `market_ingestion_runs`: 5 rows with full statistics.
- 14 new rows carry `source_resource_id`, `retrieved_at`, and provenance fields.

## Repeatability
- Second identical run inserted 0 and reported 14 duplicates — safe repeated execution confirmed.

## Limitations
- No scheduler configured; ingestion is manual via CLI or admin API.
- Other crops not ingested in this session.
PY
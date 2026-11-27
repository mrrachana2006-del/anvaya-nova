# PHASE B — DATA VERIFICATION REPORT

**Project:** ANVAYA NOVA
**Database:** `backend/anvaya_nova.db` (SQLite)
**Alembic head:** `0014_industry_requirement_location`
**Verified on:** 2026-11-18

---

## 1. Purpose

This report answers one question: **what real data does Phase B actually have?** It separates
what exists from what does not, so no figure in the UI can be mistaken for real market data.

---

## 2. Live database contents (queried directly)

| Query | Result |
| --- | --- |
| `SELECT COUNT(*) FROM industries` | **1** |
| `SELECT COUNT(*) FROM industry_requirements` | **0** |
| `SELECT * FROM buyer_profiles` | 1 row: id 1, `[DEMO] Sample Processing Pvt Ltd`, approved, verified |
| `SELECT version_num FROM alembic_version` | `0014_industry_requirement_location` |
| `SELECT COUNT(*) FROM users` | 5 (1 admin, 2 demo, 2 self-registered farmers) |

The single industry row:

| Field | Value |
| --- | --- |
| id | 1 |
| industry_name | `[DEMO] Sample Tomato Processing Unit` |
| category | `vegetable_processing` |
| data_origin | `demonstration` |
| verification | `pending` |
| is_active | true |
| state / district | Karnataka / Mandya |
| city | not set |
| contact_phone | not set |
| processing_purpose | not set |
| pickup_available | not set |

There are **no** procurement requirements at all.

---

## 3. Column presence verification

`PRAGMA table_info` on the production database confirms the additive migrations applied:

```
industries:
id, buyer_id, industry_name, category, address_line, state, district, pin_code,
latitude, longitude, annual_capacity_mt, data_origin, verification, is_active,
created_at, updated_at,
description, city, contact_person, contact_phone, contact_email, website,
acceptable_defects, processing_purpose, pickup_available
```

All nine new columns exist and are nullable. `industry_requirements` likewise contains
`preferred_state`, `preferred_district`, `max_distance_km`, `processing_purpose`.

---

## 4. Data labels used in Phase B

| Label | Meaning in this module |
| --- | --- |
| `VERIFIED_REFERENCE` | Not used here. Requirements are buyer-declared, not official statistics. |
| `REAL_DATA` | A `user_registered` industry/facility created through a real buyer registration. **Currently none exist.** |
| `DEMONSTRATION` | A row with `data_origin = demonstration`. **Currently 1** (the `[DEMO]` facility). |
| `ESTIMATE` | Not used. Phase B never estimates a price or a yield. |
| `PENDING_VERIFICATION` | A `user_registered` row with `verification = pending`. **Currently none exist.** |

Everything visible in the directory today is `DEMONSTRATION`.

---

## 5. Anti-fabrication verification

Each control was checked against the running server, not just the code.

| Control | Verification | Result |
| --- | --- | --- |
| No fallback sample industries | `GET /api/v1/industries` returned `total = 1`, exactly the DB row | Pass |
| Demonstration rows are visibly labelled | Row has `is_demonstration = true`; UI renders a "Demonstration record" chip | Pass |
| Demonstration rows cannot be verified | `POST /industries/{id}/verify` on a demonstration row returns 400 with "Demonstration records cannot be verified as real facilities." | Pass (`test_demonstration_record_cannot_be_verified`) |
| No contact leakage for unverified records | `GET /industries/1/contact` → all contact fields null, note says details are withheld | Pass |
| No invented price | `industry_requirements` is empty, so no price exists anywhere | Pass |
| Match does not invent buyers | `POST /industries/match` as the demo farmer returned `0` results | Pass |
| Every match carries provenance | Each `MatchResult` includes `source`, `verification`, `data_origin`, `disclaimer` | Pass |

### Why the empty states are correct, not broken

- The directory is nearly empty because only a demonstration facility exists.
- Matching returns nothing because **no verified industry has published a requirement**.
- Requirement publishing is blocked for the demonstration facility by design.

These are honest states. Filling them with sample buyers, sample requirements or sample prices
would violate the project's data-integrity rules.

---

## 6. Verification of the evaluation database

| Concern | Finding |
| --- | --- |
| Tests mutate production data? | No. `backend/tests/conftest.py` builds an isolated temporary SQLite database per session. |
| Production DB modified by test runs? | No. Direct query after the full 212-test run still shows 1 industry, 0 requirements. |
| Migrations reversible? | Both migrations implement `downgrade` with `batch_alter_table` drop of exactly the added columns. |
| Destructive operations? | None. No `DROP TABLE`, no `DELETE`, no data reset in either migration. |

---

## 7. Data gaps the user should know about

1. **No real industry exists.** To populate the directory, register a buyer account
   (`/register/buyer`), approve it as an administrator, then verify the facility in the
   Verification queue tab.
2. **No requirement exists.** After verification, the buyer can publish a crop requirement from
   the "My industry" tab. Only then will matching produce results.
3. **Farmer coordinates are absent.** Farmer profiles store state/district but not latitude and
   longitude, so distance checks need the caller to supply coordinates. Until then, distance is
   reported as missing information.
4. **Demonstration facility has no contact data.** Even after an administrator decision it could
   not be verified, and its contact fields are empty anyway.

---

## 8. Reproducing this verification

```powershell
cd "C:\Users\Dell\New project folder"
& ".venv\Scripts\python.exe" -c "
import sqlite3
con = sqlite3.connect('backend/anvaya_nova.db')
cur = con.cursor()
print(cur.execute('SELECT COUNT(*) FROM industries').fetchone())
print(cur.execute('SELECT COUNT(*) FROM industry_requirements').fetchone())
print(cur.execute('SELECT id,industry_name,data_origin,verification FROM industries').fetchall())
"
```

API checks (server on `127.0.0.1:8000`):

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/industries | Select-Object total
Invoke-RestMethod http://127.0.0.1:8000/api/v1/industries/1/contact | Select-Object note
```

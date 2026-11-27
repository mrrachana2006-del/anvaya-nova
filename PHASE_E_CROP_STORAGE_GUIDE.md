# PHASE E — CROP STORAGE GUIDE (summary)

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

All 11 crops have a storage index entry. Tomato is the only crop with verified storage parameters
(ICAR-IIHR / CSIR-CFTRI) exposed via `/api/v1/post-harvest/crop_tomato` and
`/api/v1/post-harvest/crop_tomato/chilling-injury`. The other 10 crops carry qualitative
guidance (harvest maturity, handling, sorting, cleaning, drying/curing, packaging, ventilation,
transport, defects, loss prevention, storage facilities, lower-grade use) with temperature,
humidity and duration marked PENDING_VERIFICATION.

## Per-crop fields (all 11)
harvest_maturity_indicators, harvesting_method, sorting_and_grading, cleaning, drying_or_curing,
pre_cooling, recommended_packaging, storage_temperature, relative_humidity, ventilation,
storage_duration, handling_precautions, transportation, common_defects, loss_prevention,
storage_facilities, lower_grade_processing, source_name, source_url, collected_at,
provenance_type, verification_status, disclaimer, verified_protocol_available,
verified_protocol_endpoint.
PY
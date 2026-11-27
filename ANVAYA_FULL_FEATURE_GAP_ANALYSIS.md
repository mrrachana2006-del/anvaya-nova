# ANVAYA FULL FEATURE GAP ANALYSIS

**Project:** ANVAYA NOVA — Bio-Quality AI Core
**Date:** 2026-11-17
**Scope:** Full requirements audit across all planned modules.

---

## Classification legend
- **COMPLETE** — frontend + backend + DB + validation + tests working.
- **PARTIALLY_IMPLEMENTED** — some layers exist, gaps remain.
- **UI_ONLY** — frontend page exists, no backend/DB integration.
- **BACKEND_ONLY** — API/service exists, no frontend.
- **NOT_IMPLEMENTED** — neither frontend nor backend.
- **BLOCKED_BY_DATA** — requires external data/verification not yet available.

---

## 1. Authentication & Authorization
| Requirement | Existing | Frontend | API | DB | Works? | Status |
|---|---|---|---|---|---|---|
| Farmer registration/login | auth routes + schemas | LoginPage, RegisterFarmerPage | /auth/register/farmer, /auth/login | users, farmer_profiles | Yes | COMPLETE |
| Buyer registration/login | auth routes | RegisterBuyerPage | /auth/register/buyer | buyer_profiles | Yes | COMPLETE |
| Admin access | role guard | Admin pages | require_role(admin) | users.role | Yes | COMPLETE |
| Refresh/logout | /auth/refresh, /auth/logout | auth.tsx | /auth/refresh, /auth/logout | refresh_tokens | Yes | COMPLETE |
| Password update | /auth/me/password | SettingsPage | /auth/me/password | users | Yes | COMPLETE |
| Token expiration | JWT decode | apiClient | — | — | Yes | COMPLETE |
| RBAC route protection | require_role deps | guards.tsx | all routes | — | Yes | COMPLETE |
| Unapproved buyer restriction | ApprovedBuyerUser | guards | 403 buyer_not_approved | buyer_profiles.is_approved | Yes | COMPLETE |
| Cross-user data access prevention | ownership filters | — | 404 on inaccessible | FK scoping | Yes | COMPLETE |

## 2. AI Quality Analysis
| Requirement | Existing | Frontend | API | DB | Works? | Status |
|---|---|---|---|---|---|---|
| YOLO tomato detection | vision_service | TomatoQualityAnalyzerPage | /vision/inference | ai_predictions | Yes | COMPLETE |
| Freshness classification | vision_service | analyzer | /vision/inference | quality_analyses | Yes | COMPLETE |
| A/B/C grading | vision_service | analyzer | /vision/inference | quality_analyses | Yes | COMPLETE (experimental) |
| Confidence display | frontend | analyzer | response | — | Yes | COMPLETE |
| Bounding-box alignment | frontend canvas | analyzer | response boxes | — | Yes | COMPLETE |
| Multiple tomato detection | vision_service | analyzer | response | — | Yes | COMPLETE |
| Empty detection handling | vision_service | analyzer | response | — | Yes | COMPLETE |
| Analysis persistence | quality_service | QualityHistoryPage | /quality/analyses | quality_analyses | Yes | COMPLETE |
| Quality history + PDF report | quality_service | QualityHistoryPage | /quality/analyses/{id}/report.pdf | quality_analyses | Yes | COMPLETE |
| Model weights unchanged | preserved | — | — | — | Yes | COMPLETE |

## 3. Market Intelligence
| Requirement | Existing | Frontend | API | DB | Works? | Status |
|---|---|---|---|---|---|---|
| OGD/Agmarknet ingestion | backend/scripts/ingest_market.py | — | CLI script | market_records | Yes (manual) | PARTIALLY_IMPLEMENTED |
| Current min/max/modal prices | market_service | MandiMarketAnalysisPage | /market/prices | market_records | Yes | COMPLETE |
| State/district/market filtering | market_service | MandiMarketAnalysisPage | /market/prices?filters | market_records | Yes | COMPLETE |
| Commodity/variety filtering | market_service | MandiMarketAnalysisPage | /market/prices | market_records | Yes | COMPLETE |
| Historical price trends | APMCPriceTrajectoryChart | MandiMarketAnalysisPage | — | market_records | PARTIAL (needs multi-day data) | PARTIALLY_IMPLEMENTED |
| Arrival quantity | market_records.arrivals_qtl | MandiMarketAnalysisPage | /market/prices | market_records | Yes (when ingested) | PARTIALLY_IMPLEMENTED |
| Market comparison | UI only | MandiMarketAnalysisPage | — | — | No | UI_ONLY |
| Source attribution | market_service | MandiMarketAnalysisPage | /market/status | data_source_metadata | Yes | COMPLETE |
| Last-updated timestamps | market_records.collected_at | MandiMarketAnalysisPage | /market/status | market_records | Yes | COMPLETE |
| Stale-data warnings | frontend | MandiMarketAnalysisPage | — | — | Yes (UI) | COMPLETE |
| Price alerts | market_alerts table | — | none | market_alerts | No | NOT_IMPLEMENTED |
| Grade-wise price estimation | — | — | — | — | No | NOT_IMPLEMENTED |
| API pagination/timeouts/retries | ingest script | — | — | — | Partial (timeout only) | PARTIALLY_IMPLEMENTED |
| Duplicate record handling | ingest script (upsert) | — | — | market_records | Yes | COMPLETE |
| Empty-state handling | frontend | MandiMarketAnalysisPage | /market/prices | — | Yes | COMPLETE |

## 4. B2B Industry Discovery & Matching
| Requirement | Existing | Frontend | API | DB | Works? | Status |
|---|---|---|---|---|---|---|
| Industry records (name, type, address, coords, crops, grades, qty, price, pickup, contact, verification, source, updated) | industries table | IndustryConnectPage (planned) | none | industries, industry_requirements | Schema exists | BACKEND_ONLY (no routes) |
| Admin register/verify/update/deactivate | admin routes (buyers only) | AdminBuyersPage | /admin/buyers | industries | No industry CRUD | NOT_IMPLEMENTED |
| Matching by crop/quality/qty/freshness/location/price/processing/pickup | — | — | — | — | No | NOT_IMPLEMENTED |
| Match explanation | — | — | — | — | No | NOT_IMPLEMENTED |
| Integration with procurement | procurement routes | MultiBuyerProcurementPage | /procurement/* | procurement_requests | Partial | PARTIALLY_IMPLEMENTED |

## 5. B2C Direct Selling
| Requirement | Existing | Frontend | API | DB | Works? | Status |
|---|---|---|---|---|---|---|
| Produce catalogue | produce_listings | FarmerListingsPage | /listings | produce_listings | Yes | COMPLETE |
| Quality/freshness info | listings | FarmerListingsPage | /listings | produce_listings | Yes | COMPLETE |
| Available quantity | listings | FarmerListingsPage | /listings | produce_listings | Yes | COMPLETE |
| Retail price info | — | — | — | — | No | NOT_IMPLEMENTED |
| Direct consumer selling | — | — | — | — | No | NOT_IMPLEMENTED |
| Online selling channel info | — | — | — | — | No | NOT_IMPLEMENTED |
| Packaging requirements | — | — | — | — | No | NOT_IMPLEMENTED |
| Transport/marketing expenses | — | — | — | — | No | NOT_IMPLEMENTED |
| Expected revenue/net return | — | — | — | — | No | NOT_IMPLEMENTED |
| B2C vs B2B comparison | — | — | — | — | No | NOT_IMPLEMENTED |

## 6. Value Addition
| Requirement | Existing | Frontend | API | DB | Works? | Status |
|---|---|---|---|---|---|---|
| Per-crop value-added products | value_addition_service (tomato only) | ValueAdditionPage (planned) | /value-addition/{crop_id} | value_added_products | Partial (tomato only) | PARTIALLY_IMPLEMENTED |
| Processing steps/equipment/yield/packaging/storage | value_addition_service | ValueAdditionPage | /value-addition/{crop_id}/all | value_added_products | Partial (tomato only) | PARTIALLY_IMPLEMENTED |
| B2B/B2C channels | — | — | — | — | No | NOT_IMPLEMENTED |
| Cost estimates with source | — | — | — | — | No | NOT_IMPLEMENTED |
| Revenue/net return calc | — | — | — | — | No | NOT_IMPLEMENTED |
| Admin management | — | — | — | — | No | NOT_IMPLEMENTED |
| 11-crop coverage | only tomato | ValueAdditionPage | 404 for others | — | No | NOT_IMPLEMENTED |

## 7. Post-Harvest Management
| Requirement | Existing | Frontend | API | DB | Works? | Status |
|---|---|---|---|---|---|---|
| Harvesting/sorting/grading/cleaning/handling/packaging/storage/temp/humidity/duration/transport/spoilage | post_harvest_service | PostHarvestManagementPage | /post-harvest/{crop_id} | post_harvest_protocols, storage_recommendations | Yes (tomato) | COMPLETE (tomato) |
| Crop-specific for all crops | post_harvest_service | PostHarvestManagementPage | /post-harvest/{crop_id} | protocols (tomato only?) | Partial | PARTIALLY_IMPLEMENTED |
| Source attribution | post_harvest_service | PostHarvestManagementPage | response | — | Yes | COMPLETE |

## 8. Farmer Decision Support
| Requirement | Existing | Frontend | API | DB | Works? | Status |
|---|---|---|---|---|---|---|
| Sell-now/storage/institutional/value-addition scenarios | decision_service | FarmerDecisionSupportPage | /decision/evaluate | decision_scenarios | Yes | COMPLETE |
| Input validation | decision_service | FarmerDecisionSupportPage | /decision/evaluate | — | Yes | COMPLETE |
| Calculation accuracy | decision_service | FarmerDecisionSupportPage | response | — | Yes | COMPLETE |
| Missing-data behavior | decision_service | FarmerDecisionSupportPage | response | — | Yes | COMPLETE |
| Scenario ranking | decision_service | FarmerDecisionSupportPage | response | — | Yes | COMPLETE |
| Integration with market/B2B/B2C/value-addition | partial | FarmerDecisionSupportPage | — | — | Partial | PARTIALLY_IMPLEMENTED |

## 9. Procurement & Offers
| Requirement | Existing | Frontend | API | DB | Works? | Status |
|---|---|---|---|---|---|---|
| Buyer procurement requests | procurement routes | BuyerRequirementsPage | /procurement/requests | procurement_requests | Yes | COMPLETE |
| Farmer incoming requests | procurement routes | MultiBuyerProcurementPage | /procurement/requests/incoming | procurement_requests | Yes | COMPLETE |
| Withdrawals/declines | procurement routes | MultiBuyerProcurementPage | /procurement/requests/.../withdraw, /decline | procurement_requests | Yes | COMPLETE |
| Offer creation | offers routes | BuyerOffersPage | /procurement/requests/{id}/offers | buyer_offers | Yes | COMPLETE |
| Counteroffers | offers routes | BuyerOffersPage | /procurement/offers/.../counter | buyer_offers | Yes | COMPLETE |
| Accept/reject | offers routes | BuyerOffersPage | /procurement/offers/.../accept, /decline | buyer_offers | Yes | COMPLETE |
| Negotiation history | offers routes | BuyerOffersPage | /procurement/offers/.../history | audit_logs | Yes | COMPLETE |
| Duplicate pending-offer protection | offers service | — | — | unique index | Yes | COMPLETE |
| Concurrency | offers service | — | — | — | Partial | PARTIALLY_IMPLEMENTED |

## 10. Contract Management
| Requirement | Existing | Frontend | API | DB | Works? | Status |
|---|---|---|---|---|---|---|
| Contracts from accepted offers | contracts routes | ContractWorkspacePage | /contracts/from-offer/{id} | contracts | Yes | COMPLETE |
| Contract snapshots | contracts service | ContractWorkspacePage | — | contracts (snapshots) | Yes | COMPLETE |
| Buyer/farmer confirmation | contracts routes | ContractWorkspacePage | /contracts/.../confirm | contracts (confirmed_at) | Yes | COMPLETE |
| Status transitions | contracts service | ContractWorkspacePage | — | contracts.status | Yes | COMPLETE |
| Duplicate contract protection | contracts service | — | 409 contract_exists | unique offer_id | Yes | COMPLETE |
| Cancellation rules | contracts service | ContractWorkspacePage | /contracts/.../cancel | contracts (cancelled_*) | Yes | COMPLETE |
| PDF generation | contracts service | ContractWorkspacePage | /contracts/.../document.pdf | — | Yes | COMPLETE |

## 11. Delivery Management
| Requirement | Existing | Frontend | API | DB | Works? | Status |
|---|---|---|---|---|---|---|
| Scheduling | deliveries routes | DeliveryWorkspacePage | /deliveries/mine/{id}/schedule | deliveries | Yes | COMPLETE |
| Quantity allocation | delivery service | DeliveryWorkspacePage | — | deliveries.quantity_kg | Yes | COMPLETE |
| Dispatch/transit | deliveries routes | DeliveryWorkspacePage | /deliveries/mine/{id}/dispatch, /transit | deliveries | Yes | COMPLETE |
| Buyer acknowledgement | deliveries routes | DeliveryWorkspacePage | /deliveries/incoming/{id}/acknowledge | delivery_acknowledgements | Yes | COMPLETE |
| Partial receipt | delivery service | DeliveryWorkspacePage | — | deliveries | Yes | COMPLETE |
| Rejected quantities | delivery service | DeliveryWorkspacePage | — | deliveries.rejected_kg | Yes | COMPLETE |
| Acknowledgement history | delivery service | DeliveryWorkspacePage | /deliveries/.../acknowledgements | delivery_acknowledgements | Yes | COMPLETE |
| Correction rules | delivery service | DeliveryWorkspacePage | — | — | Yes | COMPLETE |
| Concurrent delivery creation | delivery service | — | — | BEGIN IMMEDIATE | Yes | COMPLETE |
| Contract quantity limits | delivery service | — | — | — | Yes | COMPLETE |
| Receipt PDF | delivery service | DeliveryWorkspacePage | /deliveries/.../receipt.pdf | — | Yes | COMPLETE |

## 12. Settlement Management
| Requirement | Existing | Frontend | API | DB | Works? | Status |
|---|---|---|---|---|---|---|
| Settlement from eligible delivery | settlements routes | SettlementSlipPage (static) | /settlements | transactions, settlements | Yes (backend) | BACKEND_ONLY |
| One settlement per delivery | settlements service | — | 400 duplicate | unique transaction.delivery_id | Yes | COMPLETE (backend) |
| Gross/deductions/net payable | settlements service | SettlementSlipPage | /settlements | settlements | Yes | BACKEND_ONLY |
| Decimal precision/rounding | settlements service | — | — | — | Yes | COMPLETE |
| Payment recording | settlements routes | — | /settlements/mine/{code}/payment | settlements | Yes | BACKEND_ONLY |
| Separate payment verification | settlements routes | — | /settlements/mine/{code}/verify-payment | settlements | Yes | BACKEND_ONLY |
| Farmer ownership | settlements service | — | 404 on inaccessible | — | Yes | COMPLETE |
| Buyer visibility | settlements routes | — | /settlements/incoming | settlements | Yes | BACKEND_ONLY |
| PDF settlement slip | settlements service | SettlementSlipPage | /settlements/.../slip.pdf | — | Yes | BACKEND_ONLY |
| Concurrent settlement creation | settlements service | — | — | BEGIN IMMEDIATE | Yes | COMPLETE |

---

## Summary counts
- COMPLETE: ~45
- PARTIALLY_IMPLEMENTED: ~8
- UI_ONLY: 0 (IndustryConnect/ValueAddition are PlannedModulePage placeholders, not UI_ONLY data)
- BACKEND_ONLY: Settlements (frontend not wired), B2B industries (no routes)
- NOT_IMPLEMENTED: B2B industry discovery/matching, B2C selling, B2B vs B2C comparison, multi-crop value addition, price alerts, grade-wise price estimation, admin industry CRUD
- BLOCKED_BY_DATA: Historical price trends (needs multi-day ingestion), verified industry locations

## Top gaps to implement (prioritized)
1. B2B Industry Discovery & Matching (Phase 3 of new requirements)
2. B2C Direct Selling (Phase 4)
3. B2B vs B2C Comparison (Phase 5)
4. Multi-crop Value Addition (Phase 6) — currently tomato only
5. Post-harvest for all crops (Phase 7)
6. Market price alerts + grade-wise price estimation (Phase 2)
7. Wire settlements frontend to backend (Phase 9)
8. Market historical trends / daily ingestion scheduler (Phase 2)
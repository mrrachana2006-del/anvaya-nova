/**
 * ANVAYA NOVA — Bio-Quality AI Core
 * Reusable FastAPI Client & TypeScript Interfaces
 * Base URL: http://127.0.0.1:8000
 */

import type {
  ContractListResponse,
  ContractRecord,
  DeliveryListResponse,
  DeliveryRecord,
  Offer,
  OfferCounterPayload,
  OfferCreatePayload,
  OfferHistoryResponse,
  OfferListResponse,
  ProcurementRequest,
  ProcurementRequestCreatePayload,
  ProcurementRequestListResponse,
} from '../data/types';
import type { ProvenanceMetadata } from '../lib/provenance';
import {
  API_BASE_URL as CLIENT_API_BASE_URL,
  ApiError as ClientApiError,
  refreshAccessToken,
  tokenStore,
  api,
} from '../lib/apiClient';

/** Bearer header for authenticated endpoints; public reads simply omit it. */
function authHeaders(): Record<string, string> {
  const token = tokenStore.access;
  return token ? { Authorization: `Bearer ${token}` } : {};
}

// Legacy API base URL resolution (matches PR-01A contract):
// - VITE_API_BASE_URL takes precedence: used as ORIGIN, /api/v1 appended
// - Otherwise, VITE_API_URL is used: strip /api/v1 to get origin, then append /api/v1
// - Both cases result in an origin URL (no trailing /api/v1)
const apiBaseUrlEnv = import.meta.env.VITE_API_BASE_URL as string | undefined;
const apiUrlEnv = import.meta.env.VITE_API_URL as string | undefined;

let LEGACY_API_ORIGIN: string;
if (apiBaseUrlEnv) {
  // VITE_API_BASE_URL takes precedence: use as origin
  LEGACY_API_ORIGIN = apiBaseUrlEnv.replace(/\/+$/, '');
} else if (apiUrlEnv) {
  // VITE_API_URL provided: strip /api/v1 to get origin
  LEGACY_API_ORIGIN = apiUrlEnv.replace(/\/+$/, '').replace(/\/api\/v1$/, '');
} else {
  // Fallback to default origin
  LEGACY_API_ORIGIN = 'http://127.0.0.1:8000';
}

/** Build URL using legacy API origin. Endpoint already includes /api/v1 prefix. */
function legacyBuildUrl(endpoint: string): string {
  const normalizedPath = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  return `${LEGACY_API_ORIGIN}${normalizedPath}`;
}

export type ProvenanceType =
  | 'REAL_DATA'
  | 'SIMULATED_DATA'
  | 'AI_PREDICTION'
  | 'USER_ENTERED_DATA'
  | 'UNAVAILABLE_DATA';

export type VerificationStatus =
  | 'VERIFIED_OFFICIAL'
  | 'VERIFIED_RESEARCH'
  | 'EXPERIMENTAL_PROTOTYPE'
  | 'PENDING_VERIFICATION'
  | 'UNVERIFIED';

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  database: string;
  timestamp: string;
}

export interface CropCategory {
  botanical_classification: string;
  commercial_classification: string;
  agronomic_group: string;
  family?: string | null;
}

export interface CropSummary {
  crop_id: string;
  common_name: string;
  scientific_name: string;
  category: CropCategory;
  provenance_type: ProvenanceType;
  verification_status: VerificationStatus;
}

export interface CropListResponse {
  total_crops: number;
  crops: CropSummary[];
}

export interface CropDetailResponse {
  crop_id: string;
  common_name: string;
  scientific_name: string;
  crop_category: CropCategory;
  available_quality_attributes: Record<string, unknown>;
  supported_assessment_methods: Array<Record<string, unknown>>;
  source_name: string;
  source_url: string;
  collected_at: string;
  published_at?: string | null;
  provenance_type: ProvenanceType;
  verification_status: VerificationStatus;
  unit?: string | null;
}

export interface QualityClass {
  class_name: string;
  description: string;
  tolerances?: Record<string, unknown>;
  specifications?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface GradingStandardSummary {
  standard_id: string;
  crop_id: string;
  standard_type: 'OFFICIAL_STATUTORY' | 'RESEARCH_REFERENCE' | 'PROJECT_EXPERIMENTAL' | string;
  governing_body: string;
  standard_name: string;
  gazette_or_protocol_reference?: string | null;
  legal_applicability?: string | null;
  quality_classes: QualityClass[];
  size_grading?: Array<Record<string, unknown>> | null;
  disclaimer?: string | null;
  source_name: string;
  source_url: string;
  provenance_type: ProvenanceType;
  verification_status: VerificationStatus;
}

export interface GradingResponse {
  crop_id: string;
  total_standards: number;
  standards: GradingStandardSummary[];
}

export interface MarketStatusResponse {
  status: string;
  resource_id: string;
  title: string;
  contributing_agency: string;
  api_endpoint: string;
  license: string;
  verification_status: VerificationStatus;
  provenance_type: ProvenanceType;
  total_local_records: number;
  last_checked_at: string;
  notice: string;
}

export interface MarketPriceItem {
  state: string;
  district: string;
  market: string;
  commodity: string;
  variety: string;
  arrival_date: string;
  min_price: number;
  max_price: number;
  modal_price: number;
  arrivals_qtl: number;
  source_name: string;
  source_url: string;
  provenance_type: ProvenanceType;
  verification_status: VerificationStatus;
}

export interface MarketPricesResponse {
  total_records: number;
  data: MarketPriceItem[];
  message: string;
  notice: string;
}

export class ApiError extends Error {
  statusCode?: number;
  constructor(message: string, statusCode?: number) {
    super(message);
    this.name = 'ApiError';
    this.statusCode = statusCode;
  }
}

/**
 * Reusable fetch wrapper with timeout and error handling.
 */
export async function fetchJson<T>(endpoint: string, timeoutMs = 4000): Promise<T> {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  const url = legacyBuildUrl(endpoint);

  try {
    const res = await fetch(url, {
      signal: controller.signal,
      headers: {
        Accept: 'application/json',
        ...authHeaders(),
      },
    });

    clearTimeout(timeoutId);

    if (!res.ok) {
      let detail = `HTTP ${res.status} ${res.statusText}`;
      try {
        const errorBody = await res.json();
        if (errorBody && errorBody.detail) {
          detail = errorBody.detail;
        }
      } catch {
        // Ignore JSON parse failure on non-JSON error
      }
      throw new ApiError(detail, res.status);
    }

    const data: T = await res.json();
    return data;
  } catch (err: unknown) {
    clearTimeout(timeoutId);
    if (err instanceof ApiError) {
      throw err;
    }
    if ((err as Error)?.name === 'AbortError') {
      throw new ApiError(`Request timeout after ${timeoutMs}ms: Backend at ${CLIENT_API_BASE_URL} is unreachable.`);
    }
    const message = (err as Error)?.message || 'Network error connecting to backend';
    throw new ApiError(message);
  }
}

/**
 * GET /api/v1/health
 * Returns backend service status, version and SQLite database connectivity.
 */
export async function getHealth(): Promise<HealthResponse> {
  return fetchJson<HealthResponse>('/api/v1/health');
}

/**
 * GET /api/v1/crops
 * Returns listing of all 9 registered crops from local agricultural foundation.
 */
export async function getCrops(): Promise<CropListResponse> {
  return fetchJson<CropListResponse>('/api/v1/crops');
}

/**
 * GET /api/v1/crops/{crop_id}
 * Returns full agronomic and botanical details for specified crop.
 */
export async function getCropDetails(cropId: string): Promise<CropDetailResponse> {
  return fetchJson<CropDetailResponse>(`/api/v1/crops/${cropId}`);
}

/**
 * GET /api/v1/grading/{crop_id}
 * Returns verified multi-tier grading standards (Official AGMARK, Research, Project Experimental).
 */
export async function getGradingStandards(cropId: string): Promise<GradingResponse> {
  return fetchJson<GradingResponse>(`/api/v1/grading/${cropId}`);
}

/**
 * GET /api/v1/market/status
 * Returns Agmarknet/OGD sync status, dataset ID, license, and provenance metadata.
 */
export async function getMarketStatus(): Promise<MarketStatusResponse> {
  return fetchJson<MarketStatusResponse>('/api/v1/market/status');
}

/**
 * GET /api/v1/market/prices?commodity={commodity}
 * Returns verified market price records (enforcing zero synthetic data guardrail).
 */
export async function getMarketPrices(
  commodity?: string,
  filters?: { state?: string; district?: string; market?: string },
  pageSize?: number,
): Promise<MarketPricesResponse> {
  const params = new URLSearchParams();
  if (commodity) params.set('commodity', commodity);
  if (filters?.state) params.set('state', filters.state);
  if (filters?.district) params.set('district', filters.district);
  if (filters?.market) params.set('market', filters.market);
  if (pageSize) params.set('page_size', String(pageSize));
  const query = params.toString() ? `?${params.toString()}` : '';
  return fetchJson<MarketPricesResponse>(`/api/v1/market/prices${query}`);
}

export async function getMarketLocations(state?: string, district?: string): Promise<{ states: string[]; districts: string[]; markets: string[]; commodities?: string[] }> {
  const query = new URLSearchParams();
  if (state) query.set('state', state);
  if (district) query.set('district', district);
  const suffix = query.toString() ? `?${query.toString()}` : '';
  return fetchJson<{ states: string[]; districts: string[]; markets: string[]; commodities?: string[] }>(`/api/v1/market/locations${suffix}`);
}

/* =========================================================================
 * Computer Vision Real Inference Pipeline Interfaces & API Function
 * ========================================================================= */

export interface SpecimenDetection {
  specimen_id: number;
  bbox: [number, number, number, number]; // [x1, y1, x2, y2]
  detection_confidence: number;
  freshness: 'fresh' | 'rotten';
  freshness_confidence: number;
  grade: 'A' | 'B' | 'C' | 'Reject';
  grade_confidence: number;
  grade_distribution: Record<string, number>;
  defect_type: string;
}

export interface BatchSummary {
  total_detected: number;
  fresh_count: number;
  rotten_count: number;
  grade_a_count: number;
  grade_b_count: number;
  grade_c_count: number;
  reject_count: number;
  marketable_recovery_percentage: number;
  cull_percentage: number;
}

export interface ImageValidationMetadata {
  original_width: number;
  original_height: number;
  format: string;
  file_size_kb: number;
  brightness_mean: number;
  sharpness_score: number;
}

export interface ModelProvenance {
  detector_model: string;
  detector_weights_sha256: string;
  freshness_model: string;
  freshness_weights_sha256: string;
  grading_model: string;
  grading_weights_sha256: string;
  crop_id: string;
  grading_standard_id: string;
  device_used: string;
  timestamp: string;
  provenance_type: string;
  verification_status: string;
}

export interface VisionInferenceResponse {
  status: string;
  pipeline_version: string;
  provenance: ModelProvenance;
  image_metadata: ImageValidationMetadata;
  batch_summary: BatchSummary;
  specimens: SpecimenDetection[];
  disclaimers: {
    statutory_notice: string;
    confidence_notice: string;
    physical_limitations: string;
    [key: string]: string;
  };
}

export interface VisionInferenceOptions {
  cropId?: string;
  gradingStandardId?: string;
  confidenceThreshold?: number; // default 0.40 provisionally
  timeoutMs?: number;
}

/**
 * POST /api/v1/vision/inference
 * Uploads an image (JPEG, PNG, WebP) for multi-model tomato vision inference:
 * YOLO11n tomato detector + EfficientNet-B0 freshness + EfficientNet-B0 grading.
 * Uses FormData multipart/form-data. Browser automatically sets multipart boundary.
 */
export async function analyzeTomatoVision(
  file: File | Blob,
  options?: VisionInferenceOptions
): Promise<VisionInferenceResponse> {
  const timeoutMs = options?.timeoutMs ?? 30000;

  const formData = new FormData();
  if (file instanceof File) {
    formData.append('file', file, file.name);
  } else {
    formData.append('file', file, 'harvest_basket.jpg');
  }

  formData.append('crop_id', options?.cropId || 'crop_tomato');
  formData.append('grading_standard_id', options?.gradingStandardId || 'agmark_tomato_2008');
  formData.append('confidence_threshold', (options?.confidenceThreshold ?? 0.40).toString());

  // Share the application-wide VITE_API_URL base (apiClient includes the /api/v1 suffix).
  const url = legacyBuildUrl('/api/v1/vision/inference');

  // Each attempt owns its timeout so a retried request gets a fresh abort window.
  const send = async (): Promise<Response> => {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
    try {
      return await fetch(url, {
        method: 'POST',
        body: formData,
        signal: controller.signal,
        headers: {
          Accept: 'application/json',
          ...authHeaders(),
          // Do NOT set Content-Type header manually; browser must set multipart/form-data with boundary
        },
      });
    } finally {
      clearTimeout(timeoutId);
    }
  };

  try {
    let res = await send();

    // Expired access token: reuse the shared SEC-04 refresh mechanism exactly once, then retry the
    // original request exactly once. A second 401 is surfaced as an ApiError, so no loop is possible.
    // A rejected refresh clears credentials and emits SESSION_EXPIRED_EVENT from refreshAccessToken().
    if (res.status === 401 && tokenStore.refresh) {
      const refreshed = await refreshAccessToken();
      if (refreshed) {
        res = await send();
      }
    }

    if (!res.ok) {
      let code = `http_${res.status}`;
      let message = res.statusText || 'Vision inference request failed.';
      let details: unknown;
      try {
        const errorBody: any = await res.json();
        const detail = errorBody?.detail ?? errorBody;
        if (typeof detail === 'string') {
          message = detail;
        } else if (detail && typeof detail === 'object') {
          code = String(detail.code ?? code);
          message = String(detail.message ?? message);
          details = detail.details ?? detail;
        }
      } catch {
        // non-JSON response body
      }
      // ApiError contract is (status, code, message, details) — not the reversed legacy order.
      throw new ClientApiError(res.status, code, message, details);
    }

    const data: VisionInferenceResponse = await res.json();
    return data;
  } catch (err: unknown) {
    if (err instanceof ClientApiError) {
      throw err;
    }
    if ((err as Error)?.name === 'AbortError') {
      throw new ClientApiError(
        0,
        'request_timeout',
        `Vision inference request timed out after ${timeoutMs}ms. The CPU inference server may be processing a heavy image.`
      );
    }
    const message = (err as Error)?.message || 'Network error connecting to vision inference backend';
    throw new ClientApiError(0, 'network_error', message);
  }
}

/**
 * Reusable JSON POST helper with timeout and error handling.
 */
async function postJson<T>(endpoint: string, payload: unknown, timeoutMs = 6000): Promise<T> {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
  const url = legacyBuildUrl(endpoint);

  try {
    const res = await fetch(url, {
      method: 'POST',
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        ...authHeaders(),
      },
      body: JSON.stringify(payload),
    });

    clearTimeout(timeoutId);

    if (!res.ok) {
      let detail = `HTTP ${res.status} ${res.statusText}`;
      try {
        const errorBody = await res.json();
        if (errorBody && errorBody.detail) {
          detail = typeof errorBody.detail === 'string' ? errorBody.detail : JSON.stringify(errorBody.detail);
        }
      } catch {
        // non-JSON
      }
      throw new ApiError(detail, res.status);
    }

    const data: T = await res.json();
    return data;
  } catch (err: unknown) {
    clearTimeout(timeoutId);
    if (err instanceof ApiError) throw err;
    if ((err as Error)?.name === 'AbortError') {
      throw new ApiError(`Request timeout after ${timeoutMs}ms connecting to ${endpoint}`);
    }
    const message = (err as Error)?.message || `Network error connecting to ${endpoint}`;
    throw new ApiError(message);
  }
}

// ============================================================================
// Procurement Requests API (Phase 3.2.2.1)
// ============================================================================

/**
 * Phase 3.2.2.1 — Buyer procurement requests.
 *
 * A request is an expression of buying interest only: it never marks a listing sold or creates a
 * contract / transaction. Lifecycle: pending -> withdrawn (buyer) | declined (farmer).
 */
export async function getMyProcurementRequests(status?: string): Promise<ProcurementRequestListResponse> {
  const query = status ? `?status=${encodeURIComponent(status)}` : '';
  return fetchJson<ProcurementRequestListResponse>(`/api/v1/procurement/requests/mine${query}`);
}

export async function createProcurementRequest(
  payload: ProcurementRequestCreatePayload
): Promise<ProcurementRequest> {
  return postJson<ProcurementRequest>('/api/v1/procurement/requests', payload);
}

export async function withdrawProcurementRequest(requestId: number): Promise<ProcurementRequest> {
  return postJson<ProcurementRequest>(`/api/v1/procurement/requests/${requestId}/withdraw`, {});
}

export async function getIncomingProcurementRequests(
  status?: string,
  listingId?: number
): Promise<ProcurementRequestListResponse> {
  const params = new URLSearchParams();
  if (status) params.set('status', status);
  if (listingId) params.set('listing_id', String(listingId));
  const qs = params.toString();
  return fetchJson<ProcurementRequestListResponse>(
    `/api/v1/procurement/requests/incoming${qs ? `?${qs}` : ''}`
  );
}

export async function declineProcurementRequest(requestId: number, reason?: string): Promise<ProcurementRequest> {
  return postJson<ProcurementRequest>(`/api/v1/procurement/requests/incoming/${requestId}/decline`, {
    reason: reason ?? null,
  });
}

// ============================================================================
// Buyer Offers & Farmer Negotiation API (Phase 3.2.2.2)
// ============================================================================

export async function createOffer(requestId: number, payload: OfferCreatePayload): Promise<Offer> {
  return postJson<Offer>(`/api/v1/procurement/requests/${requestId}/offers`, payload);
}

export async function getMyOffers(status?: string, requestId?: number): Promise<OfferListResponse> {
  const params = new URLSearchParams();
  if (status) params.set('status', status);
  if (requestId) params.set('request_id', String(requestId));
  const qs = params.toString();
  return fetchJson<OfferListResponse>(`/api/v1/procurement/offers/mine${qs ? `?${qs}` : ''}`);
}

export async function getIncomingOffers(status?: string, requestId?: number): Promise<OfferListResponse> {
  const params = new URLSearchParams();
  if (status) params.set('status', status);
  if (requestId) params.set('request_id', String(requestId));
  const qs = params.toString();
  return fetchJson<OfferListResponse>(`/api/v1/procurement/offers/incoming${qs ? `?${qs}` : ''}`);
}

export async function withdrawOffer(offerId: number): Promise<Offer> {
  return postJson<Offer>(`/api/v1/procurement/offers/mine/${offerId}/withdraw`, {});
}

export async function acceptMyOffer(offerId: number): Promise<Offer> {
  return postJson<Offer>(`/api/v1/procurement/offers/mine/${offerId}/accept`, {});
}

export async function declineMyOffer(offerId: number, reason?: string): Promise<Offer> {
  return postJson<Offer>(`/api/v1/procurement/offers/mine/${offerId}/decline`, { reason: reason ?? null });
}

export async function counterMyOffer(offerId: number, payload: OfferCounterPayload): Promise<Offer> {
  return postJson<Offer>(`/api/v1/procurement/offers/mine/${offerId}/counter`, payload);
}

export async function acceptIncomingOffer(offerId: number): Promise<Offer> {
  return postJson<Offer>(`/api/v1/procurement/offers/incoming/${offerId}/accept`, {});
}

export async function declineIncomingOffer(offerId: number, reason?: string): Promise<Offer> {
  return postJson<Offer>(`/api/v1/procurement/offers/incoming/${offerId}/decline`, { reason: reason ?? null });
}

export async function counterIncomingOffer(offerId: number, payload: OfferCounterPayload): Promise<Offer> {
  return postJson<Offer>(`/api/v1/procurement/offers/incoming/${offerId}/counter`, payload);
}

export async function getMyOfferHistory(offerId: number): Promise<OfferHistoryResponse> {
  return fetchJson<OfferHistoryResponse>(`/api/v1/procurement/offers/mine/${offerId}/history`);
}

export async function getIncomingOfferHistory(offerId: number): Promise<OfferHistoryResponse> {
  return fetchJson<OfferHistoryResponse>(`/api/v1/procurement/offers/incoming/${offerId}/history`);
}

// ============================================================================
// Contracts API (Phase 3.2.2.3)
// ============================================================================

/** Either party to an accepted offer may generate the contract exactly once. */
export async function generateContractFromOffer(offerId: number): Promise<ContractRecord> {
  return postJson<ContractRecord>(`/api/v1/contracts/from-offer/${offerId}`, {});
}

export async function generateContractFromIncomingOffer(offerId: number): Promise<ContractRecord> {
  return postJson<ContractRecord>(`/api/v1/contracts/incoming/from-offer/${offerId}`, {});
}

export async function getMyContracts(status?: string): Promise<ContractListResponse> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : '';
  return fetchJson<ContractListResponse>(`/api/v1/contracts/mine${qs}`);
}

export async function getIncomingContracts(status?: string): Promise<ContractListResponse> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : '';
  return fetchJson<ContractListResponse>(`/api/v1/contracts/incoming${qs}`);
}

export async function getMyContract(contractId: number): Promise<ContractRecord> {
  return fetchJson<ContractRecord>(`/api/v1/contracts/mine/${contractId}`);
}

export async function getIncomingContract(contractId: number): Promise<ContractRecord> {
  return fetchJson<ContractRecord>(`/api/v1/contracts/incoming/${contractId}`);
}

export async function confirmMyContract(contractId: number): Promise<ContractRecord> {
  return postJson<ContractRecord>(`/api/v1/contracts/mine/${contractId}/confirm`, {});
}

export async function confirmIncomingContract(contractId: number): Promise<ContractRecord> {
  return postJson<ContractRecord>(`/api/v1/contracts/incoming/${contractId}/confirm`, {});
}

export async function cancelMyContract(contractId: number, reason: string): Promise<ContractRecord> {
  return postJson<ContractRecord>(`/api/v1/contracts/mine/${contractId}/cancel`, { reason });
}

export async function cancelIncomingContract(contractId: number, reason: string): Promise<ContractRecord> {
  return postJson<ContractRecord>(`/api/v1/contracts/incoming/${contractId}/cancel`, { reason });
}

export function contractDocumentPath(role: 'buyer' | 'farmer', contractId: number): string {
  return role === 'buyer'
    ? `/api/v1/contracts/mine/${contractId}/document.pdf`
    : `/api/v1/contracts/incoming/${contractId}/document.pdf`;
}

// ============================================================================
// Deliveries API (Phase 3.2.2.4)
// ============================================================================

export async function createDelivery(payload: {
  contract_id: number;
  quantity_kg?: number;
  scheduled_date?: string;
  expected_arrival_date?: string;
  transport_reference?: string;
  vehicle_number?: string;
  driver_name?: string;
  farmer_notes?: string;
}): Promise<DeliveryRecord> {
  return postJson<DeliveryRecord>('/api/v1/deliveries', payload);
}

export async function getMyDeliveries(status?: string): Promise<DeliveryListResponse> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : '';
  return fetchJson<DeliveryListResponse>(`/api/v1/deliveries/mine${qs}`);
}

export async function getIncomingDeliveries(status?: string): Promise<DeliveryListResponse> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : '';
  return fetchJson<DeliveryListResponse>(`/api/v1/deliveries/incoming${qs}`);
}

export async function getMyDelivery(deliveryId: number): Promise<DeliveryRecord> {
  return fetchJson<DeliveryRecord>(`/api/v1/deliveries/mine/${deliveryId}`);
}

export async function getIncomingDelivery(deliveryId: number): Promise<DeliveryRecord> {
  return fetchJson<DeliveryRecord>(`/api/v1/deliveries/incoming/${deliveryId}`);
}

export async function scheduleMyDelivery(
  deliveryId: number,
  payload: Partial<{
    scheduled_date: string;
    expected_arrival_date: string;
    transport_reference: string;
    vehicle_number: string;
    driver_name: string;
    quantity_kg: number;
  }>,
): Promise<DeliveryRecord> {
  return api.patch<DeliveryRecord>(`/api/v1/deliveries/mine/${deliveryId}/schedule`, payload);
}

export async function readyMyDelivery(deliveryId: number): Promise<DeliveryRecord> {
  return postJson<DeliveryRecord>(`/api/v1/deliveries/mine/${deliveryId}/ready`, {});
}

export async function dispatchMyDelivery(
  deliveryId: number,
  payload: Partial<{ vehicle_number: string; driver_name: string; transport_reference: string; dispatch_evidence_path: string; farmer_notes: string }>,
): Promise<DeliveryRecord> {
  return postJson<DeliveryRecord>(`/api/v1/deliveries/mine/${deliveryId}/dispatch`, payload);
}

export async function transitMyDelivery(deliveryId: number): Promise<DeliveryRecord> {
  return postJson<DeliveryRecord>(`/api/v1/deliveries/mine/${deliveryId}/transit`, {});
}

export async function cancelMyDelivery(deliveryId: number, reason: string): Promise<DeliveryRecord> {
  return postJson<DeliveryRecord>(`/api/v1/deliveries/mine/${deliveryId}/cancel`, { reason });
}

export async function acknowledgeDelivery(
  deliveryId: number,
  payload: { received_kg: number; rejected_kg?: number; buyer_notes?: string; receipt_evidence_path?: string; verified_grade?: string },
): Promise<DeliveryRecord> {
  return postJson<DeliveryRecord>(`/api/v1/deliveries/incoming/${deliveryId}/acknowledge`, payload);
}

export function deliveryReceiptPath(role: 'buyer' | 'farmer', deliveryId: number): string {
  return role === 'buyer'
    ? `/api/v1/deliveries/incoming/${deliveryId}/receipt.pdf`
    : `/api/v1/deliveries/mine/${deliveryId}/receipt.pdf`;
}


// ============================================================================
// Post-Harvest Storage & Cold Chain API Interfaces & Functions
// ============================================================================

export interface TemperatureRangeSpec {
  maturity_stage: string;
  temperature_min_celsius: number;
  temperature_max_celsius: number;
  optimal_celsius: number;
  intended_purpose: string;
  scientific_rationale?: string | null;
}

export interface RelativeHumiditySpec {
  min_percent: number;
  max_percent: number;
  optimal_percent: number;
  rationale: string;
}

export interface HandlingPrecaution {
  precaution_category: string;
  directive: string;
  risk_mitigated: string;
}

export interface ChillingInjuryWarning {
  critical_temperature_threshold_celsius: number;
  risk_description: string;
  observable_symptoms: string[];
  physiological_mechanism: string;
  irreversibility_warning?: string | null;
}

export interface TraceableCitation {
  citation_type: string;
  title: string;
  issuing_body: string;
  reference_code: string;
  publication_year?: number | null;
  url?: string | null;
  verification_status?: string | null;
  relevant_section?: string | null;
}

export interface ComparativeShelfLifeBenchmark {
  environment_name: string;
  temperature_range: string;
  duration_days_min: number;
  duration_days_max: number;
  physiological_notes: string;
  primary_risk_or_benefit?: string | null;
}

export interface SupplyChainLossStage {
  stage_name: string;
  baseline_loss_percentage_range: string;
  primary_causes: string;
  recommended_intervention: string;
}

export interface ZeroEnergyCoolChamberBlueprint {
  model_name: string;
  governing_institution: string;
  construction_specs: string[];
  temperature_drop_celsius: string;
  relative_humidity_percent: string;
  estimated_capital_cost_inr: string;
  operational_lifespan?: string | null;
}

export interface PostHarvestProtocolResponse {
  protocol_id: string;
  crop_id: string;
  variety_scope: string[];
  recommended_temperature_ranges: TemperatureRangeSpec[];
  relative_humidity: RelativeHumiditySpec;
  handling_precautions: HandlingPrecaution[];
  chilling_injury_warnings: ChillingInjuryWarning;
  applicability_and_limitations: string;
  source_name: string;
  source_url: string;
  collected_at: string;
  published_at?: string | null;
  provenance_type: ProvenanceType;
  verification_status: VerificationStatus;
  unit?: string | null;
  traceable_citations?: TraceableCitation[];
  comparative_shelf_life_benchmarks?: ComparativeShelfLifeBenchmark[];
  supply_chain_loss_stages?: SupplyChainLossStage[];
  zero_energy_cool_chamber_blueprint?: ZeroEnergyCoolChamberBlueprint | null;
}

export interface ChillingInjuryDetailResponse {
  crop_id: string;
  protocol_id: string;
  critical_temperature_threshold_celsius: number;
  risk_description: string;
  observable_symptoms: string[];
  physiological_mechanism: string;
  irreversibility_warning?: string | null;
  handling_precautions: HandlingPrecaution[];
  source_name: string;
  source_url: string;
  provenance_type: ProvenanceType;
  verification_status: VerificationStatus;
}

export interface ChannelAllocation {
  channel: 'fresh_mandi' | 'cold_storage_holding' | 'value_addition' | 'composting_discard';
  channel_display_name: string;
  percentage: number;
  quantity_kg: number;
  recommended_timing: string;
  rationale: string;
}

export interface ValueAdditionEligibility {
  is_eligible_for_human_food: boolean;
  recommended_pathways: string[];
  secondary_inspection_required?: boolean;
  prohibited_reason?: string | null;
  veterinary_safety_warning?: string | null;
  disclaimer: string;
}

export interface FarmerActionPlanRequest {
  crop_id?: string;
  lot_id?: string;
  quantity_kg: number;
  freshness_score: number;
  quality_grade: 'A' | 'B' | 'C' | 'Reject';
  storage_type?: 'ambient' | 'cold_storage' | 'zero_energy_cool_chamber';
  days_to_market?: number;
}

export interface FarmerActionPlanResponse {
  crop_id: string;
  lot_id?: string | null;
  input_summary: {
    quantity_kg: number;
    freshness_score: number;
    quality_grade: string;
    storage_type?: string;
    days_to_market?: number;
    [key: string]: unknown;
  };
  primary_recommendation: string;
  channel_allocations: ChannelAllocation[];
  storage_directives: string[];
  value_addition_eligibility: ValueAdditionEligibility;
  loss_reduction_checkpoints: string[];
  food_safety_notice: string;
  scientific_disclaimer: string;
  provenance_type: ProvenanceType;
  verification_status: VerificationStatus;
}

// ============================================================================
// Value Addition & FSSAI Processing API Interfaces & Functions
// ============================================================================

export interface ValueAdditionProductSummary {
  pathway_id: string;
  target_product: string;
  minimum_tss_brix?: number | null;
  maximum_moisture_percent?: number | null;
  reference_file: string;
}

export interface ValueAdditionIndexResponse {
  index_name: string;
  crop_id: string;
  governing_frameworks: string[];
  supported_products: ValueAdditionProductSummary[];
  disclaimer: string;
  source_name: string;
  source_url: string;
  collected_at: string;
  published_at?: string | null;
  provenance_type: ProvenanceType;
  verification_status: VerificationStatus;
  unit?: string | null;
}

export interface MandatoryFSSAIStandards {
  minimum_tss_brix: number;
  minimum_acidity_percent?: number | null;
  maximum_moisture_percent?: number | null;
  permitted_additives: string[];
  pathogen_limits: string;
}

export interface TechnicalProcessingParameters {
  break_method: string;
  thermal_treatment: string;
  concentration_technology: string;
  theoretical_input_output_basis: string;
  derived_process_moisture?: string | null;
}

export interface RawMaterialSuitabilityCriteria {
  recommended_maturity_stage: string;
  color_requirement: string;
  tolerated_defects: string;
  prohibited_defects: string[];
}

export interface ValueAdditionPathwayDetailResponse {
  pathway_id: string;
  crop_id: string;
  target_product: string;
  regulatory_standard_reference: string;
  mandatory_fssai_standards: MandatoryFSSAIStandards;
  technical_processing_parameters: TechnicalProcessingParameters;
  raw_material_suitability_criteria: RawMaterialSuitabilityCriteria;
  operational_limitations_and_disclaimer: string;
  source_name: string;
  source_url: string;
  collected_at: string;
  published_at?: string | null;
  provenance_type: ProvenanceType;
  verification_status: VerificationStatus;
  unit?: string | null;
}

/**
 * GET /api/v1/post-harvest/{crop_id}
 * Fetches verified storage protocol, temperature ranges by maturity, and RH specifications.
 */
export interface CropStorageIndexResponse {
  index_name: string;
  crop_id: string;
  crop_name: string;
  harvest_maturity_indicators: string;
  harvesting_method: string;
  sorting_and_grading: string;
  cleaning: string;
  drying_or_curing: string;
  pre_cooling: string;
  recommended_packaging: string;
  storage_temperature: string;
  relative_humidity: string;
  ventilation: string;
  storage_duration: string;
  handling_precautions: string[];
  transportation: string;
  common_defects: string[];
  loss_prevention: string[];
  storage_facilities: string[];
  lower_grade_processing: string;
  source_name: string;
  source_url?: string | null;
  collected_at: string;
  provenance_type: ProvenanceType;
  verification_status: VerificationStatus;
  disclaimer: string;
  verified_protocol_available: boolean;
  verified_protocol_endpoint?: string | null;
}

export interface StorageDecisionRequest {
  quantity_kg: number;
  current_price_per_kg: number;
  storage_duration_days?: number;
  storage_cost_per_day?: number;
  wastage_pct?: number;
  expected_future_price_per_kg?: number | null;
  transport_cost?: number;
  handling_cost?: number;
}

export interface StorageDecisionResponse {
  quantity_kg: number;
  current_gross_revenue: number;
  storage_expenses: number;
  saleable_quantity_kg: number;
  expected_future_gross_revenue?: number | null;
  estimated_net_return?: number | null;
  break_even_future_price_per_kg?: number | null;
  difference_vs_sell_now?: number | null;
  scenario_note: string;
  assumptions: string[];
  provenance: string;
  disclaimer: string;
}

export async function getPostHarvestStorageIndex(cropId: string): Promise<CropStorageIndexResponse> {
  return fetchJson<CropStorageIndexResponse>(`/api/v1/post-harvest/${cropId}/storage-index`);
}

export async function getPostHarvestProtocol(cropId: string): Promise<PostHarvestProtocolResponse> {
  return fetchJson<PostHarvestProtocolResponse>(`/api/v1/post-harvest/${cropId}`);
}

export interface DecisionIntegratedOption {
  option: string;
  label: string;
  gross_revenue?: number | null;
  total_expenses?: number | null;
  net_return?: number | null;
  data_status: string;
  assumptions: string[];
  missing_data: string[];
}

export interface DecisionIntegratedRequest {
  crop: string;
  quantity_kg: number;
  grade: string;
  state?: string | null;
  district?: string | null;
  use_latest_market_price?: boolean;
  current_market_price?: number | null;
  market_price_source?: string | null;
  storage_duration_days?: number;
  storage_cost_per_day?: number;
  transport_cost?: number;
  handling_cost?: number;
  processing_cost_per_kg?: number;
  processing_conversion_ratio?: number | null;
  processing_selling_price_per_kg?: number | null;
  buyer_offer_price?: number | null;
  b2c_price_per_kg?: number | null;
  b2c_retail_price_reference_id?: number | null;
  b2c_wastage_pct?: number;
  b2c_packaging_cost_per_kg?: number;
  b2c_transport_cost_total?: number;
  b2c_marketing_cost_total?: number;
  b2c_commission_pct?: number;
  expected_future_price_per_kg?: number | null;
}

export interface DecisionIntegratedResponse {
  crop: string;
  grade: string;
  quantity_kg: number;
  options: DecisionIntegratedOption[];
  recommendation: string;
  recommendation_reason: string;
  missing_data: string[];
  assumptions: string[];
  disclaimer: string;
  provenance: string;
}

export interface ProvenanceStatusItem {
  value: string;
  label: string;
  description: string;
  requires_evidence: boolean;
}

export interface MarketComparison {
  commodity: string;
  market_count: number;
  highest_market?: string | null;
  highest_modal_price?: number | null;
  lowest_market?: string | null;
  lowest_modal_price?: number | null;
  difference?: number | null;
  unit: string;
  observation_dates: string[];
  notice: string;
}

export async function getMarketComparison(commodity: string): Promise<MarketComparison> {
  return fetchJson<MarketComparison>(`/api/v1/market/comparison?commodity=${encodeURIComponent(commodity)}`);
}

export interface MarketTrendPoint {
  date: string;
  modal_price: number;
  min_price: number;
  max_price: number;
  arrivals_qtl: number;
  record_count: number;
}

export interface MarketTrendResponse {
  commodity: string;
  points: MarketTrendPoint[];
  notice: string;
}

export async function getWindowedMarketTrend(commodity: string, days: 7 | 30 | 90): Promise<MarketTrendResponse> {
  return fetchJson<MarketTrendResponse>(
    `/api/v1/market/trend-window?commodity=${encodeURIComponent(commodity)}&days=${days}`
  );
}

export interface CropMarketPriceSummary {
  crop_id: string;
  crop_name: string;
  commodity: string;
  market_count: number;
  latest_modal_price?: number | null;
  min_price?: number | null;
  max_price?: number | null;
  observation_date?: string | null;
  unit: string;
}

export async function getCropPriceSummary(): Promise<CropMarketPriceSummary[]> {
  return fetchJson<CropMarketPriceSummary[]>('/api/v1/market/crop-price-summary');
}

export interface MarketKpiSummary {
  crop_id: string;
  crop_name: string;
  commodity: string;
  observation_date: string;
  unit: string;
  primary: { market: string; district?: string | null; state?: string | null; min_price?: number | null; modal_price: number; max_price?: number | null; source_name?: string | null };
  band_min_price?: number | null;
  band_max_price?: number | null;
  comparable_market_count: number;
  highest: { market: string; modal_price: number; difference_vs_primary: number; same_observation_date: boolean };
  disclaimer: string;
}

export async function getMarketKpiSummary(cropId: string, state?: string, district?: string, market?: string): Promise<MarketKpiSummary> {
  const q = new URLSearchParams({ crop_id: cropId });
  if (state) q.set('state', state);
  if (district) q.set('district', district);
  if (market) q.set('market', market);
  return fetchJson<MarketKpiSummary>(`/api/v1/market/kpi-summary?${q.toString()}`);
}

export interface CropKnowledge {
  crop_id: string;
  common_name: string;
  scientific_name: string;
  knowledge_version: string;
  reviewed_at?: string | null;
  crop_information: Record<string, unknown>;
  harvesting: Record<string, unknown>;
  quality_assessment: Record<string, unknown>;
  sorting_grading: Record<string, unknown>;
  post_harvest_handling: Record<string, unknown>;
  storage: Record<string, unknown>;
  common_problems: Array<Record<string, unknown>>;
  value_addition: Record<string, unknown>;
  sources: Array<Record<string, unknown>>;
  overall_verification_status: string;
}

export async function getCropKnowledge(cropId: string): Promise<CropKnowledge> {
  return fetchJson<CropKnowledge>(`/api/v1/crops/knowledge/${cropId}`);
}

export interface ProfitComparisonRequest {
  quantity_kg: number;
  state?: string | null;
  storage_cost_total?: number;
  handling_cost_total?: number;
  packaging_cost_total?: number;
  processing_cost_total?: number;
  transport_cost_total?: number | null;
  expected_future_price_per_kg?: number | null;
  conversion_ratio?: number | null;
  value_addition_selling_price_per_kg?: number | null;
}

export async function getStorageAdvisor(cropId: string) { return fetchJson<any>(`/api/v1/decision-support/storage/${cropId}`); }
export async function getHarvestingAdvisor(cropId: string) { return fetchJson<any>(`/api/v1/decision-support/harvesting/${cropId}`); }
export async function getQualityDecision(cropId: string, analysisId?: number | null) {
  const q = analysisId ? `?analysis_id=${analysisId}` : '';
  return fetchJson<any>(`/api/v1/decision-support/quality/${cropId}${q}`);
}

export async function getLatestQualityAnalysisId(cropId: string): Promise<number | null> {
  const res = await fetchJson<{ items?: Array<{ id: number }> }>(
    `/api/v1/quality/analyses?crop_id=${encodeURIComponent(cropId)}&page=1&page_size=1`,
  );
  return res.items?.[0]?.id ?? null;
}

export interface QualityAnalysisOption {
  id: number;
  analysis_code: string;
  crop_id: string;
  status: string;
  source: string;
  detected_count: number;
  fresh_count: number;
  rotten_count: number;
  grade_a_count: number;
  grade_b_count: number;
  grade_c_count: number;
  reject_count: number;
  marketable_recovery_percentage: number;
  model_id: string | null;
  model_version: string | null;
  created_at: string;
  image_url: string | null;
}

export async function getQualityAnalyses(cropId?: string): Promise<{ total: number; items: QualityAnalysisOption[] }> {
  const query = new URLSearchParams({ page: '1', page_size: '50' });
  if (cropId) query.set('crop_id', cropId);
  return fetchJson<{ total: number; items: QualityAnalysisOption[] }>(
    `/api/v1/quality/analyses?${query.toString()}`,
  );
}
export async function getValueAdditionAdvisor(cropId: string) { return fetchJson<any>(`/api/v1/decision-support/value-addition/${cropId}`); }
export async function getIndustryAdvisor(cropId: string) { return fetchJson<any>(`/api/v1/decision-support/industries/${cropId}`); }
export async function postProfitComparison(cropId: string, payload: ProfitComparisonRequest) {
  return postJson<any>(`/api/v1/decision-support/profit-comparison/${cropId}`, payload);
}

export async function getProvenanceStatuses(): Promise<{ statuses: ProvenanceStatusItem[]; note: string }> {
  return fetchJson<{ statuses: ProvenanceStatusItem[]; note: string }>('/api/v1/provenance/statuses');
}

export async function getProvenanceMetadata(
  entityType: string,
  entityId: string
): Promise<ProvenanceMetadata> {
  return fetchJson<ProvenanceMetadata>(`/api/v1/provenance/metadata/${entityType}/${entityId}`);
}

export async function evaluateIntegratedDecision(
  request: DecisionIntegratedRequest
): Promise<DecisionIntegratedResponse> {
  return postJson<DecisionIntegratedResponse>('/decision/integrated', request);
}

export interface StorageRecordCreate {
  crop_id: string;
  listing_id?: number | null;
  variety?: string | null;
  quantity_kg: number;
  harvest_date?: string | null;
  storage_start_date: string;
  storage_facility?: string | null;
  storage_type?: 'ambient' | 'cold_storage' | 'zero_energy_cool_chamber' | null;
  observed_temperature_c?: number | null;
  observed_rh_pct?: number | null;
  notes?: string | null;
}

export interface StorageRecordOut {
  id: number;
  record_code: string;
  farmer_id: number;
  listing_id?: number | null;
  crop_id: string;
  variety?: string | null;
  quantity_kg: number;
  harvest_date?: string | null;
  storage_start_date: string;
  storage_facility?: string | null;
  storage_type?: string | null;
  observed_temperature_c?: number | null;
  observed_rh_pct?: number | null;
  notes?: string | null;
  remaining_quantity_kg?: number | null;
  damaged_quantity_kg?: number | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface StorageRecordListResponse {
  total: number;
  page: number;
  page_size: number;
  items: StorageRecordOut[];
}

export interface StorageInspectionCreate {
  inspection_date: string;
  observed_quality?: string | null;
  damaged_quantity_kg?: number | null;
  remaining_quantity_kg?: number | null;
  notes?: string | null;
}

export interface StorageInspectionOut {
  id: number;
  record_id: number;
  inspection_date: string;
  observed_quality?: string | null;
  damaged_quantity_kg?: number | null;
  remaining_quantity_kg?: number | null;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export async function createStorageRecord(
  request: StorageRecordCreate
): Promise<StorageRecordOut> {
  return postJson<StorageRecordOut>('/api/v1/post-harvest/storage-records', request);
}

export async function listStorageRecords(
  page = 1,
  pageSize = 50
): Promise<StorageRecordListResponse> {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  return fetchJson<StorageRecordListResponse>(
    `/api/v1/post-harvest/storage-records?${params.toString()}`
  );
}

export async function addStorageInspection(
  recordId: number,
  request: StorageInspectionCreate
): Promise<StorageInspectionOut> {
  return postJson<StorageInspectionOut>(`/api/v1/post-harvest/storage-records/${recordId}/inspections`, request);
}

export async function calculateStorageDecision(
  request: StorageDecisionRequest
): Promise<StorageDecisionResponse> {
  return postJson<StorageDecisionResponse>('/api/v1/post-harvest/storage-decision', request);
}

/**
 * GET /api/v1/post-harvest/{crop_id}/chilling-injury
 * Fetches chilling injury thresholds (<10°C), symptoms, and irreversibility warnings.
 */
export async function getChillingInjuryDetails(cropId: string): Promise<ChillingInjuryDetailResponse> {
  return fetchJson<ChillingInjuryDetailResponse>(`/api/v1/post-harvest/${cropId}/chilling-injury`);
}

/**
 * POST /api/v1/post-harvest/action-plan
 * Synthesizes dynamic channel routing (Fresh Mandi vs Cold Storage vs Value Addition vs Composting).
 */
export async function generateFarmerActionPlan(
  request: FarmerActionPlanRequest
): Promise<FarmerActionPlanResponse> {
  return postJson<FarmerActionPlanResponse>('/api/v1/post-harvest/action-plan', request);
}

/**
 * GET /api/v1/value-addition/{crop_id}
 * Fetches master list of supported FSSAI processing pathways and statutory minimum TSS Brix.
 */
export async function getValueAdditionIndex(cropId: string): Promise<ValueAdditionIndexResponse> {
  return fetchJson<ValueAdditionIndexResponse>(`/api/v1/value-addition/${cropId}`);
}

/**
 * GET /api/v1/value-addition/{crop_id}/all
 * Fetches full technical parameters for all supported pathways of a crop.
 */
export async function getAllValueAdditionPathways(
  cropId: string
): Promise<ValueAdditionPathwayDetailResponse[]> {
  return fetchJson<ValueAdditionPathwayDetailResponse[]>(`/api/v1/value-addition/${cropId}/all`);
}

/**
 * GET /api/v1/value-addition/{crop_id}/{pathway_id}
 * Fetches single pathway technical processing details.
 */
export interface ValueAdditionProductCard {
  product_id: string;
  product_name: string;
  product_category: string;
  processing_method: string;
  required_raw_material: string;
  required_raw_material_grade: string;
  equipment: string[];
  processing_stages: string[];
  by_products: string[];
  packaging_options: string[];
  storage_requirements: string;
  b2b_buyer_categories: string[];
  b2c_channels: string[];
  conversion_ratio_status: string;
  conversion_ratio_note: string;
  verification_status: VerificationStatus;
  provenance_type: ProvenanceType;
  source_name: string;
  source_url?: string | null;
  collected_at: string;
  disclaimer: string;
}

export interface ValueAdditionCropIndexResponse {
  index_name: string;
  crop_id: string;
  crop_name: string;
  governing_frameworks: string[];
  supported_products: ValueAdditionProductSummary[];
  products: ValueAdditionProductCard[];
  disclaimer: string;
  source_name: string;
  source_url?: string | null;
  collected_at: string;
  published_at?: string | null;
  provenance_type: ProvenanceType;
  verification_status: VerificationStatus;
  unit?: string | null;
  equipment_note: string;
  labour_energy_note: string;
}

export interface ProcessingCalculationRequest {
  raw_material_quantity_kg: number;
  conversion_ratio?: number | null;
  raw_material_cost_total?: number;
  processing_cost_total?: number;
  labour_cost_total?: number;
  electricity_cost_total?: number;
  packaging_cost_total?: number;
  transport_cost_total?: number;
  other_cost_total?: number;
  wastage_pct?: number;
  selling_price_per_kg?: number | null;
}

export interface ProcessingCalculationResponse {
  raw_material_quantity_kg: number;
  conversion_ratio_used?: number | null;
  conversion_ratio_status: string;
  finished_quantity_kg?: number | null;
  raw_material_cost: number;
  processing_expenses: number;
  total_investment: number;
  gross_revenue?: number | null;
  net_return?: number | null;
  net_return_per_kg?: number | null;
  break_even_price_per_kg?: number | null;
  estimated_wastage_quantity_kg: number;
  assumptions: string[];
  provenance: string;
  disclaimer: string;
}

export async function getValueAdditionCropIndex(
  cropId: string
): Promise<ValueAdditionCropIndexResponse> {
  return fetchJson<ValueAdditionCropIndexResponse>(`/api/v1/value-addition/${cropId}/index`);
}

export async function calculateProcessing(
  request: ProcessingCalculationRequest
): Promise<ProcessingCalculationResponse> {
  return postJson<ProcessingCalculationResponse>('/api/v1/value-addition/calculate', request);
}




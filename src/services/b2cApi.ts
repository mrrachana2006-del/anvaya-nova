/**
 * B2C direct-selling API client (Phase C).
 *
 * All calls go through the shared authenticated client so token refresh and error
 * normalisation behave like every other module.
 */
import { api } from '../lib/apiClient';
import type {
  CatalogueEntry,
  CatalogueResponse,
  ChannelListResponse,
  Estimate,
  RetailReference,
  RetailReferenceListResponse,
  SellingPlan,
  SellingPlanPayload,
} from '../lib/b2c';

const BASE = '/b2c';

export interface ReferenceQuery {
  crop_id?: string;
  grade?: string;
  channel?: string;
  state?: string;
  district?: string;
  limit?: number;
}

export async function getChannels(): Promise<ChannelListResponse> {
  return api.get<ChannelListResponse>(`${BASE}/channels`);
}

export async function listReferencePrices(
  query: ReferenceQuery = {},
): Promise<RetailReferenceListResponse> {
  const params: Record<string, string | number | boolean | undefined> = {
    crop_id: query.crop_id || undefined,
    grade: query.grade || undefined,
    channel: query.channel || undefined,
    state: query.state || undefined,
    district: query.district || undefined,
    limit: query.limit,
  };
  return api.get<RetailReferenceListResponse>(`${BASE}/reference-prices`, params);
}

export interface ReferencePayload {
  crop_id: string;
  variety?: string | null;
  grade?: string | null;
  channel?: string;
  state?: string | null;
  district?: string | null;
  price_per_kg: number;
  currency?: string;
  source_name: string;
  source_url?: string | null;
  observed_on: string;
  notes?: string | null;
}

export async function createReferencePrice(payload: ReferencePayload): Promise<RetailReference> {
  return api.post<RetailReference>(`${BASE}/reference-prices`, payload);
}

export async function deactivateReferencePrice(referenceId: number): Promise<RetailReference> {
  return api.post<RetailReference>(`${BASE}/reference-prices/${referenceId}/deactivate`, {});
}

export interface CatalogueQuery {
  page?: number;
  page_size?: number;
}

export async function getCatalogue(query: CatalogueQuery = {}): Promise<CatalogueResponse> {
  // The backend caps a page at 100. Callers can request explicit pages; the B2C
  // selector uses page_size=50 together with a "load more" control.
  return api.get<CatalogueResponse>(`${BASE}/catalogue`, {
    page: query.page,
    page_size: query.page_size ?? 100,
  });
}

export async function getCatalogueEntry(listingId: number): Promise<CatalogueEntry> {
  return api.get<CatalogueEntry>(`${BASE}/catalogue/${listingId}`);
}

export async function getPlan(listingId: number): Promise<SellingPlan | null> {
  return api.get<SellingPlan | null>(`${BASE}/plans/${listingId}`);
}

export async function savePlan(
  listingId: number,
  payload: SellingPlanPayload,
): Promise<SellingPlan> {
  return api.put<SellingPlan>(`${BASE}/plans/${listingId}`, payload);
}

export async function estimatePlan(
  listingId: number,
  overrides: SellingPlanPayload = {},
): Promise<Estimate> {
  return api.post<Estimate>(`${BASE}/plans/${listingId}/estimate`, overrides);
}

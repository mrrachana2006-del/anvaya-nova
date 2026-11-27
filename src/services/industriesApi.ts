/**
 * Industry discovery API client (Phase B).
 *
 * Every call goes through the shared authenticated client so token refresh and error
 * normalisation behave exactly like the rest of the application.
 */
import { api } from '../lib/apiClient';
import type {
  ContactDetails,
  Industry,
  IndustryListResponse,
  IndustryRequirement,
  MatchRequestPayload,
  MatchResult,
} from '../lib/industries';

const BASE = '/industries';

export interface IndustryListQuery {
  page?: number;
  page_size?: number;
  crop_id?: string;
  state?: string;
  district?: string;
  category?: string;
  verified_only?: boolean;
  search?: string;
}

export async function listIndustries(query: IndustryListQuery = {}): Promise<IndustryListResponse> {
  const params: Record<string, string | number | boolean | undefined> = {
    page: query.page,
    page_size: query.page_size,
    crop_id: query.crop_id,
    state: query.state,
    district: query.district,
    category: query.category,
    verified_only: query.verified_only || undefined,
    search: query.search || undefined,
  };
  return api.get<IndustryListResponse>(BASE, params);
}

export async function getIndustry(industryId: number): Promise<Industry> {
  return api.get<Industry>(`${BASE}/${industryId}`);
}

export async function getIndustryContact(industryId: number): Promise<ContactDetails> {
  return api.get<ContactDetails>(`${BASE}/${industryId}/contact`);
}

export async function listMyIndustries(): Promise<Industry[]> {
  return api.get<Industry[]>(`${BASE}/mine/list`);
}

export interface IndustryUpsertPayload {
  industry_name?: string;
  category?: string;
  description?: string | null;
  address_line?: string | null;
  city?: string | null;
  state?: string | null;
  district?: string | null;
  pin_code?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  annual_capacity_mt?: number | null;
  contact_person?: string | null;
  contact_phone?: string | null;
  contact_email?: string | null;
  website?: string | null;
  acceptable_defects?: string | null;
  processing_purpose?: string | null;
  pickup_available?: boolean | null;
  is_active?: boolean;
}

export async function createIndustry(payload: IndustryUpsertPayload): Promise<Industry> {
  return api.post<Industry>(BASE, payload);
}

export async function updateIndustry(
  industryId: number,
  payload: IndustryUpsertPayload,
): Promise<Industry> {
  return api.patch<Industry>(`${BASE}/${industryId}`, payload);
}

export async function deactivateIndustry(industryId: number): Promise<Industry> {
  return api.post<Industry>(`${BASE}/${industryId}/deactivate`, {});
}

export interface RequirementPayload {
  crop_id?: string;
  variety?: string | null;
  required_grades?: string;
  min_freshness_pct?: number | null;
  min_quantity_kg?: number;
  max_quantity_kg?: number | null;
  offered_price_per_kg?: number | null;
  procurement_frequency?: string | null;
  delivery_terms?: string | null;
  preferred_state?: string | null;
  preferred_district?: string | null;
  max_distance_km?: number | null;
  processing_purpose?: string | null;
  valid_from?: string | null;
  valid_to?: string | null;
  is_active?: boolean;
}

export async function createRequirement(
  industryId: number,
  payload: RequirementPayload,
): Promise<IndustryRequirement> {
  return api.post<IndustryRequirement>(`${BASE}/${industryId}/requirements`, payload);
}

export async function updateRequirement(
  requirementId: number,
  payload: RequirementPayload,
): Promise<IndustryRequirement> {
  return api.patch<IndustryRequirement>(`${BASE}/requirements/${requirementId}`, payload);
}

export async function deactivateRequirement(
  requirementId: number,
): Promise<IndustryRequirement> {
  return api.post<IndustryRequirement>(`${BASE}/requirements/${requirementId}/deactivate`, {});
}

export async function listPendingIndustries(): Promise<Industry[]> {
  return api.get<Industry[]>(`${BASE}/admin/pending`);
}

export async function verifyIndustry(industryId: number, approved: boolean): Promise<Industry> {
  return api.post<Industry>(`${BASE}/${industryId}/verify?approved=${approved ? 'true' : 'false'}`, {});
}

export async function adminDeactivateIndustry(industryId: number): Promise<Industry> {
  return api.post<Industry>(`${BASE}/${industryId}/admin-deactivate`, {});
}

export async function matchIndustries(payload: MatchRequestPayload): Promise<MatchResult[]> {
  return api.post<MatchResult[]>(`${BASE}/match`, payload);
}

export async function matchListing(listingCode: string): Promise<MatchResult[]> {
  return api.post<MatchResult[]>(`${BASE}/match/listing/${encodeURIComponent(listingCode)}`, {});
}

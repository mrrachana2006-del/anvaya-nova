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
  MatchSort,
  RequirementHistory,
  RequirementListResponse,
  RequirementMatchListResponse,
  VerificationHistory,
  VerificationHistoryList,
} from '../lib/industries';

const BASE = '/industries';

/** The backend caps a page at 100 rows. */
const INDUSTRY_LIST_PAGE_SIZE = 100;

/**
 * Walk every page of an owner/admin industry list.
 *
 * These endpoints now return `{total, page, page_size, items}`; the pages that use
 * them render a complete working set, so the client preserves that behaviour by
 * following the pagination until all rows have been read.
 */
async function fetchAllIndustries(path: string): Promise<Industry[]> {
  const items: Industry[] = [];
  let page = 1;
  for (;;) {
    const response = await api.get<IndustryListResponse>(path, {
      page,
      page_size: INDUSTRY_LIST_PAGE_SIZE,
    });
    items.push(...response.items);
    if (response.items.length < INDUSTRY_LIST_PAGE_SIZE || items.length >= response.total) {
      return items;
    }
    page += 1;
  }
}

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
  return fetchAllIndustries(`${BASE}/mine/list`);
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
  business_registration_number?: string | null;
  business_registration_type?: string | null;
  gstin?: string | null;
  supported_commodities?: string[] | null;
  processing_capacity_note?: string | null;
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
  // Stage 6.2 procurement detail.
  status?: 'draft' | 'published';
  title?: string | null;
  total_quantity_kg?: number | null;
  quantity_unit?: string;
  currency?: string;
  price_unit?: string;
  price_type?: 'indicative' | 'confirmed';
  min_price_per_kg?: number | null;
  max_price_per_kg?: number | null;
  collection_location?: string | null;
  quality_requirements?: string | null;
  moisture_max_pct?: number | null;
  expected_version?: number;
}

export interface RequirementTransitionPayload {
  reason?: string | null;
  expected_version?: number;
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

export async function listMyRequirements(): Promise<RequirementListResponse> {
  return api.get<RequirementListResponse>(`${BASE}/requirements/mine`, { page_size: 100 });
}

export async function listAllRequirements(query: {
  status?: string;
  industry_id?: number;
  page?: number;
  page_size?: number;
} = {}): Promise<RequirementListResponse> {
  return api.get<RequirementListResponse>(`${BASE}/requirements/admin/all`, {
    status: query.status || undefined,
    industry_id: query.industry_id,
    page: query.page,
    page_size: query.page_size ?? 100,
  });
}

export async function getRequirement(requirementId: number): Promise<IndustryRequirement> {
  return api.get<IndustryRequirement>(`${BASE}/requirements/${requirementId}`);
}

export async function getRequirementHistory(
  requirementId: number,
): Promise<RequirementHistory> {
  return api.get<RequirementHistory>(`${BASE}/requirements/${requirementId}/history`);
}

export async function publishRequirement(
  requirementId: number,
  payload: RequirementTransitionPayload = {},
): Promise<IndustryRequirement> {
  return api.post<IndustryRequirement>(`${BASE}/requirements/${requirementId}/publish`, payload);
}

export async function pauseRequirement(
  requirementId: number,
  payload: RequirementTransitionPayload = {},
): Promise<IndustryRequirement> {
  return api.post<IndustryRequirement>(`${BASE}/requirements/${requirementId}/pause`, payload);
}

export async function resumeRequirement(
  requirementId: number,
  payload: RequirementTransitionPayload = {},
): Promise<IndustryRequirement> {
  return api.post<IndustryRequirement>(`${BASE}/requirements/${requirementId}/resume`, payload);
}

export async function closeRequirement(
  requirementId: number,
  payload: RequirementTransitionPayload = {},
): Promise<IndustryRequirement> {
  return api.post<IndustryRequirement>(`${BASE}/requirements/${requirementId}/close`, payload);
}

export async function deactivateRequirement(
  requirementId: number,
): Promise<IndustryRequirement> {
  return closeRequirement(requirementId);
}

export async function listPendingIndustries(): Promise<Industry[]> {
  return fetchAllIndustries(`${BASE}/admin/pending`);
}

export interface VerificationDecisionPayload {
  reason?: string | null;
  evidence_type?: string | null;
  evidence_reference?: string | null;
  notes?: string | null;
}

export async function submitIndustryForReview(industryId: number): Promise<Industry> {
  return api.post<Industry>(`${BASE}/${industryId}/submit-review`, {});
}

export async function verifyIndustry(
  industryId: number,
  approved: boolean,
  decision?: VerificationDecisionPayload,
): Promise<Industry> {
  return api.post<Industry>(
    `${BASE}/${industryId}/verify?approved=${approved ? 'true' : 'false'}`,
    decision ?? {},
  );
}

export async function suspendIndustry(
  industryId: number,
  reason: string,
  notes?: string | null,
): Promise<Industry> {
  return api.post<Industry>(`${BASE}/${industryId}/suspend`, { reason, notes });
}

export async function reinstateIndustry(
  industryId: number,
  reason?: string | null,
  notes?: string | null,
): Promise<Industry> {
  return api.post<Industry>(`${BASE}/${industryId}/reinstate`, { reason, notes });
}

export async function getIndustryVerificationHistory(
  industryId: number,
): Promise<VerificationHistory> {
  return api.get<VerificationHistory>(`${BASE}/${industryId}/verification-history`);
}

export async function listVerificationHistory(
  industryId?: number,
): Promise<VerificationHistoryList> {
  return api.get<VerificationHistoryList>(`${BASE}/admin/history`, {
    industry_id: industryId,
  });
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

export interface RequirementMatchQuery {
  state?: string;
  district?: string;
  min_quantity_kg?: number;
  grade?: string;
  sort_by?: MatchSort;
  eligible_only?: boolean;
  min_score?: number;
}

/**
 * Industry-side matching for one procurement requirement.
 *
 * Only the owning buyer or an administrator may read this projection; farmer
 * identity and contact details are never included.
 */
export async function matchRequirement(
  requirementId: number,
  query: RequirementMatchQuery = {},
): Promise<RequirementMatchListResponse> {
  return api.get<RequirementMatchListResponse>(
    `${BASE}/requirements/${requirementId}/matches`,
    query as Record<string, string | number | boolean>,
  );
}

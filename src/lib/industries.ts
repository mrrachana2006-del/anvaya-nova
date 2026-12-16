/**
 * B2B industry discovery types and presentation helpers (Phase B).
 *
 * Pure and framework-free so labels, tones and action rules can be unit-tested without React.
 */

export type IndustryCategoryValue =
  | 'food_processing'
  | 'flour_mill'
  | 'rice_mill'
  | 'oil_processing'
  | 'fruit_processing'
  | 'vegetable_processing'
  | 'dehydration'
  | 'pulp_and_puree'
  | 'wholesale_buyer'
  | 'retail_buyer';

export const INDUSTRY_CATEGORY_LABELS: Record<string, string> = {
  food_processing: 'Food processing',
  flour_mill: 'Flour mill',
  rice_mill: 'Rice mill',
  oil_processing: 'Oil processing',
  fruit_processing: 'Fruit processing',
  vegetable_processing: 'Vegetable processing',
  dehydration: 'Dehydration unit',
  pulp_and_puree: 'Pulp & purée plant',
  wholesale_buyer: 'Wholesale buyer',
  retail_buyer: 'Retail buyer',
};

export const INDUSTRY_CATEGORY_OPTIONS = Object.entries(INDUSTRY_CATEGORY_LABELS).map(
  ([value, label]) => ({ value, label }),
);

export type VerificationState = 'pending' | 'verified' | 'rejected' | 'suspended';
export type WorkflowState =
  | 'registered'
  | 'under_review'
  | 'verified'
  | 'rejected'
  | 'suspended';
export type MatchStatus = 'matched' | 'partial' | 'not_matched';
export type MatchSort = 'score' | 'distance';
export type MatchFactor =
  | 'commodity'
  | 'quality'
  | 'quantity'
  | 'location'
  | 'distance'
  | 'price'
  | 'availability';
export type Tone = 'success' | 'warning' | 'danger' | 'info' | 'neutral';

export const VERIFICATION_LABELS: Record<string, string> = {
  pending: 'Pending verification',
  verified: 'Verified by administrator',
  rejected: 'Rejected',
  suspended: 'Suspended',
};

export const WORKFLOW_LABELS: Record<string, string> = {
  registered: 'Registered — awaiting review submission',
  under_review: 'Under review',
  verified: 'Verified',
  rejected: 'Rejected',
  suspended: 'Suspended',
};

export const MATCH_STATUS_LABELS: Record<string, string> = {
  matched: 'Matches all declared criteria',
  partial: 'More information needed',
  not_matched: 'Not a match',
};

export interface IndustryRequirement {
  id: number;
  industry_id: number;
  crop_id: string;
  variety: string | null;
  required_grades: string;
  min_freshness_pct: number | null;
  min_quantity_kg: number;
  max_quantity_kg: number | null;
  offered_price_per_kg: number | null;
  procurement_frequency: string | null;
  delivery_terms: string | null;
  preferred_state: string | null;
  preferred_district: string | null;
  max_distance_km: number | null;
  processing_purpose: string | null;
  valid_from: string | null;
  valid_to: string | null;
  is_active: boolean;
  is_currently_valid: boolean;
  /** Stage 6.2 lifecycle metadata. Optional so older payloads remain readable. */
  status?: RequirementStatusValue;
  title?: string | null;
  total_quantity_kg?: number | null;
  quantity_unit?: string;
  currency?: string;
  price_unit?: string;
  price_type?: string;
  min_price_per_kg?: number | null;
  max_price_per_kg?: number | null;
  price_updated_at?: string | null;
  collection_location?: string | null;
  quality_requirements?: string | null;
  moisture_max_pct?: number | null;
  published_at?: string | null;
  paused_at?: string | null;
  closed_at?: string | null;
  expired_at?: string | null;
  created_by?: number | null;
  version?: number;
  created_at: string;
  updated_at: string;
}

export type RequirementStatusValue = 'draft' | 'published' | 'paused' | 'closed' | 'expired';

export const REQUIREMENT_STATUS_LABELS: Record<string, string> = {
  draft: 'Draft',
  published: 'Published',
  paused: 'Paused',
  closed: 'Closed',
  expired: 'Expired',
};

export function requirementStatusLabel(status: string | null | undefined): string {
  if (!status) return 'Unknown';
  return REQUIREMENT_STATUS_LABELS[status] ?? status.replace(/_/g, ' ');
}

export function requirementStatusTone(status: string | null | undefined): Tone {
  switch (status) {
    case 'published':
      return 'success';
    case 'draft':
      return 'info';
    case 'paused':
      return 'warning';
    case 'closed':
    case 'expired':
      return 'danger';
    default:
      return 'neutral';
  }
}

export function canEditRequirement(requirement: IndustryRequirement): boolean {
  const status = requirement.status ?? (requirement.is_active ? 'published' : 'draft');
  return status === 'draft' || status === 'published' || status === 'paused';
}

export function canPublishRequirementStatus(requirement: IndustryRequirement): boolean {
  return (requirement.status ?? '') === 'draft';
}

export function canPauseRequirement(requirement: IndustryRequirement): boolean {
  return requirement.status === 'published';
}

export function canResumeRequirement(requirement: IndustryRequirement): boolean {
  return requirement.status === 'paused';
}

export function canCloseRequirement(requirement: IndustryRequirement): boolean {
  return (
    requirement.status === 'draft' ||
    requirement.status === 'published' ||
    requirement.status === 'paused'
  );
}

export interface RequirementHistoryEvent {
  id: number;
  requirement_id: number;
  action: string;
  from_status: string | null;
  to_status: string | null;
  actor_user_id: number | null;
  actor_role: string | null;
  reason: string | null;
  changes: string | null;
  created_at: string;
}

export interface RequirementHistory {
  requirement_id: number;
  total: number;
  items: RequirementHistoryEvent[];
}

export interface RequirementListResponse {
  total: number;
  page: number;
  page_size: number;
  items: IndustryRequirement[];
}

export interface Industry {
  id: number;
  buyer_id: number;
  industry_name: string;
  category: string;
  description: string | null;
  address_line: string | null;
  city: string | null;
  state: string | null;
  district: string | null;
  pin_code: string | null;
  latitude: number | null;
  longitude: number | null;
  annual_capacity_mt: number | null;
  contact_person: string | null;
  contact_phone: string | null;
  contact_email: string | null;
  website: string | null;
  acceptable_defects: string | null;
  processing_purpose: string | null;
  pickup_available: boolean | null;
  business_registration_number: string | null;
  business_registration_type: string | null;
  gstin: string | null;
  supported_commodities: string[];
  processing_capacity_note: string | null;
  data_origin: string;
  verification: string;
  workflow_state: WorkflowState | string;
  review_started_at: string | null;
  reviewed_at: string | null;
  reviewed_by: number | null;
  verification_note: string | null;
  suspended_at: string | null;
  is_active: boolean;
  is_demonstration: boolean;
  contact_visible: boolean;
  requirements: IndustryRequirement[];
  created_at: string;
  updated_at: string;
}

export interface VerificationEvent {
  id: number;
  industry_id: number;
  action: string;
  from_state: string | null;
  to_state: string | null;
  actor_user_id: number | null;
  actor_role: string | null;
  reason: string | null;
  evidence_type: string | null;
  evidence_reference: string | null;
  notes: string | null;
  created_at: string;
}

export interface VerificationHistory {
  industry_id: number;
  total: number;
  items: VerificationEvent[];
}

export interface VerificationHistoryList {
  total: number;
  page: number;
  page_size: number;
  items: VerificationEvent[];
}

export interface IndustryListResponse {
  total: number;
  page: number;
  page_size: number;
  items: Industry[];
}

export interface MatchCriterion {
  criterion: string;
  matched: boolean;
  detail: string;
}

/** One weighted factor behind an explainable matching score. */
export interface MatchScoreFactor {
  /** commodity | quality | quantity | location | distance | price | availability */
  factor: string;
  label: string;
  weight: number;
  /** matched | unmet | missing | not_applicable */
  status: string;
  contribution: number;
  detail: string;
}

export interface MatchResult {
  industry_id: number;
  industry_name: string;
  requirement_id: number;
  industry_category: string;
  state: string | null;
  district: string | null;
  match_status: MatchStatus | string;
  match_score: number | null;
  matched_criteria: MatchCriterion[];
  unmatched_criteria: MatchCriterion[];
  missing_information: string[];
  reasons: string[];
  rejection_reasons: string[];
  verification: string;
  data_origin: string;
  source: string;
  contact_available: boolean;
  contact_phone: string | null;
  contact_email: string | null;
  website: string | null;
  disclaimer: string;

  // ---- Stage 6.4 explainability and requirement detail --------------------
  eligible: boolean;
  score_breakdown: MatchScoreFactor[];
  unmet_requirements: string[];
  explanation: string;
  distance_km: number | null;
  quantity_kg: number | null;
  required_min_quantity_kg: number | null;
  required_max_quantity_kg: number | null;
  remaining_capacity_kg: number | null;
  required_grades: string | null;
  min_freshness_pct: number | null;
  max_distance_km: number | null;
  offered_price_per_kg: number | null;
  price_type: string | null;
  price_note: string | null;
  quality_source: string | null;
  quality_certified: boolean;
}

/**
 * Industry-side projection of a matching farmer listing.
 *
 * It intentionally omits farmer identity, phone numbers and e-mail addresses.
 */
export interface ListingMatchResult {
  listing_id: number;
  listing_code: string;
  title: string | null;
  crop_id: string;
  variety: string | null;
  grade: string | null;
  freshness_label: string | null;
  freshness_score: number | null;
  quantity_kg: number;
  unit: string;
  available_from: string | null;
  available_until: string | null;
  state: string | null;
  district: string | null;
  village: string | null;
  collection_location: string | null;
  asking_price_per_kg: number | null;
  price_unit: string;
  quality_source: string | null;
  quality_certified: boolean;
  distance_km: number | null;
  match_status: MatchStatus | string;
  match_score: number | null;
  eligible: boolean;
  matched_criteria: MatchCriterion[];
  unmatched_criteria: MatchCriterion[];
  missing_information: string[];
  reasons: string[];
  rejection_reasons: string[];
  unmet_requirements: string[];
  score_breakdown: MatchScoreFactor[];
  explanation: string;
  disclaimer: string;
}

export interface RequirementMatchListResponse {
  requirement_id: number;
  industry_id: number;
  total: number;
  eligible_total: number;
  sort_by: MatchSort;
  items: ListingMatchResult[];
}

export interface ContactDetails {
  industry_id: number;
  industry_name: string;
  verification: string;
  contact_person: string | null;
  contact_phone: string | null;
  contact_email: string | null;
  website: string | null;
  note: string;
}

export interface MatchRequestPayload {
  listing_code?: string;
  crop_id?: string;
  variety?: string | null;
  grade?: string | null;
  freshness_score?: number | null;
  defects_pct?: number | null;
  quantity_kg?: number | null;
  asking_price_per_kg?: number | null;
  state?: string | null;
  district?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  max_distance_km?: number | null;
  quality_source?: string | null;
  quality_certified?: boolean;
  sort_by?: MatchSort;
  eligible_only?: boolean;
  min_score?: number | null;
  weights?: Partial<Record<MatchFactor, number>> | null;
}

export function categoryLabel(category: string | null | undefined): string {
  if (!category) return 'Unclassified';
  return INDUSTRY_CATEGORY_LABELS[category] ?? category.replace(/_/g, ' ');
}

export function verificationLabel(verification: string | null | undefined): string {
  if (!verification) return 'Unknown';
  return VERIFICATION_LABELS[verification] ?? verification.replace(/_/g, ' ');
}

export function verificationTone(verification: string | null | undefined): Tone {
  switch (verification) {
    case 'verified':
      return 'success';
    case 'pending':
      return 'warning';
    case 'rejected':
    case 'suspended':
      return 'danger';
    default:
      return 'neutral';
  }
}

export function workflowStateLabel(state: string | null | undefined): string {
  if (!state) return 'Unknown';
  return WORKFLOW_LABELS[state] ?? state.replace(/_/g, ' ');
}

export function workflowStateTone(state: string | null | undefined): Tone {
  switch (state) {
    case 'verified':
      return 'success';
    case 'under_review':
      return 'info';
    case 'registered':
      return 'warning';
    case 'rejected':
    case 'suspended':
      return 'danger';
    default:
      return 'neutral';
  }
}

export function canSubmitForReview(
  industry: Pick<Industry, 'workflow_state' | 'is_demonstration' | 'is_active'>,
): boolean {
  return (
    !industry.is_demonstration &&
    industry.is_active &&
    (industry.workflow_state === 'registered' || industry.workflow_state === 'rejected')
  );
}

export function matchStatusLabel(status: string | null | undefined): string {
  if (!status) return 'Not evaluated';
  return MATCH_STATUS_LABELS[status] ?? status.replace(/_/g, ' ');
}

export function matchStatusTone(status: string | null | undefined): Tone {
  switch (status) {
    case 'matched':
      return 'success';
    case 'partial':
      return 'warning';
    case 'not_matched':
      return 'danger';
    default:
      return 'neutral';
  }
}

export function isVerified(industry: Pick<Industry, 'verification'>): boolean {
  return industry.verification === 'verified';
}

export function canPublishRequirement(
  industry: Pick<Industry, 'verification' | 'is_active'>,
): boolean {
  return industry.verification === 'verified' && industry.is_active;
}

export function formatPricePerKg(value: number | null | undefined): string {
  if (value == null) return 'Not published';
  return `₹${Number(value).toLocaleString('en-IN', { maximumFractionDigits: 2 })}/kg`;
}

export function formatPriceRange(
  offered: number | null | undefined,
  min: number | null | undefined,
  max: number | null | undefined,
): string {
  if (min != null && max != null) {
    return `${formatPricePerKg(min)} – ${formatPricePerKg(max)}`;
  }
  if (min != null) return `From ${formatPricePerKg(min)}`;
  if (max != null) return `Up to ${formatPricePerKg(max)}`;
  return formatPricePerKg(offered);
}

export function formatTotalQuantity(
  total: number | null | undefined,
  unit?: string | null,
): string {
  if (total == null) return 'Not published';
  return `${Number(total).toLocaleString('en-IN')} ${unit ?? 'kg'}`;
}

export function formatQuantityRange(
  min: number | null | undefined,
  max: number | null | undefined,
): string {
  const low = min ?? 0;
  if (max == null) return `≥ ${Number(low).toLocaleString('en-IN')} kg`;
  return `${Number(low).toLocaleString('en-IN')} – ${Number(max).toLocaleString('en-IN')} kg`;
}

export function formatDistance(value: number | null | undefined): string {
  if (value == null) return 'No distance limit';
  return `Within ${Number(value).toLocaleString('en-IN')} km`;
}

export function formatValidity(from: string | null, to: string | null): string {
  if (!from && !to) return 'No validity window published';
  if (from && to) return `${from} → ${to}`;
  return from ? `From ${from}` : `Until ${to}`;
}

export function gradeList(requiredGrades: string | null | undefined): string[] {
  return (requiredGrades ?? '')
    .split(',')
    .map((grade) => grade.trim().toUpperCase())
    .filter(Boolean);
}

/** Requirement is matchable only when the industry is verified and it is published. */
export function requirementIsLive(requirement: IndustryRequirement): boolean {
  const status = requirement.status ?? (requirement.is_active ? 'published' : 'draft');
  return status === 'published' && requirement.is_active && requirement.is_currently_valid;
}

export function sortMatches(results: MatchResult[]): MatchResult[] {
  const rank: Record<string, number> = { matched: 0, partial: 1, not_matched: 2 };
  return [...results].sort((a, b) => {
    const delta = (rank[a.match_status] ?? 3) - (rank[b.match_status] ?? 3);
    if (delta !== 0) return delta;
    return (b.match_score ?? 0) - (a.match_score ?? 0);
  });
}

export const MATCH_FACTOR_LABELS: Record<string, string> = {
  commodity: 'Commodity compatibility',
  quality: 'Quality compatibility',
  quantity: 'Quantity compatibility',
  location: 'Location compatibility',
  distance: 'Distance',
  price: 'Price compatibility',
  availability: 'Procurement availability',
};

export function factorStatusLabel(status: string | null | undefined): string {
  switch (status) {
    case 'matched':
      return 'Satisfied';
    case 'unmet':
      return 'Not satisfied';
    case 'missing':
      return 'Unknown';
    case 'not_applicable':
      return 'Not applicable';
    default:
      return status ? status.replace(/_/g, ' ') : 'Not evaluated';
  }
}

export function factorStatusTone(status: string | null | undefined): Tone {
  switch (status) {
    case 'matched':
      return 'success';
    case 'unmet':
      return 'danger';
    case 'missing':
      return 'warning';
    default:
      return 'neutral';
  }
}

export function qualitySourceLabel(source: string | null | undefined): string {
  switch (source) {
    case 'ai_assisted':
      return 'AI-assisted farmer assessment';
    case 'manual_declared':
      return 'Farmer-declared quality';
    case 'farmer_declared':
      return 'Farmer-declared quality';
    default:
      return 'Quality source not recorded';
  }
}

/** Human distance for a computed value; never invents one when it is null. */
export function formatDistanceKm(value: number | null | undefined): string {
  if (value == null) return 'Distance unavailable';
  return `${Number(value).toLocaleString('en-IN', { maximumFractionDigits: 1 })} km away`;
}

export interface FarmerMatchFilters {
  eligibleOnly?: boolean;
  minScore?: number | null;
}

/** Apply the farmer-side eligibility and minimum-score filters client-side. */
export function filterMatches(
  results: MatchResult[],
  filters: FarmerMatchFilters = {},
): MatchResult[] {
  return results.filter((result) => {
    if (filters.eligibleOnly && !result.eligible) return false;
    if (filters.minScore != null && (result.match_score ?? -1) < filters.minScore) return false;
    return true;
  });
}

export function sortMatchesBy(results: MatchResult[], sortBy: MatchSort): MatchResult[] {
  const rank: Record<string, number> = { matched: 0, partial: 1, not_matched: 2 };
  return [...results].sort((a, b) => {
    if (sortBy === 'distance') {
      const aDistance = a.distance_km;
      const bDistance = b.distance_km;
      if (aDistance == null && bDistance != null) return 1;
      if (aDistance != null && bDistance == null) return -1;
      if (aDistance != null && bDistance != null && aDistance !== bDistance) {
        return aDistance - bDistance;
      }
    }
    const delta = (rank[a.match_status] ?? 3) - (rank[b.match_status] ?? 3);
    if (delta !== 0) return delta;
    return (b.match_score ?? 0) - (a.match_score ?? 0);
  });
}

export interface ListingMatchFilters {
  state?: string;
  district?: string;
  grade?: string;
  minQuantityKg?: number | null;
  eligibleOnly?: boolean;
  minScore?: number | null;
}

/** Apply the industry-side filters to a fetched listing-match page. */
export function filterListingMatches(
  items: ListingMatchResult[],
  filters: ListingMatchFilters = {},
): ListingMatchResult[] {
  const state = filters.state?.trim().toLowerCase();
  const district = filters.district?.trim().toLowerCase();
  const grade = filters.grade?.trim().toUpperCase();
  return items.filter((item) => {
    if (state && (item.state ?? '').toLowerCase() !== state) return false;
    if (district && (item.district ?? '').toLowerCase() !== district) return false;
    if (grade && (item.grade ?? '').toUpperCase() !== grade) return false;
    if (filters.minQuantityKg != null && item.quantity_kg < filters.minQuantityKg) return false;
    if (filters.eligibleOnly && !item.eligible) return false;
    if (filters.minScore != null && (item.match_score ?? -1) < filters.minScore) return false;
    return true;
  });
}

export function sortListingMatches(
  items: ListingMatchResult[],
  sortBy: MatchSort,
): ListingMatchResult[] {
  const rank: Record<string, number> = { matched: 0, partial: 1, not_matched: 2 };
  return [...items].sort((a, b) => {
    if (sortBy === 'distance') {
      const aDistance = a.distance_km;
      const bDistance = b.distance_km;
      if (aDistance == null && bDistance != null) return 1;
      if (aDistance != null && bDistance == null) return -1;
      if (aDistance != null && bDistance != null && aDistance !== bDistance) {
        return aDistance - bDistance;
      }
    }
    const delta = (rank[a.match_status] ?? 3) - (rank[b.match_status] ?? 3);
    if (delta !== 0) return delta;
    return (b.match_score ?? 0) - (a.match_score ?? 0);
  });
}

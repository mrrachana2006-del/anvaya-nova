export type PageId =
  | 'dashboard'
  | 'quality-analyzer'
  | 'quality-history'
  | 'mandi-analysis'
  | 'decision-support'
  | 'procurement'
  | 'negotiations'
  | 'settlement-slip'
  | 'grade-wise'
  | 'post-harvest'
  | 'reports'
  | 'admin'
  | 'value-addition'
  | 'industry-connect'
  | 'b2c-selling'
  | 'contracts'
  | 'deliveries'
  | 'profile'
  | 'settings'
  | 'buyer-dashboard'
  | 'buyer-requirements'
  | 'buyer-offers'
  | 'buyer-contracts'
  | 'buyer-deliveries'
  | 'buyer-profile'
  | 'farmer-listings'
  | 'buyer-listings'
  | 'admin-users'
  | 'admin-buyers'
  | 'admin-crops'
  | 'admin-market'
  | 'admin-audit';

export type DeliveryStatusValue =
  | 'scheduled'
  | 'ready_for_dispatch'
  | 'dispatched'
  | 'in_transit'
  | 'delivered'
  | 'partially_received'
  | 'received'
  | 'rejected'
  | 'cancelled';

export interface DeliveryRecord {
  id: number;
  delivery_code: string | null;
  contract_id: number;
  contract_code: string | null;
  status: DeliveryStatusValue | string;
  quantity_kg: number | null;
  unit: string | null;
  crop_id: string | null;
  crop_name: string | null;
  variety: string | null;
  agreed_grade: string | null;
  agreed_price_per_kg: number | null;
  gross_amount: number | null;
  delivery_location: string | null;
  scheduled_date: string | null;
  expected_arrival_date: string | null;
  dispatched_at: string | null;
  received_at: string | null;
  vehicle_number: string | null;
  driver_name: string | null;
  transport_reference: string | null;
  net_received_kg: number | null;
  buyer_notes: string | null;
  farmer_notes: string | null;
  dispatch_evidence_path: string | null;
  loading_evidence_path: string | null;
  receipt_evidence_path: string | null;
  created_at: string;
  updated_at: string;
}

export interface DeliveryListResponse {
  total: number;
  page: number;
  page_size: number;
  items: DeliveryRecord[];
}

export interface DeliveryHistoryEntry {
  delivery_id: number;
  action: string;
  status: string | null;
  previous_status: string | null;
  actor_user_id: number | null;
  actor_role: string | null;
  created_at: string;
}

export interface LotInfo {
  id: string;
  name: string;
  weightKg: number;
  harvestDate: string;
  location: string;
  status: string;
  calibrated: boolean;
  freshnessScore: number;
  gradeA: number;
  gradeB: number;
  gradeC: number;
  culls: number;
}

export interface MandiPriceItem {
  id: string;
  name: string;
  isBase?: boolean;
  isOptimal?: boolean;
  tag?: string;
  modalPrice: number;
  netSpread: number;
  distanceKm: number;
  freightAndTolls: number;
  netRealization: number;
  volumeQtl: number;
  status?: string;
}

export interface BuyerListing {
  id: string;
  name: string;
  hub: string;
  distanceKm: number;
  demandSpec: string;
  targetGrade: string;
  procurementRate: number;
  contractCode?: string;
  verified: boolean;
  rfpVolume?: string;
  totalCommittedMt?: number;
  currentSuppliedMt?: number;
  progressPercent?: number;
}

export interface ActivityLogItem {
  id: string;
  title: string;
  description: string;
  timestamp: string;
  type: 'success' | 'alert' | 'info';
}

/** Lifecycle of a farmer-declared produce listing. */
export type ListingStatusValue =
  | 'draft'
  | 'published'
  | 'active'
  | 'partially_available'
  | 'matched'
  | 'sold'
  | 'withdrawn'
  | 'inactive'
  | 'expired';

export interface ListingQuality {
  analysis_id: number;
  analysis_code: string;
  crop_id: string;
  status: string;
  source: string;
  grade: string | null;
  freshness: string | null;
  detected_count: number;
  fresh_count: number;
  rotten_count: number;
  marketable_recovery_percentage: number | null;
  analysis_date: string | null;
  model_name: string | null;
  independently_verified: boolean;
  disclaimer: string;
}

export interface ListingEvent {
  id: number;
  action: string;
  from_status: string | null;
  to_status: string | null;
  actor_user_id: number | null;
  actor_role: string | null;
  reason: string | null;
  changes: string | null;
  created_at: string;
}

export interface ListingHistory {
  listing_id: number;
  total: number;
  events: ListingEvent[];
}

/** A farmer-declared lot of produce, as returned by the listings API. */
export interface ProduceListing {
  id: number;
  listing_code: string;
  farmer_id: number;
  title: string | null;
  crop_id: string;
  variety: string | null;
  /** Available quantity in normalized kilograms. */
  quantity_kg: number;
  /** Farmer-entered quantity in the farmer's chosen unit (kg / quintal / tonne). */
  quantity: number | null;
  unit: string;
  grade: string | null;
  freshness_score: number | null;
  freshness_label: string | null;
  harvest_date: string | null;
  available_from: string | null;
  available_until: string | null;
  state: string | null;
  district: string | null;
  village: string | null;
  collection_location: string | null;
  asking_price_per_kg: number | null;
  price_original: number | null;
  price_unit: string;
  status: ListingStatusValue;
  notes: string | null;
  quality_analysis_id: number | null;
  quality: ListingQuality | null;
  image_paths: string[];
  published_at: string | null;
  withdrawn_at: string | null;
  expired_at: string | null;
  version: number;
  is_expired: boolean;
  created_at: string;
  updated_at: string;
}

export interface ListingListResponse {
  total: number;
  page: number;
  page_size: number;
  items: ProduceListing[];
}

/** Farmer-entered listing payload (quantity is in the chosen unit). */
export interface ListingCreatePayload {
  crop_id: string;
  variety?: string | null;
  quantity: number;
  unit?: string;
  grade?: string | null;
  freshness?: string | null;
  harvest_date?: string | null;
  expected_price?: number | null;
  description?: string | null;
  state?: string | null;
  district?: string | null;
  status?: string;
}

/** Partial update payload for a farmer-owned listing. */
export interface ListingUpdatePayload {
  variety?: string | null;
  quantity?: number | null;
  unit?: string | null;
  grade?: string | null;
  freshness?: string | null;
  harvest_date?: string | null;
  expected_price?: number | null;
  description?: string | null;
  state?: string | null;
  district?: string | null;
}

/** A buyer procurement request expressed against a farmer listing. */
export interface ProcurementRequest {
  id: number;
  request_code: string;
  farmer_id: number;
  listing_id: number;
  crop_id: string;
  quantity_kg: number;
  required_grade: string | null;
  target_price_per_kg: number | null;
  delivery_location: string | null;
  delivery_date: string | null;
  status: string;
  decline_reason: string | null;
  buyer_organization: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProcurementRequestListResponse {
  total: number;
  page: number;
  page_size: number;
  items: ProcurementRequest[];
}

export interface ProcurementRequestCreatePayload {
  listing_id: number;
  quantity_kg: number;
  required_grade?: string | null;
  target_price_per_kg?: number | null;
  delivery_location?: string | null;
  delivery_date: string;
  notes?: string | null;
}

/** One negotiation turn. Counteroffers are new rows linked through parent_offer_id. */
export interface Offer {
  id: number;
  offer_code: string;
  request_id: number;
  request_code: string;
  listing_id: number | null;
  crop_id: string;
  request_quantity_kg: number;
  offered_price_per_kg: number;
  quantity_kg: number;
  delivery_terms: string | null;
  pickup_arranged: boolean;
  message: string | null;
  response_note: string | null;
  parent_offer_id: number | null;
  actor_user_id: number | null;
  actor_role: 'buyer' | 'farmer' | string;
  status: string;
  buyer_organization: string | null;
  created_at: string;
  updated_at: string;
}

export interface OfferListResponse {
  total: number;
  page: number;
  page_size: number;
  items: Offer[];
}

export interface OfferHistoryResponse {
  request_id: number;
  offer_id: number;
  items: Offer[];
}

export interface OfferCreatePayload {
  offered_price_per_kg: number;
  quantity_kg: number;
  delivery_terms?: string | null;
  pickup_arranged?: boolean;
  message?: string | null;
}

export interface OfferCounterPayload {
  offered_price_per_kg: number;
  quantity_kg?: number | null;
  delivery_terms?: string | null;
  message?: string | null;
}

// ============================================================================
// Contracts (Phase 3.2.2.3)
// ============================================================================

export type ContractStatusValue =
  | 'generated'
  | 'pending_confirmation'
  | 'partially_confirmed'
  | 'confirmed'
  | 'cancelled'
  | 'draft'
  | 'active'
  | 'in_transit'
  | 'delivered'
  | 'settled';

/** A frozen agreement generated from one accepted buyer offer. */
export interface ContractRecord {
  id: number;
  contract_code: string;
  request_id: number | null;
  request_code: string | null;
  offer_id: number | null;
  offer_code: string | null;
  buyer_id: number;
  buyer_organization: string | null;
  farmer_id: number;
  farmer_name: string | null;
  crop_id: string;
  crop_name: string | null;
  variety: string | null;
  grade: string | null;
  freshness_label: string | null;
  freshness_score: number | null;
  quantity_kg: number;
  unit: string | null;
  agreed_price_per_kg: number;
  gross_amount: number;
  delivery_location: string | null;
  delivery_window: string | null;
  delivery_date: string | null;
  terms: string | null;
  notes: string | null;
  status: ContractStatusValue | string;
  buyer_confirmed: boolean;
  farmer_confirmed: boolean;
  buyer_confirmed_at: string | null;
  farmer_confirmed_at: string | null;
  cancelled_at: string | null;
  cancelled_by_role: string | null;
  cancellation_reason: string | null;
  signed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ContractListResponse {
  total: number;
  page: number;
  page_size: number;
  items: ContractRecord[];
}



/**
 * B2C direct-selling types and presentation helpers (Phase C).
 *
 * Pure and framework-free so labels and formatting can be unit-tested without React.
 *
 * Vocabulary rule: nothing here ever produces a retail price. A price is either a cited
 * reference recorded by an administrator (`VERIFIED_REFERENCE`) or a figure the farmer typed
 * (`USER_ENTERED`). Every calculation is an `ESTIMATE`.
 */

export type RetailChannelValue =
  | 'direct_consumer'
  | 'local_retailer'
  | 'supermarket'
  | 'online_marketplace'
  | 'farm_gate';

export type PriceProvenance = 'VERIFIED_REFERENCE' | 'USER_ENTERED';

export const RETAIL_CHANNEL_LABELS: Record<string, string> = {
  direct_consumer: 'Direct to consumers',
  local_retailer: 'Local retailer / kirana',
  supermarket: 'Supermarket / organised retail',
  online_marketplace: 'Online marketplace',
  farm_gate: 'Farm-gate pickup',
};

export const CHANNEL_OPTIONS = Object.entries(RETAIL_CHANNEL_LABELS).map(([value, label]) => ({
  value,
  label,
}));

export const PRICE_SOURCE_LABELS: Record<string, string> = {
  VERIFIED_REFERENCE: 'Verified reference',
  USER_ENTERED: 'Your own input',
};

export interface RetailChannel {
  value: string;
  label: string;
  description: string;
  typical_buyer: string;
  requires_packaging: boolean;
}

export interface ChannelListResponse {
  items: RetailChannel[];
  note: string;
}

export interface RetailReference {
  id: number;
  crop_id: string;
  crop_name: string | null;
  variety: string | null;
  grade: string | null;
  channel: string;
  state: string | null;
  district: string | null;
  price_per_kg: number;
  currency: string;
  source_name: string;
  source_url: string | null;
  observed_on: string;
  provenance: string;
  is_active: boolean;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface RetailReferenceListResponse {
  total: number;
  items: RetailReference[];
  note: string | null;
}

export interface SellingPlan {
  listing_id: number;
  channel: string;
  selling_quantity_kg: number | null;
  expected_retail_price_per_kg: number | null;
  retail_price_reference_id: number | null;
  wastage_pct: number;
  packaging_type: string | null;
  packaging_cost_per_kg: number;
  transport_cost_total: number;
  marketing_cost_total: number;
  labour_cost_total: number;
  other_cost_total: number;
  commission_pct: number;
  notes: string | null;
  updated_at: string | null;
}

export interface SellingPlanPayload {
  channel?: string;
  selling_quantity_kg?: number | null;
  expected_retail_price_per_kg?: number | null;
  retail_price_reference_id?: number | null;
  wastage_pct?: number;
  packaging_type?: string | null;
  packaging_cost_per_kg?: number;
  transport_cost_total?: number;
  marketing_cost_total?: number;
  labour_cost_total?: number;
  other_cost_total?: number;
  commission_pct?: number;
  notes?: string | null;
}

export interface Estimate {
  listing_id: number;
  listing_code: string;
  crop_id: string;
  channel: string;
  channel_label: string;
  quantity_kg: number;
  wastage_pct: number;
  sellable_quantity_kg: number;
  retail_price_per_kg: number;
  price_source_label: string;
  price_provenance: PriceProvenance | string;
  reference_id: number | null;
  reference_source_name: string | null;
  reference_observed_on: string | null;
  gross_revenue: number;
  packaging_cost: number;
  commission_amount: number;
  fixed_costs: number;
  total_expenses: number;
  net_return: number;
  net_per_kg: number;
  break_even_price_per_kg: number;
  assumptions: string[];
  provenance: 'ESTIMATE';
  disclaimer: string;
}

export interface CatalogueEntry {
  listing_id: number;
  listing_code: string;
  crop_id: string;
  crop_name: string | null;
  variety: string | null;
  grade: string | null;
  freshness_score: number | null;
  freshness_label: string | null;
  quantity_kg: number;
  asking_price_per_kg: number | null;
  state: string | null;
  district: string | null;
  harvest_date: string | null;
  status: string;
  references: RetailReference[];
  plan: SellingPlan | null;
  note: string | null;
}

export interface CatalogueResponse {
  total: number;
  page: number;
  page_size: number;
  items: CatalogueEntry[];
  note: string | null;
}

export function channelLabel(value: string | null | undefined): string {
  if (!value) return 'Direct to consumers';
  return RETAIL_CHANNEL_LABELS[value] ?? value.replace(/_/g, ' ');
}

export function priceSourceLabel(provenance: string | null | undefined): string {
  if (!provenance) return 'No price source';
  return PRICE_SOURCE_LABELS[provenance] ?? provenance.replace(/_/g, ' ').toLowerCase();
}

/** `₹40/kg` — or `Not supplied` when the value genuinely does not exist. */
export function formatPricePerKg(value: number | null | undefined, currency = 'INR'): string {
  if (value == null) return 'Not supplied';
  const symbol = currency === 'INR' ? '₹' : `${currency} `;
  return `${symbol}${Number(value).toLocaleString('en-IN', { maximumFractionDigits: 2 })}/kg`;
}

export function formatMoney(value: number | null | undefined): string {
  if (value == null) return '—';
  return `₹${Number(value).toLocaleString('en-IN', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  })}`;
}

export function formatKg(value: number | null | undefined): string {
  if (value == null) return '—';
  return `${Number(value).toLocaleString('en-IN', { maximumFractionDigits: 2 })} kg`;
}

export function formatPercent(value: number | null | undefined, digits = 2): string {
  if (value == null) return '—';
  return `${Number(value).toFixed(digits).replace(/\.?0+$/, '')}%`;
}

/** Human sentence for a cited reference: source, place and date, never a bare number. */
export function referenceLine(reference: RetailReference): string {
  const place = [reference.district, reference.state].filter(Boolean).join(', ');
  const parts = [reference.source_name];
  if (place) parts.push(place);
  parts.push(`observed ${reference.observed_on}`);
  return parts.join(' · ');
}

/** True only when the estimate was produced from a cited, administrator-recorded price. */
export function usesVerifiedReference(estimate: Pick<Estimate, 'price_provenance'>): boolean {
  return estimate.price_provenance === 'VERIFIED_REFERENCE';
}

/** A loss is displayed as a loss; it is never hidden or clamped to zero. */
export function netReturnLabel(value: number | null | undefined): string {
  if (value == null) return 'Not calculated';
  if (value < 0) return `Loss of ${formatMoney(Math.abs(value))}`;
  return formatMoney(value);
}

export function netReturnTone(value: number | null | undefined): 'success' | 'danger' | 'neutral' {
  if (value == null) return 'neutral';
  return value < 0 ? 'danger' : 'success';
}

/** A reference whose crop differs from the listing cannot be applied to it. */
export function referenceAppliesToCrop(
  reference: Pick<RetailReference, 'crop_id'>,
  cropId: string | null | undefined,
): boolean {
  if (!cropId) return false;
  return reference.crop_id === cropId;
}

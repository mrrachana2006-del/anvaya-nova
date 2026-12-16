/**
 * Stage 6.6 — negotiation and procurement agreement presentation rules.
 *
 * Kept pure and framework-free so status labels, allowed actions, validation
 * and formatting are unit-testable without a DOM. An accepted proposal records
 * negotiated terms only; an agreement is a separate explicit record and never
 * proves payment, delivery, settlement or legal execution.
 */
import type { Tone } from './industries';

export type NegotiationStatusValue =
  | 'initiated'
  | 'negotiating'
  | 'proposal_submitted'
  | 'counter_proposed'
  | 'agreed'
  | 'rejected'
  | 'cancelled'
  | 'expired';

export type ProposalStatusValue =
  | 'pending'
  | 'countered'
  | 'accepted'
  | 'rejected'
  | 'withdrawn'
  | 'expired';

export type AgreementStatusValue =
  | 'draft'
  | 'confirmed'
  | 'in_progress'
  | 'completed'
  | 'cancelled'
  | 'disputed';

export const NEGOTIATION_STATUS_LABELS: Record<string, string> = {
  initiated: 'Initiated',
  negotiating: 'Negotiating',
  proposal_submitted: 'Proposal submitted',
  counter_proposed: 'Counterproposal',
  agreed: 'Agreed — agreement not created',
  rejected: 'Rejected',
  cancelled: 'Cancelled',
  expired: 'Expired',
};

export const PROPOSAL_STATUS_LABELS: Record<string, string> = {
  pending: 'Awaiting response',
  countered: 'Countered',
  accepted: 'Accepted',
  rejected: 'Rejected',
  withdrawn: 'Withdrawn',
  expired: 'Expired',
};

export const AGREEMENT_STATUS_LABELS: Record<string, string> = {
  draft: 'Draft',
  confirmed: 'Confirmed',
  in_progress: 'In progress',
  completed: 'Completed',
  cancelled: 'Cancelled',
  disputed: 'Disputed',
};

export const NEGOTIATION_STATUS_OPTIONS = Object.entries(
  NEGOTIATION_STATUS_LABELS,
).map(([value, label]) => ({ value, label }));

export const AGREEMENT_STATUS_OPTIONS = Object.entries(
  AGREEMENT_STATUS_LABELS,
).map(([value, label]) => ({ value, label }));

export const NEGOTIATION_DISCLAIMER =
  'A negotiation records proposals and counterproposals between the farmer and the industry. Accepting a proposal does not create an agreement until one is created explicitly, and no payment or delivery is confirmed.';

export const AGREEMENT_DISCLAIMER =
  'A confirmed agreement is a recorded procurement arrangement only. It is not proof of payment, physical delivery, settlement, quality acceptance or legal execution.';

export const NEGOTIATION_UNITS = ['kg', 'quintal', 'tonne'] as const;

const ACTIVE_NEGOTIATION_STATUSES = [
  'initiated',
  'negotiating',
  'proposal_submitted',
  'counter_proposed',
];

export interface NegotiationProposal {
  id: number;
  proposal_code: string;
  negotiation_id: number;
  parent_proposal_id: number | null;
  actor_user_id: number | null;
  actor_role: string;
  quantity: number;
  unit: string;
  quantity_kg: number;
  price_per_unit: number;
  price_per_kg: number;
  currency: string;
  total_value: number;
  collection_or_delivery_date: string | null;
  location: string | null;
  terms: string | null;
  status: ProposalStatusValue | string;
  status_changed_at: string | null;
  created_at: string;
}

export interface Negotiation {
  id: number;
  negotiation_code: string;
  status: NegotiationStatusValue | string;
  is_terminal: boolean;
  awaiting_party: string | null;
  version: number;
  enquiry_id: number;
  enquiry_code: string | null;
  farmer_id: number;
  farmer_name: string | null;
  farmer_code: string | null;
  listing_id: number;
  listing_code: string;
  listing_title: string | null;
  industry_id: number;
  industry_name: string | null;
  buyer_id: number;
  buyer_organization: string | null;
  requirement_id: number;
  requirement_title: string | null;
  crop_id: string;
  initiation_note: string | null;
  expires_at: string | null;
  agreed_at: string | null;
  rejected_at: string | null;
  expired_at: string | null;
  cancelled_at: string | null;
  cancelled_by_role: string | null;
  cancellation_reason: string | null;
  proposal_count: number;
  proposals: NegotiationProposal[];
  latest_proposal: NegotiationProposal | null;
  agreement_id: number | null;
  agreement_code: string | null;
  created_at: string;
  updated_at: string;
  disclaimer: string;
}

export interface NegotiationEvent {
  id: number;
  negotiation_id: number;
  proposal_id: number | null;
  action: string;
  from_status: string | null;
  to_status: string | null;
  actor_user_id: number | null;
  actor_role: string | null;
  reason: string | null;
  message: string | null;
  created_at: string;
}

export interface NegotiationListResponse {
  total: number;
  page: number;
  page_size: number;
  items: Negotiation[];
  status_counts: Record<string, number>;
}

export interface NegotiationHistory {
  negotiation_id: number;
  total: number;
  items: NegotiationEvent[];
}

export interface ProposalPayload {
  quantity: number;
  unit: string;
  price_per_unit: number;
  currency: string;
  collection_or_delivery_date?: string | null;
  location?: string | null;
  terms?: string | null;
  parent_proposal_id?: number | null;
}

export interface NegotiationCreatePayload {
  enquiry_id: number;
  message?: string | null;
  expires_at?: string | null;
  initial_proposal?: ProposalPayload | null;
}

export interface NegotiationActionPayload {
  reason?: string | null;
  message?: string | null;
  expected_version?: number;
}

export interface Agreement {
  id: number;
  agreement_code: string;
  status: AgreementStatusValue | string;
  is_terminal: boolean;
  version: number;
  negotiation_id: number;
  negotiation_code: string | null;
  accepted_proposal_id: number;
  proposal_code: string | null;
  enquiry_id: number;
  enquiry_code: string | null;
  farmer_id: number;
  farmer_name: string | null;
  farmer_code: string | null;
  listing_id: number;
  listing_code: string;
  industry_id: number;
  industry_name: string | null;
  buyer_id: number;
  buyer_organization: string | null;
  requirement_id: number;
  crop_id: string;
  quantity: number;
  unit: string;
  quantity_kg: number;
  price_per_unit: number;
  price_per_kg: number;
  currency: string;
  total_value: number;
  collection_or_delivery_date: string | null;
  location: string | null;
  terms: string | null;
  confirmed_at: string | null;
  in_progress_at: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
  disputed_at: string | null;
  cancelled_by_role: string | null;
  cancellation_reason: string | null;
  dispute_reason: string | null;
  created_at: string;
  updated_at: string;
  disclaimer: string;
}

export interface AgreementEvent {
  id: number;
  agreement_id: number;
  action: string;
  from_status: string | null;
  to_status: string | null;
  actor_user_id: number | null;
  actor_role: string | null;
  reason: string | null;
  message: string | null;
  created_at: string;
}

export interface AgreementListResponse {
  total: number;
  page: number;
  page_size: number;
  items: Agreement[];
  status_counts: Record<string, number>;
}

export interface AgreementHistory {
  agreement_id: number;
  total: number;
  items: AgreementEvent[];
}

export interface AgreementCreatePayload {
  negotiation_id: number;
  note?: string | null;
  expected_version?: number;
}

export interface AgreementStatusPayload {
  status: string;
  reason?: string | null;
  message?: string | null;
  expected_version?: number;
}

export function negotiationStatusLabel(status: string | null | undefined): string {
  if (!status) return 'Unknown';
  return NEGOTIATION_STATUS_LABELS[status] ?? status.replace(/_/g, ' ');
}

export function proposalStatusLabel(status: string | null | undefined): string {
  if (!status) return 'Unknown';
  return PROPOSAL_STATUS_LABELS[status] ?? status.replace(/_/g, ' ');
}

export function agreementStatusLabel(status: string | null | undefined): string {
  if (!status) return 'Unknown';
  return AGREEMENT_STATUS_LABELS[status] ?? status.replace(/_/g, ' ');
}

export function negotiationStatusTone(status: string | null | undefined): Tone {
  switch (status) {
    case 'agreed':
      return 'success';
    case 'counter_proposed':
    case 'proposal_submitted':
      return 'warning';
    case 'negotiating':
    case 'initiated':
      return 'info';
    case 'rejected':
    case 'cancelled':
      return 'danger';
    case 'expired':
    default:
      return 'neutral';
  }
}

export function proposalStatusTone(status: string | null | undefined): Tone {
  switch (status) {
    case 'accepted':
      return 'success';
    case 'pending':
      return 'warning';
    case 'countered':
    case 'withdrawn':
    case 'expired':
      return 'neutral';
    case 'rejected':
      return 'danger';
    default:
      return 'info';
  }
}

export function agreementStatusTone(status: string | null | undefined): Tone {
  switch (status) {
    case 'completed':
      return 'success';
    case 'confirmed':
    case 'in_progress':
      return 'info';
    case 'draft':
      return 'warning';
    case 'cancelled':
    case 'disputed':
      return 'danger';
    default:
      return 'neutral';
  }
}

export function isNegotiationActive(
  negotiation: Pick<Negotiation, 'status' | 'is_terminal'>,
): boolean {
  if (negotiation.is_terminal) return false;
  return ACTIVE_NEGOTIATION_STATUSES.includes(negotiation.status);
}

export function negotiationRole(
  role: string | null | undefined,
): 'farmer' | 'buyer' | null {
  if (role === 'farmer') return 'farmer';
  if (role === 'buyer') return 'buyer';
  return null;
}

export function isMyProposal(
  negotiation: Pick<Negotiation, 'latest_proposal'>,
  role: string | null | undefined,
): boolean {
  const party = negotiationRole(role);
  return Boolean(
    party && negotiation.latest_proposal && negotiation.latest_proposal.actor_role === party,
  );
}

export function canSubmitNewProposal(
  negotiation: Pick<Negotiation, 'status' | 'is_terminal' | 'latest_proposal'>,
  role: string | null | undefined,
): boolean {
  if (!negotiationRole(role) || !isNegotiationActive(negotiation)) return false;
  const latest = negotiation.latest_proposal;
  return !latest || latest.status !== 'pending';
}

export function canRespondToProposal(
  negotiation: Pick<Negotiation, 'status' | 'is_terminal' | 'latest_proposal'>,
  role: string | null | undefined,
): boolean {
  if (!negotiationRole(role) || !isNegotiationActive(negotiation)) return false;
  const latest = negotiation.latest_proposal;
  return Boolean(latest && latest.status === 'pending' && latest.actor_role !== role);
}

export const canAcceptProposal = canRespondToProposal;
export const canRejectProposal = canRespondToProposal;
export const canCounterProposal = canRespondToProposal;

export function canWithdrawProposal(
  negotiation: Pick<Negotiation, 'status' | 'is_terminal' | 'latest_proposal'>,
  role: string | null | undefined,
): boolean {
  if (!negotiationRole(role) || !isNegotiationActive(negotiation)) return false;
  const latest = negotiation.latest_proposal;
  return Boolean(latest && latest.status === 'pending' && latest.actor_role === role);
}

export function canCancelNegotiation(
  negotiation: Pick<Negotiation, 'status' | 'is_terminal'>,
  role: string | null | undefined,
): boolean {
  return Boolean(negotiationRole(role)) && isNegotiationActive(negotiation);
}

export function canCreateAgreement(
  negotiation: Pick<Negotiation, 'status' | 'is_terminal' | 'agreement_id'>,
  role: string | null | undefined,
): boolean {
  return (
    Boolean(negotiationRole(role)) &&
    negotiation.status === 'agreed' &&
    !negotiation.agreement_id
  );
}

export function canUpdateAgreement(
  agreement: Pick<Agreement, 'status' | 'is_terminal'>,
  role: string | null | undefined,
): boolean {
  return Boolean(negotiationRole(role)) && !agreement.is_terminal;
}

const AGREEMENT_TRANSITIONS: Record<string, string[]> = {
  draft: ['confirmed', 'cancelled'],
  confirmed: ['in_progress', 'cancelled', 'disputed'],
  in_progress: ['completed', 'cancelled', 'disputed'],
  disputed: ['confirmed', 'in_progress', 'completed', 'cancelled'],
  completed: [],
  cancelled: [],
};

export function nextAgreementStatuses(status: string | null | undefined): string[] {
  if (!status) return [];
  return AGREEMENT_TRANSITIONS[status] ?? [];
}

export function agreementReasonRequired(status: string | null | undefined): boolean {
  return status === 'cancelled' || status === 'disputed';
}

export function formatInr(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  return `₹${Number(value).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
}

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  return Number(value).toLocaleString('en-IN', { maximumFractionDigits: 3 });
}

export function formatQuantity(value: number, unit: string | null | undefined): string {
  return `${formatNumber(value)} ${unit || 'kg'}`;
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—';
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString('en-IN');
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return '—';
  const parsed = new Date(`${value}T00:00:00`);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleDateString('en-IN');
}

export function actorLabel(role: string | null | undefined): string {
  switch (role) {
    case 'farmer':
      return 'Farmer';
    case 'buyer':
    case 'industry':
      return 'Industry';
    case 'admin':
      return 'Administrator';
    case 'system':
      return 'System';
    default:
      return 'Participant';
  }
}

export function negotiationEventLabel(action: string | null | undefined): string {
  switch (action) {
    case 'negotiation_initiated':
      return 'Negotiation started';
    case 'proposal_submitted':
      return 'Proposal submitted';
    case 'proposal_countered':
      return 'Counterproposal submitted';
    case 'proposal_accepted':
      return 'Proposal accepted — terms agreed';
    case 'proposal_rejected':
      return 'Proposal rejected';
    case 'proposal_withdrawn':
      return 'Proposal withdrawn';
    case 'negotiation_rejected':
      return 'Negotiation rejected';
    case 'negotiation_cancelled':
      return 'Negotiation cancelled';
    case 'negotiation_expired':
      return 'Negotiation expired';
    default:
      return action ? action.replace(/_/g, ' ') : 'Activity';
  }
}

export function agreementEventLabel(action: string | null | undefined): string {
  switch (action) {
    case 'agreement_created':
      return 'Agreement recorded';
    case 'agreement_confirmed':
      return 'Recorded agreement confirmed';
    case 'agreement_in_progress':
      return 'Marked in progress';
    case 'agreement_completed':
      return 'Marked completed';
    case 'agreement_cancelled':
      return 'Agreement cancelled';
    case 'agreement_disputed':
      return 'Agreement disputed';
    default:
      return action ? action.replace(/_/g, ' ') : 'Activity';
  }
}

export function negotiationStatusHint(status: string | null | undefined): string {
  switch (status) {
    case 'initiated':
      return 'The thread exists; no proposal has been made yet.';
    case 'proposal_submitted':
      return 'One party has proposed terms and is waiting for a response.';
    case 'counter_proposed':
      return 'A counterproposal is awaiting a response. Earlier terms remain in history.';
    case 'negotiating':
      return 'The parties are still discussing terms.';
    case 'agreed':
      return 'Both parties accepted the same proposal. Create an agreement explicitly to record it.';
    case 'rejected':
      return 'The negotiation ended without an agreement.';
    case 'cancelled':
      return 'A party cancelled the negotiation; the reason is preserved.';
    case 'expired':
      return 'The negotiation passed its expiry date.';
    default:
      return 'Select a negotiation to view its terms and history.';
  }
}

export interface ProposalFormValues {
  quantity: string;
  unit: string;
  price_per_unit: string;
  collection_or_delivery_date: string;
  location: string;
  terms: string;
}

export interface ProposalValidation {
  errors: Record<string, string>;
  payload?: ProposalPayload;
}

function decimalPlaces(value: number): number {
  const text = String(value);
  const dot = text.indexOf('.');
  return dot === -1 ? 0 : text.length - dot - 1;
}

function todayIso(today?: Date): string {
  const value = today ?? new Date();
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, '0');
  const day = String(value.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

/**
 * Validate a proposal form. The server repeats every rule; this only prevents
 * avoidable round-trips and keeps the error next to the field.
 */
export function validateProposalForm(
  values: ProposalFormValues,
  options: { today?: Date; parentProposalId?: number | null } = {},
): ProposalValidation {
  const errors: Record<string, string> = {};
  const quantity = Number(values.quantity);
  if (!values.quantity.trim()) {
    errors.quantity = 'Enter a quantity.';
  } else if (!Number.isFinite(quantity) || quantity <= 0) {
    errors.quantity = 'Quantity must be greater than zero.';
  } else if (quantity > 1_000_000_000) {
    errors.quantity = 'Quantity is too large.';
  } else if (decimalPlaces(quantity) > 3) {
    errors.quantity = 'Quantity may have at most three decimal places.';
  }

  const unit = values.unit.trim().toLowerCase() === 'ton'
    ? 'tonne'
    : values.unit.trim().toLowerCase();
  if (!(NEGOTIATION_UNITS as readonly string[]).includes(unit)) {
    errors.unit = 'Choose kg, quintal or tonne.';
  }

  const price = Number(values.price_per_unit);
  if (!values.price_per_unit.trim()) {
    errors.price_per_unit = 'Enter a price per unit.';
  } else if (!Number.isFinite(price) || price <= 0) {
    errors.price_per_unit = 'Price must be greater than zero.';
  } else if (price > 100_000_000) {
    errors.price_per_unit = 'Price is too large.';
  } else if (decimalPlaces(price) > 2) {
    errors.price_per_unit = 'Price may have at most two decimal places.';
  }

  if (values.collection_or_delivery_date) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(values.collection_or_delivery_date)) {
      errors.collection_or_delivery_date = 'Use a valid date.';
    } else if (values.collection_or_delivery_date < todayIso(options.today)) {
      errors.collection_or_delivery_date = 'The date cannot be in the past.';
    }
  }

  if (Object.keys(errors).length > 0) {
    return { errors };
  }

  return {
    errors: {},
    payload: {
      quantity,
      unit,
      price_per_unit: price,
      currency: 'INR',
      collection_or_delivery_date: values.collection_or_delivery_date || null,
      location: values.location.trim() || null,
      terms: values.terms.trim() || null,
      parent_proposal_id: options.parentProposalId ?? null,
    },
  };
}

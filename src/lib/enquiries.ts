/**
 * Stage 6.5 — farmer enquiries and industry responses.
 *
 * Pure presentation types and rules so status labels, tones and allowed actions
 * can be unit-tested without React. An accepted enquiry is deliberately treated
 * as recorded buyer interest only — never a purchase, contract or committed
 * quantity.
 */
import type { Tone } from './industries';

export type EnquiryStatusValue =
  | 'submitted'
  | 'under_review'
  | 'information_requested'
  | 'accepted'
  | 'rejected'
  | 'withdrawn';

export const ENQUIRY_STATUS_LABELS: Record<string, string> = {
  submitted: 'Submitted',
  under_review: 'Under review',
  information_requested: 'Information requested',
  accepted: 'Accepted — interest only',
  rejected: 'Rejected',
  withdrawn: 'Withdrawn',
};

export const ENQUIRY_STATUS_OPTIONS = Object.entries(ENQUIRY_STATUS_LABELS).map(
  ([value, label]) => ({ value, label }),
);

export const ENQUIRY_DISCLAIMER =
  'An accepted enquiry records buyer interest only. It is not a purchase, procurement agreement, contract, committed quantity, payment or delivery.';

export interface EnquiryListingSnapshot {
  listing_id: number;
  listing_code: string;
  title: string | null;
  crop_id: string;
  variety: string | null;
  grade: string | null;
  quantity_kg: number | null;
  unit: string;
  available_from: string | null;
  available_until: string | null;
  state: string | null;
  district: string | null;
  village: string | null;
  collection_location: string | null;
  asking_price_per_kg: number | null;
  price_unit: string;
  status: string;
}

export interface EnquiryRequirementSnapshot {
  requirement_id: number;
  industry_id: number;
  title: string | null;
  crop_id: string;
  variety: string | null;
  required_grades: string;
  min_quantity_kg: number;
  max_quantity_kg: number | null;
  offered_price_per_kg: number | null;
  price_unit: string;
  price_type: string;
  valid_from: string | null;
  valid_to: string | null;
  status: string;
}

export interface Enquiry {
  id: number;
  enquiry_code: string;
  status: EnquiryStatusValue | string;
  is_terminal: boolean;
  awaits_farmer_response: boolean;
  message: string | null;
  last_response: string | null;
  last_farmer_message: string | null;
  version: number;

  farmer_id: number;
  farmer_name: string | null;
  farmer_code: string | null;
  listing_id: number;
  listing_code: string;
  industry_id: number;
  industry_name: string | null;
  industry_category: string | null;
  buyer_id: number;
  requirement_id: number;
  crop_id: string;
  quantity_kg: number | null;

  listing: EnquiryListingSnapshot;
  requirement: EnquiryRequirementSnapshot;

  submitted_at: string | null;
  review_started_at: string | null;
  information_requested_at: string | null;
  accepted_at: string | null;
  rejected_at: string | null;
  withdrawn_at: string | null;
  created_at: string;
  updated_at: string;
  disclaimer: string;
}

export interface EnquiryEvent {
  id: number;
  enquiry_id: number;
  action: string;
  from_status: string | null;
  to_status: string | null;
  actor_user_id: number | null;
  actor_role: string | null;
  reason: string | null;
  message: string | null;
  created_at: string;
}

export interface EnquiryListResponse {
  total: number;
  page: number;
  page_size: number;
  items: Enquiry[];
  status_counts: Record<string, number>;
}

export interface EnquiryHistory {
  enquiry_id: number;
  total: number;
  items: EnquiryEvent[];
}

export interface EnquiryCreatePayload {
  listing_code: string;
  requirement_id: number;
  message?: string | null;
}

export interface EnquiryActionPayload {
  reason?: string | null;
  message?: string | null;
  expected_version?: number;
}

export function enquiryStatusLabel(status: string | null | undefined): string {
  if (!status) return 'Unknown';
  return ENQUIRY_STATUS_LABELS[status] ?? status.replace(/_/g, ' ');
}

export function enquiryStatusTone(status: string | null | undefined): Tone {
  switch (status) {
    case 'accepted':
      return 'success';
    case 'under_review':
      return 'info';
    case 'information_requested':
      return 'warning';
    case 'rejected':
      return 'danger';
    case 'withdrawn':
      return 'neutral';
    case 'submitted':
    default:
      return 'info';
  }
}

export function isEnquiryTerminal(enquiry: Pick<Enquiry, 'status' | 'is_terminal'>): boolean {
  if (enquiry.is_terminal) return true;
  return ['accepted', 'rejected', 'withdrawn'].includes(enquiry.status);
}

export function canWithdrawEnquiry(
  enquiry: Pick<Enquiry, 'status' | 'is_terminal'>,
  role: string | undefined,
): boolean {
  return role === 'farmer' && !isEnquiryTerminal(enquiry);
}

export function canProvideEnquiryInformation(
  enquiry: Pick<Enquiry, 'status' | 'is_terminal' | 'awaits_farmer_response'>,
): boolean {
  return !isEnquiryTerminal(enquiry) && enquiry.status === 'information_requested';
}

export function canReviewEnquiry(enquiry: Pick<Enquiry, 'status' | 'is_terminal'>): boolean {
  return !isEnquiryTerminal(enquiry) && enquiry.status === 'submitted';
}

export function canRespondToEnquiry(enquiry: Pick<Enquiry, 'status' | 'is_terminal'>): boolean {
  return !isEnquiryTerminal(enquiry);
}

export function canRequestEnquiryInformation(
  enquiry: Pick<Enquiry, 'status' | 'is_terminal'>,
): boolean {
  return !isEnquiryTerminal(enquiry) &&
    ['submitted', 'under_review'].includes(enquiry.status);
}

/**
 * Acceptance waits for the farmer to answer a pending information request, so
 * the "awaits farmer response" state and an accepted record never contradict.
 */
export function canAcceptEnquiry(enquiry: Pick<Enquiry, 'status' | 'is_terminal'>): boolean {
  return !isEnquiryTerminal(enquiry) &&
    ['submitted', 'under_review'].includes(enquiry.status);
}

export function canRejectEnquiry(enquiry: Pick<Enquiry, 'status' | 'is_terminal'>): boolean {
  return !isEnquiryTerminal(enquiry) &&
    ['submitted', 'under_review', 'information_requested'].includes(enquiry.status);
}

export function enquiryEventLabel(action: string | null | undefined): string {
  switch (action) {
    case 'submitted':
      return 'Enquiry submitted';
    case 'reviewed':
      return 'Review started';
    case 'information_requested':
      return 'Information requested';
    case 'information_provided':
      return 'Information provided';
    case 'responded':
      return 'Industry responded';
    case 'accepted':
      return 'Enquiry accepted (interest only)';
    case 'rejected':
      return 'Enquiry rejected';
    case 'withdrawn':
      return 'Enquiry withdrawn';
    default:
      return action ? action.replace(/_/g, ' ') : 'Activity';
  }
}

export function enquiryActorLabel(role: string | null | undefined): string {
  switch (role) {
    case 'farmer':
      return 'Farmer';
    case 'buyer':
      return 'Industry';
    case 'admin':
      return 'Administrator';
    default:
      return 'Participant';
  }
}

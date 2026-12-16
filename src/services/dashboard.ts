/**
 * Stage 6.7 — role dashboard projections.
 *
 * These are aggregates computed by the backend from persisted records. The UI
 * never recomputes or invents a metric.
 */
import { api } from '../lib/apiClient';

import type { NotificationItem } from './notifications';

export interface DashboardCounts {
  [key: string]: number | Record<string, number>;
}

export interface EnquiryBrief {
  id: number;
  enquiry_code: string;
  listing_code: string;
  crop_id: string;
  status: string;
  industry_name: string | null;
  farmer_name: string | null;
  created_at: string | null;
  link: string;
}

export interface NegotiationBrief {
  id: number;
  negotiation_code: string;
  enquiry_id: number;
  listing_code: string;
  crop_id: string;
  status: string;
  created_at: string | null;
  updated_at: string | null;
  link: string;
}

export interface AgreementBrief {
  id: number;
  agreement_code: string;
  enquiry_id: number;
  negotiation_id: number;
  listing_code: string;
  crop_id: string;
  status: string;
  quantity_kg: number;
  unit: string;
  total_value: number;
  currency: string;
  collection_or_delivery_date: string | null;
  farmer_name: string | null;
  industry_name: string | null;
  buyer_organization: string | null;
  created_at: string | null;
  link: string;
}

export interface FarmerDashboardSummary {
  role: string;
  profile_id: number | null;
  has_profile: boolean;
  generated_at: string | null;
  counts: {
    listings: number;
    available_stock_kg: number;
    enquiries: number;
    enquiries_by_status: Record<string, number>;
    enquiries_awaiting_information: number;
    negotiations: number;
    negotiations_by_status: Record<string, number>;
    active_negotiations: number;
    agreements: number;
    agreements_by_status: Record<string, number>;
    active_agreements: number;
    upcoming_dates: number;
    unread_notifications: number;
  };
  recent_enquiries: EnquiryBrief[];
  recent_negotiations: NegotiationBrief[];
  recent_agreements: AgreementBrief[];
  upcoming_agreements: AgreementBrief[];
  recent_notifications: NotificationItem[];
}

export interface IndustryDashboardSummary {
  role: string;
  buyer_profile_id: number | null;
  has_profile: boolean;
  generated_at: string | null;
  counts: {
    industries: number;
    verified_industries: number;
    pending_industries: number;
    demonstration_industries?: number;
    requirements: number;
    published_requirements: number;
    enquiries_received: number;
    enquiries_by_status: Record<string, number>;
    enquiries_awaiting_response: number;
    negotiations: number;
    negotiations_by_status: Record<string, number>;
    active_negotiations: number;
    agreements: number;
    agreements_by_status: Record<string, number>;
    active_agreements: number;
    active_agreement_value_inr: number;
    upcoming_dates: number;
    unread_notifications: number;
  };
  recent_enquiries: EnquiryBrief[];
  recent_negotiations: NegotiationBrief[];
  recent_agreements: AgreementBrief[];
  upcoming_agreements: AgreementBrief[];
  recent_notifications: NotificationItem[];
}

export interface AdminPendingIndustry {
  id: number;
  industry_name: string;
  verification: string;
  review_started_at: string | null;
  created_at: string | null;
  link: string;
  data_origin: string;
}

export interface AdminActivity {
  type: string;
  code: string;
  summary: string;
  status: string;
  created_at: string | null;
  link: string;
}

export interface AdminDashboardSummary {
  role: string;
  generated_at: string | null;
  counts: {
    users: number;
    farmers: number;
    buyers: number;
    admins: number;
    pending_buyer_approvals: number;
    industries: number;
    demonstration_industries: number;
    industries_pending_review: number;
    industries_verified: number;
    industries_rejected: number;
    industries_suspended: number;
    requirements: number;
    enquiries: number;
    negotiations: number;
    agreements: number;
    agreements_by_status: Record<string, number>;
    active_agreement_value_inr: number;
    unread_notifications: number;
  };
  pending_industries: AdminPendingIndustry[];
  recent_enquiries: EnquiryBrief[];
  recent_negotiations: NegotiationBrief[];
  recent_agreements: AgreementBrief[];
  recent_activity: AdminActivity[];
  recent_notifications: NotificationItem[];
  demonstration_notice: string | null;
}

/** Farmer dashboard already existed; Stage 6.7 adds `summary` without removing fields. */
export interface FarmerDashboardResponse {
  summary?: FarmerDashboardSummary;
  [key: string]: unknown;
}

export function fetchFarmerDashboard(): Promise<FarmerDashboardResponse> {
  return api.get<FarmerDashboardResponse>('/farmers/me/dashboard');
}

export function fetchIndustryDashboard(): Promise<IndustryDashboardSummary> {
  return api.get<IndustryDashboardSummary>('/buyers/me/dashboard');
}

export function fetchAdminDashboard(): Promise<AdminDashboardSummary> {
  return api.get<AdminDashboardSummary>('/admin/dashboard');
}

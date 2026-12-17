/**
 * SEC-02 settlement bookkeeping client.
 *
 * Payment recording is buyer-only; receipt acknowledgement is farmer-only.
 * The backend remains the authority for both permissions.
 */
import { api } from '../lib/apiClient';

export type PaymentStatus = 'pending' | 'processing' | 'paid' | 'failed';

export interface SettlementRecord {
  id: number;
  settlement_code: string;
  transaction_code?: string | null;
  farmer_id: number;
  buyer_id: number;
  farmer_name?: string | null;
  buyer_organization?: string | null;
  quantity_received_kg: number;
  agreed_price_per_kg: number;
  gross_amount: number;
  transport_charge: number;
  processing_charge: number;
  other_deductions: number;
  deductions_total: number;
  net_payable: number;
  payment_status: PaymentStatus | string;
  payment_reference?: string | null;
  payment_date?: string | null;
  payment_verified: boolean;
  verified_at?: string | null;
  verified_by_user_id?: number | null;
  settlement_date?: string | null;
  remarks?: string | null;
  contract_code?: string | null;
  delivery_code?: string | null;
  crop_name?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SettlementListResponse {
  total: number;
  page: number;
  page_size: number;
  items: SettlementRecord[];
}

export interface PaymentUpdatePayload {
  payment_status: PaymentStatus;
  payment_reference?: string | null;
  payment_date?: string | null;
}

export const settlementApi = {
  listMine: (page = 1, pageSize = 50) =>
    api.get<SettlementListResponse>('/settlements/mine', { page, page_size: pageSize }),

  listIncoming: (page = 1, pageSize = 50) =>
    api.get<SettlementListResponse>('/settlements/incoming', { page, page_size: pageSize }),

  recordPayment: (code: string, payload: PaymentUpdatePayload) =>
    api.patch<SettlementRecord>(`/settlements/incoming/${encodeURIComponent(code)}/payment`, payload),

  acknowledgeReceipt: (code: string) =>
    api.post<SettlementRecord>(`/settlements/mine/${encodeURIComponent(code)}/verify-payment`),

  downloadSlip: (code: string, role: 'farmer' | 'buyer') =>
    api.download(
      `/settlements/${role === 'buyer' ? 'incoming' : 'mine'}/${encodeURIComponent(code)}/slip.pdf`,
      `settlement_slip_${code}.pdf`,
      undefined,
      60000, // 60s for PDF generation
    ),
};

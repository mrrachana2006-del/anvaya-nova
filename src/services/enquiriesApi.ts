/**
 * Stage 6.5 enquiry API client.
 *
 * All requests use the shared authenticated client, so bearer handling and
 * error normalisation match the rest of the application.
 */
import { api } from '../lib/apiClient';
import type {
  Enquiry,
  EnquiryActionPayload,
  EnquiryCreatePayload,
  EnquiryHistory,
  EnquiryListResponse,
} from '../lib/enquiries';

const BASE = '/enquiries';

export interface EnquiryListQuery {
  page?: number;
  page_size?: number;
  status?: string;
  crop_id?: string;
}

function queryParams(query: EnquiryListQuery): Record<string, string | number | undefined> {
  return {
    page: query.page,
    page_size: query.page_size ?? 100,
    status: query.status || undefined,
    crop_id: query.crop_id || undefined,
  };
}

/** Farmer's sent enquiries. */
export async function listMyEnquiries(
  query: EnquiryListQuery = {},
): Promise<EnquiryListResponse> {
  return api.get<EnquiryListResponse>(`${BASE}/mine`, queryParams(query));
}

/** Industry incoming enquiries; administrators receive every record read-only. */
export async function listIncomingEnquiries(
  query: EnquiryListQuery = {},
): Promise<EnquiryListResponse> {
  return api.get<EnquiryListResponse>(`${BASE}/incoming`, queryParams(query));
}

export async function getEnquiry(enquiryId: number): Promise<Enquiry> {
  return api.get<Enquiry>(`${BASE}/${enquiryId}`);
}

export async function getEnquiryHistory(enquiryId: number): Promise<EnquiryHistory> {
  return api.get<EnquiryHistory>(`${BASE}/${enquiryId}/events`);
}

export async function createEnquiry(payload: EnquiryCreatePayload): Promise<Enquiry> {
  return api.post<Enquiry>(BASE, payload);
}

export async function withdrawEnquiry(
  enquiryId: number,
  payload: EnquiryActionPayload = {},
): Promise<Enquiry> {
  return api.post<Enquiry>(`${BASE}/${enquiryId}/withdraw`, payload);
}

export async function reviewEnquiry(
  enquiryId: number,
  payload: EnquiryActionPayload = {},
): Promise<Enquiry> {
  return api.post<Enquiry>(`${BASE}/${enquiryId}/review`, payload);
}

export async function requestEnquiryInformation(
  enquiryId: number,
  payload: EnquiryActionPayload,
): Promise<Enquiry> {
  return api.post<Enquiry>(`${BASE}/${enquiryId}/request-information`, payload);
}

export async function respondToEnquiry(
  enquiryId: number,
  payload: EnquiryActionPayload,
): Promise<Enquiry> {
  return api.post<Enquiry>(`${BASE}/${enquiryId}/respond`, payload);
}

export async function acceptEnquiry(
  enquiryId: number,
  payload: EnquiryActionPayload = {},
): Promise<Enquiry> {
  return api.post<Enquiry>(`${BASE}/${enquiryId}/accept`, payload);
}

export async function rejectEnquiry(
  enquiryId: number,
  payload: EnquiryActionPayload,
): Promise<Enquiry> {
  return api.post<Enquiry>(`${BASE}/${enquiryId}/reject`, payload);
}

export async function provideEnquiryInformation(
  enquiryId: number,
  payload: EnquiryActionPayload,
): Promise<Enquiry> {
  return api.post<Enquiry>(`${BASE}/${enquiryId}/information`, payload);
}

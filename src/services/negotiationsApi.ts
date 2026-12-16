/**
 * Stage 6.6 — negotiation and procurement agreement API client.
 *
 * Requests go through the shared authenticated client so bearer handling and
 * error normalisation match every other module.
 */
import { api } from '../lib/apiClient';
import type {
  Agreement,
  AgreementCreatePayload,
  AgreementHistory,
  AgreementListResponse,
  AgreementStatusPayload,
  Negotiation,
  NegotiationActionPayload,
  NegotiationCreatePayload,
  NegotiationHistory,
  NegotiationListResponse,
  ProposalPayload,
} from '../lib/negotiations';

const NEGOTIATIONS = '/negotiations';
const AGREEMENTS = '/agreements';

export interface NegotiationListQuery {
  page?: number;
  page_size?: number;
  status?: string;
}

function queryParams(
  query: NegotiationListQuery,
): Record<string, string | number | undefined> {
  return {
    page: query.page,
    page_size: query.page_size ?? 100,
    status: query.status || undefined,
  };
}

/** Farmer's negotiation threads. */
export async function listMyNegotiations(
  query: NegotiationListQuery = {},
): Promise<NegotiationListResponse> {
  return api.get<NegotiationListResponse>(
    `${NEGOTIATIONS}/mine`,
    queryParams(query),
  );
}

/** Industry incoming negotiations; administrators receive every thread read-only. */
export async function listIncomingNegotiations(
  query: NegotiationListQuery = {},
): Promise<NegotiationListResponse> {
  return api.get<NegotiationListResponse>(
    `${NEGOTIATIONS}/incoming`,
    queryParams(query),
  );
}

export async function getNegotiation(negotiationId: number): Promise<Negotiation> {
  return api.get<Negotiation>(`${NEGOTIATIONS}/${negotiationId}`);
}

export async function getNegotiationHistory(
  negotiationId: number,
): Promise<NegotiationHistory> {
  return api.get<NegotiationHistory>(
    `${NEGOTIATIONS}/${negotiationId}/history`,
  );
}

export async function createNegotiation(
  payload: NegotiationCreatePayload,
): Promise<Negotiation> {
  return api.post<Negotiation>(NEGOTIATIONS, payload);
}

export async function submitProposal(
  negotiationId: number,
  payload: ProposalPayload,
): Promise<Negotiation> {
  return api.post<Negotiation>(
    `${NEGOTIATIONS}/${negotiationId}/proposals`,
    payload,
  );
}

export async function acceptProposal(
  negotiationId: number,
  proposalId: number,
  payload: NegotiationActionPayload = {},
): Promise<Negotiation> {
  return api.post<Negotiation>(
    `${NEGOTIATIONS}/${negotiationId}/proposals/${proposalId}/accept`,
    payload,
  );
}

export async function rejectProposal(
  negotiationId: number,
  proposalId: number,
  payload: NegotiationActionPayload,
): Promise<Negotiation> {
  return api.post<Negotiation>(
    `${NEGOTIATIONS}/${negotiationId}/proposals/${proposalId}/reject`,
    payload,
  );
}

export async function withdrawProposal(
  negotiationId: number,
  proposalId: number,
  payload: NegotiationActionPayload = {},
): Promise<Negotiation> {
  return api.post<Negotiation>(
    `${NEGOTIATIONS}/${negotiationId}/proposals/${proposalId}/withdraw`,
    payload,
  );
}

export async function cancelNegotiation(
  negotiationId: number,
  payload: NegotiationActionPayload,
): Promise<Negotiation> {
  return api.post<Negotiation>(
    `${NEGOTIATIONS}/${negotiationId}/cancel`,
    payload,
  );
}

export async function rejectNegotiation(
  negotiationId: number,
  payload: NegotiationActionPayload,
): Promise<Negotiation> {
  return api.post<Negotiation>(
    `${NEGOTIATIONS}/${negotiationId}/reject`,
    payload,
  );
}

/** Farmer's recorded agreements. */
export async function listMyAgreements(
  query: NegotiationListQuery = {},
): Promise<AgreementListResponse> {
  return api.get<AgreementListResponse>(
    `${AGREEMENTS}/mine`,
    queryParams(query),
  );
}

/** Industry incoming agreements; administrators receive every record read-only. */
export async function listIncomingAgreements(
  query: NegotiationListQuery = {},
): Promise<AgreementListResponse> {
  return api.get<AgreementListResponse>(
    `${AGREEMENTS}/incoming`,
    queryParams(query),
  );
}

export async function getAgreement(agreementId: number): Promise<Agreement> {
  return api.get<Agreement>(`${AGREEMENTS}/${agreementId}`);
}

export async function getAgreementHistory(
  agreementId: number,
): Promise<AgreementHistory> {
  return api.get<AgreementHistory>(`${AGREEMENTS}/${agreementId}/history`);
}

export async function createAgreement(
  payload: AgreementCreatePayload,
): Promise<Agreement> {
  return api.post<Agreement>(AGREEMENTS, payload);
}

export async function updateAgreementStatus(
  agreementId: number,
  payload: AgreementStatusPayload,
): Promise<Agreement> {
  return api.patch<Agreement>(`${AGREEMENTS}/${agreementId}/status`, payload);
}

import { afterEach, describe, expect, it, vi } from 'vitest';
import { tokenStore } from '../lib/apiClient';
import {
  awaitingParty,
  canCancelContract,
  canConfirmContract,
  contractNextAction,
  contractStatusLabel,
} from '../lib/contracts';
import {
  cancelIncomingContract,
  cancelMyContract,
  confirmIncomingContract,
  confirmMyContract,
  contractDocumentPath,
  generateContractFromIncomingOffer,
  generateContractFromOffer,
  getIncomingContracts,
  getMyContracts,
} from '../services/api';
import type { ContractRecord } from '../data/types';

const jsonResponse = (body: unknown, status = 200) => ({
  ok: status >= 200 && status < 300,
  status,
  statusText: status === 200 ? 'OK' : 'Error',
  headers: { get: () => 'application/json' },
  json: async () => body,
  text: async () => JSON.stringify(body),
});

const contract = (overrides: Partial<ContractRecord> = {}): ContractRecord => ({
  id: 5,
  contract_code: 'CTR-20261117-ABCD1234',
  request_id: 4,
  request_code: 'PR-20261117-12345678',
  offer_id: 13,
  offer_code: 'OF-20261117-ABCD1234',
  buyer_id: 2,
  buyer_organization: 'Test Processing Pvt Ltd',
  farmer_id: 1,
  farmer_name: 'Test Farmer',
  crop_id: 'crop_tomato',
  crop_name: 'Tomato',
  variety: 'Roma',
  grade: 'A',
  freshness_label: 'Fresh',
  freshness_score: 85,
  quantity_kg: 300,
  unit: 'kg',
  agreed_price_per_kg: 29,
  gross_amount: 8700,
  delivery_location: 'Kolar APMC yard',
  delivery_window: null,
  delivery_date: '2026-11-20',
  terms: 'Ex-farm, buyer arranges pickup',
  notes: null,
  status: 'pending_confirmation',
  buyer_confirmed: false,
  farmer_confirmed: false,
  buyer_confirmed_at: null,
  farmer_confirmed_at: null,
  cancelled_at: null,
  cancelled_by_role: null,
  cancellation_reason: null,
  signed_at: null,
  created_at: '2026-11-17T10:00:00',
  updated_at: '2026-11-17T10:00:00',
  ...overrides,
});

describe('contract api client (Phase 3.2.2.3)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    tokenStore.clear();
  });

  it('generates a contract from an accepted offer for either party', async () => {
    tokenStore.set('buyer-token');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(contract(), 201));
    vi.stubGlobal('fetch', fetchMock);

    const created = await generateContractFromOffer(13);
    expect(created.status).toBe('pending_confirmation');
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain('/api/v1/contracts/from-offer/13');
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(init.method).toBe('POST');
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer buyer-token');

    fetchMock.mockClear();
    tokenStore.set('farmer-token');
    await generateContractFromIncomingOffer(13);
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain(
      '/api/v1/contracts/incoming/from-offer/13',
    );
  });

  it('loads role-scoped contract lists with an optional status filter', async () => {
    tokenStore.set('buyer-token');
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ total: 1, page: 1, page_size: 20, items: [contract()] }))
      .mockResolvedValueOnce(jsonResponse({ total: 0, page: 1, page_size: 20, items: [] }))
      .mockResolvedValueOnce(jsonResponse({ total: 0, page: 1, page_size: 20, items: [] }));
    vi.stubGlobal('fetch', fetchMock);

    const mine = await getMyContracts();
    const confirmed = await getMyContracts('confirmed');
    const incoming = await getIncomingContracts();

    expect(mine.total).toBe(1);
    expect(confirmed.total).toBe(0);
    expect(incoming.total).toBe(0);
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain('/contracts/mine');
    expect(String(fetchMock.mock.calls[1]?.[0] ?? '')).toContain('status=confirmed');
    expect(String(fetchMock.mock.calls[2]?.[0] ?? '')).toContain('/contracts/incoming');
  });

  it('confirms only the signed-in party and sends cancellation reasons', async () => {
    tokenStore.set('farmer-token');
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(contract({ status: 'partially_confirmed', farmer_confirmed: true })))
      .mockResolvedValueOnce(jsonResponse(contract({ status: 'confirmed', buyer_confirmed: true, farmer_confirmed: true })))
      .mockResolvedValueOnce(
        jsonResponse(
          contract({
            status: 'cancelled',
            cancellation_reason: 'Delivery date missed',
            cancelled_by_role: 'farmer',
          }),
        ),
      );
    vi.stubGlobal('fetch', fetchMock);

    const partial = await confirmIncomingContract(5);
    expect(partial.status).toBe('partially_confirmed');
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain('/contracts/incoming/5/confirm');

    const signed = await confirmMyContract(5);
    expect(signed.status).toBe('confirmed');

    const cancelled = await cancelIncomingContract(5, 'Delivery date missed');
    expect(cancelled.cancellation_reason).toBe('Delivery date missed');
    const init = fetchMock.mock.calls[2]?.[1] as RequestInit;
    expect(String(init.body)).toContain('Delivery date missed');
  });

  it('uses role-specific PDF document paths', async () => {
    tokenStore.set('buyer-token');
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(contract({ status: 'cancelled' })))
      .mockResolvedValueOnce(jsonResponse(contract({ status: 'cancelled' })));
    vi.stubGlobal('fetch', fetchMock);

    await cancelMyContract(5, 'Buyer changed plan');
    await cancelIncomingContract(5, 'Farmer changed plan');

    expect(contractDocumentPath('buyer', 5)).toBe('/api/v1/contracts/mine/5/document.pdf');
    expect(contractDocumentPath('farmer', 5)).toBe('/api/v1/contracts/incoming/5/document.pdf');
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain('/contracts/mine/5/cancel');
    expect(String(fetchMock.mock.calls[1]?.[0] ?? '')).toContain('/contracts/incoming/5/cancel');
  });
});

describe('contract presentation rules', () => {
  it('labels every lifecycle state without leaking raw snake_case', () => {
    expect(contractStatusLabel('pending_confirmation')).toBe('Pending confirmation');
    expect(contractStatusLabel('partially_confirmed')).toBe('Partially confirmed');
    expect(contractStatusLabel('confirmed')).toBe('Confirmed');
    expect(contractStatusLabel('cancelled')).toBe('Cancelled');
  });

  it('only lets a party confirm its own pending side', () => {
    expect(canConfirmContract(contract(), 'buyer')).toBe(true);
    expect(canConfirmContract(contract(), 'farmer')).toBe(true);

    const buyerSigned = contract({ buyer_confirmed: true, status: 'partially_confirmed' });
    expect(canConfirmContract(buyerSigned, 'buyer')).toBe(false);
    expect(canConfirmContract(buyerSigned, 'farmer')).toBe(true);
    expect(awaitingParty(buyerSigned)).toBe('farmer');
    expect(contractNextAction(buyerSigned, 'farmer')).toContain('Your confirmation');

    const confirmed = contract({ status: 'confirmed', buyer_confirmed: true, farmer_confirmed: true });
    expect(canConfirmContract(confirmed, 'buyer')).toBe(false);
    expect(contractNextAction(confirmed, 'buyer')).toContain('Both parties');
  });

  it('blocks confirmation after cancellation and keeps cancellation bounded', () => {
    const cancelled = contract({ status: 'cancelled', cancellation_reason: 'No longer needed' });
    expect(canConfirmContract(cancelled, 'buyer')).toBe(false);
    expect(canConfirmContract(cancelled, 'farmer')).toBe(false);
    expect(canCancelContract(cancelled)).toBe(false);
    expect(contractNextAction(cancelled, 'buyer')).toContain('cancelled');
    expect(canCancelContract(contract({ status: 'settled' }))).toBe(false);
  });
});

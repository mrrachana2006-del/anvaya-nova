import { afterEach, describe, expect, it, vi } from 'vitest';
import { tokenStore } from '../lib/apiClient';
import { settlementApi } from '../services/settlementApi';

const jsonResponse = (body: unknown, status = 200) => ({
  ok: status >= 200 && status < 300,
  status,
  statusText: status === 200 ? 'OK' : 'Error',
  headers: { get: () => 'application/json' },
  json: async () => body,
  text: async () => JSON.stringify(body),
});

const settlement = {
  id: 1,
  settlement_code: 'STL-TEST',
  farmer_id: 2,
  buyer_id: 3,
  net_payable: 80,
  payment_status: 'pending',
  payment_reference: null,
  payment_date: null,
  payment_verified: false,
  verified_at: null,
  created_at: '2026-11-29T00:00:00',
  updated_at: '2026-11-29T00:00:00',
};

describe('settlement bookkeeping api (SEC-02)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    tokenStore.clear();
  });

  it('reads farmer-owned settlements from /settlements/mine', async () => {
    tokenStore.set('farmer-token');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ total: 1, page: 1, page_size: 50, items: [settlement] }));
    vi.stubGlobal('fetch', fetchMock);

    const result = await settlementApi.listMine();

    expect(result.items).toHaveLength(1);
    expect(String(fetchMock.mock.calls[0]?.[0])).toContain('/api/v1/settlements/mine');
  });

  it('reads buyer-owned settlements from /settlements/incoming', async () => {
    tokenStore.set('buyer-token');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ total: 0, page: 1, page_size: 50, items: [] }));
    vi.stubGlobal('fetch', fetchMock);

    await settlementApi.listIncoming();

    expect(String(fetchMock.mock.calls[0]?.[0])).toContain('/api/v1/settlements/incoming');
  });

  it('records payment through the buyer-scoped endpoint with an authenticated PATCH', async () => {
    tokenStore.set('buyer-token');
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ ...settlement, payment_status: 'paid', payment_reference: 'UTR-1', payment_date: '2026-11-29' }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const result = await settlementApi.recordPayment('STL-TEST', {
      payment_status: 'paid',
      payment_reference: 'UTR-1',
      payment_date: '2026-11-29',
    });

    expect(result.payment_status).toBe('paid');
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain('/api/v1/settlements/incoming/STL-TEST/payment');
    expect(init.method).toBe('PATCH');
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer buyer-token');
  });

  it('acknowledges receipt through the farmer-scoped endpoint', async () => {
    tokenStore.set('farmer-token');
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ ...settlement, payment_status: 'paid', payment_verified: true, verified_at: '2026-11-29T10:00:00' }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const result = await settlementApi.acknowledgeReceipt('STL-TEST');

    expect(result.payment_verified).toBe(true);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain('/api/v1/settlements/mine/STL-TEST/verify-payment');
    expect(init.method).toBe('POST');
  });

  it('surfaces backend validation errors instead of swallowing them', async () => {
    tokenStore.set('buyer-token');
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ detail: { code: 'validation_error', message: 'Reference is required.' } }, 422),
    );
    vi.stubGlobal('fetch', fetchMock);

    await expect(
      settlementApi.recordPayment('STL-TEST', { payment_status: 'paid' }),
    ).rejects.toMatchObject({ status: 422, message: 'Reference is required.' });
  });
});

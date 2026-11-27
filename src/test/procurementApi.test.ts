import { afterEach, describe, expect, it, vi } from 'vitest';
import { api, tokenStore } from '../lib/apiClient';
import {
  declineProcurementRequest,
  getMyProcurementRequests,
} from '../services/api';

const jsonResponse = (body: unknown, status = 200) => ({
  ok: status >= 200 && status < 300,
  status,
  statusText: status === 200 ? 'OK' : 'Error',
  headers: { get: () => 'application/json' },
  json: async () => body,
  text: async () => JSON.stringify(body),
});

describe('procurement api client (Phase 3.2.2.1)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    tokenStore.clear();
  });

  it('reads the buyer procurement request list from the centralised client', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ total: 0, page: 1, page_size: 20, items: [] }));
    vi.stubGlobal('fetch', fetchMock);

    const res = await api.get<{ total: number; items: unknown[] }>('/procurement/requests/mine', {
      page: 1,
      page_size: 20,
    });

    expect(res.total).toBe(0);
    const url = String((fetchMock.mock.calls[0]?.[0] ?? '') as string);
    expect(url).toContain('/api/v1/procurement/requests/mine');
    expect(url).toContain('page=1');
  });

  it('submits a buyer procurement request as JSON', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        id: 7,
        request_code: 'PR-20261116-ABCD1234',
        farmer_id: 2,
        listing_id: 3,
        crop_id: 'crop_tomato',
        quantity_kg: 2,
        required_grade: 'A',
        target_price_per_kg: null,
        delivery_location: null,
        delivery_date: '2026-11-23',
        status: 'pending',
        buyer_organization: 'Org',
        created_at: '2026-11-16T00:00:00',
        updated_at: '2026-11-16T00:00:00',
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const created = await api.post<{ id: number; status: string }>('/procurement/requests', {
      listing_id: 3,
      quantity_kg: 2,
      delivery_date: '2026-11-23',
    });

    expect(created.status).toBe('pending');
    const call = fetchMock.mock.calls[0];
    expect(String((call?.[0] ?? '') as string)).toContain('/api/v1/procurement/requests');
    expect(String((call?.[1] as RequestInit)?.method)).toBe('POST');
    expect(String((call?.[1] as RequestInit)?.body)).toContain('listing_id');
  });

  it('attaches the signed-in buyer token to procurement reads', async () => {
    tokenStore.set('procurement-test-token');
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ total: 0, page: 1, page_size: 20, items: [] }),
    );
    vi.stubGlobal('fetch', fetchMock);

    await getMyProcurementRequests();

    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    const headers = init.headers as Record<string, string>;
    expect(headers.Authorization).toBe('Bearer procurement-test-token');
  });

  it('sends the optional decline reason to the farmer endpoint', async () => {
    tokenStore.set('farmer-test-token');
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ id: 9, status: 'declined', decline_reason: 'Quality below requirement.' }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const declined = await declineProcurementRequest(9, 'Quality below requirement.');

    expect(declined.status).toBe('declined');
    const call = fetchMock.mock.calls[0];
    expect(String(call?.[0] ?? '')).toContain('/procurement/requests/incoming/9/decline');
    const init = call?.[1] as RequestInit;
    expect(String(init.body)).toContain('Quality below requirement.');
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer farmer-test-token');
  });
});

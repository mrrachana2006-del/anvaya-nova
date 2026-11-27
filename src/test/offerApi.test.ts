import { afterEach, describe, expect, it, vi } from 'vitest';
import { tokenStore } from '../lib/apiClient';
import {
  acceptIncomingOffer,
  counterIncomingOffer,
  createOffer,
  declineIncomingOffer,
  getMyOfferHistory,
  getMyOffers,
} from '../services/api';

const jsonResponse = (body: unknown, status = 200) => ({
  ok: status >= 200 && status < 300,
  status,
  statusText: status === 200 ? 'OK' : 'Error',
  headers: { get: () => 'application/json' },
  json: async () => body,
  text: async () => JSON.stringify(body),
});

const offer = (overrides: Record<string, unknown> = {}) => ({
  id: 11,
  offer_code: 'OF-20261117-ABCD1234',
  request_id: 4,
  request_code: 'PR-20261117-12345678',
  listing_id: 2,
  crop_id: 'crop_tomato',
  request_quantity_kg: 300,
  offered_price_per_kg: 24,
  quantity_kg: 300,
  delivery_terms: null,
  pickup_arranged: false,
  message: null,
  response_note: null,
  parent_offer_id: null,
  actor_user_id: 7,
  actor_role: 'buyer',
  status: 'pending',
  buyer_organization: 'Test Processing Pvt Ltd',
  created_at: '2026-11-17T10:00:00',
  updated_at: '2026-11-17T10:00:00',
  ...overrides,
});

describe('offer api client (Phase 3.2.2.2)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    tokenStore.clear();
  });

  it('creates an offer against a procurement request with the bearer token', async () => {
    tokenStore.set('buyer-token');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(offer()));
    vi.stubGlobal('fetch', fetchMock);

    const created = await createOffer(4, {
      offered_price_per_kg: 24,
      quantity_kg: 300,
      delivery_terms: 'Ex-farm',
      message: 'Can deliver next week.',
    });

    expect(created.status).toBe('pending');
    const call = fetchMock.mock.calls[0];
    expect(String(call?.[0] ?? '')).toContain('/api/v1/procurement/requests/4/offers');
    const init = call?.[1] as RequestInit;
    expect(init.method).toBe('POST');
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer buyer-token');
    expect(String(init.body)).toContain('offered_price_per_kg');
  });

  it('loads the buyer offer list including farmer responses', async () => {
    tokenStore.set('buyer-token');
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        total: 2,
        page: 1,
        page_size: 20,
        items: [
          offer({ id: 12, actor_role: 'farmer', parent_offer_id: 11, status: 'pending' }),
          offer(),
        ],
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const res = await getMyOffers();

    expect(res.total).toBe(2);
    expect(res.items[0].actor_role).toBe('farmer');
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain('/procurement/offers/mine');
  });

  it('accepts and declines farmer responses', async () => {
    tokenStore.set('buyer-token');
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(offer({ id: 12, actor_role: 'farmer', status: 'accepted' })))
      .mockResolvedValueOnce(jsonResponse(offer({ id: 12, actor_role: 'farmer', status: 'declined', response_note: 'Too high.' })));
    vi.stubGlobal('fetch', fetchMock);

    const accepted = await acceptIncomingOffer(12);
    const declined = await declineIncomingOffer(12, 'Too high.');

    expect(accepted.status).toBe('accepted');
    expect(declined.response_note).toBe('Too high.');
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain('/offers/incoming/12/accept');
    expect(String(fetchMock.mock.calls[1]?.[0] ?? '')).toContain('/offers/incoming/12/decline');
  });

  it('sends a counteroffer price and quantity', async () => {
    tokenStore.set('farmer-token');
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse(offer({ id: 13, actor_role: 'farmer', parent_offer_id: 11, offered_price_per_kg: 26 })),
    );
    vi.stubGlobal('fetch', fetchMock);

    const counter = await counterIncomingOffer(11, {
      offered_price_per_kg: 26,
      quantity_kg: 280,
      message: 'Revised quantity.',
    });

    expect(counter.parent_offer_id).toBe(11);
    expect(counter.offered_price_per_kg).toBe(26);
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain('/offers/incoming/11/counter');
    expect(String(init.body)).toContain('26');
    expect(String(init.body)).toContain('280');
  });

  it('loads chronological negotiation history', async () => {
    tokenStore.set('buyer-token');
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        request_id: 4,
        offer_id: 13,
        items: [
          offer(),
          offer({ id: 12, actor_role: 'farmer', parent_offer_id: 11, status: 'countered' }),
          offer({ id: 13, actor_role: 'buyer', parent_offer_id: 12, status: 'pending' }),
        ],
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const history = await getMyOfferHistory(13);

    expect(history.request_id).toBe(4);
    expect(history.items.map((item) => item.id)).toEqual([11, 12, 13]);
    expect(history.items[1].actor_role).toBe('farmer');
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain('/offers/mine/13/history');
  });
});

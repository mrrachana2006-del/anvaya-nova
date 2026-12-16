import { afterEach, describe, expect, it, vi } from 'vitest';
import { tokenStore } from '../lib/apiClient';
import {
  channelLabel,
  formatKg,
  formatMoney,
  formatPercent,
  formatPricePerKg,
  netReturnLabel,
  netReturnTone,
  priceSourceLabel,
  referenceAppliesToCrop,
  referenceLine,
  usesVerifiedReference,
} from '../lib/b2c';
import type { Estimate, RetailReference } from '../lib/b2c';
import {
  createReferencePrice,
  deactivateReferencePrice,
  estimatePlan,
  getCatalogue,
  getChannels,
  getPlan,
  listReferencePrices,
  savePlan,
} from '../services/b2cApi';

const jsonResponse = (body: unknown, status = 200) => ({
  ok: status >= 200 && status < 300,
  status,
  statusText: status === 200 ? 'OK' : 'Error',
  headers: { get: () => 'application/json' },
  json: async () => body,
  text: async () => JSON.stringify(body),
});

const reference = (overrides: Partial<RetailReference> = {}): RetailReference => ({
  id: 4,
  crop_id: 'crop_tomato',
  crop_name: 'Tomato',
  variety: 'Hybrid',
  grade: 'A',
  channel: 'direct_consumer',
  state: 'Karnataka',
  district: 'Kolar',
  price_per_kg: 40,
  currency: 'INR',
  source_name: 'Field survey, Kolar market',
  source_url: 'https://example.com/survey',
  observed_on: '2026-11-10',
  provenance: 'VERIFIED_REFERENCE',
  is_active: true,
  notes: null,
  created_at: '2026-11-11T09:00:00',
  updated_at: '2026-11-11T09:00:00',
  ...overrides,
});

const estimate = (overrides: Partial<Estimate> = {}): Estimate => ({
  listing_id: 12,
  listing_code: 'PL-20261118-ABCD1234',
  crop_id: 'crop_tomato',
  channel: 'direct_consumer',
  channel_label: 'Direct to consumers',
  quantity_kg: 100,
  wastage_pct: 10,
  sellable_quantity_kg: 90,
  retail_price_per_kg: 40,
  price_source_label: 'Your declared retail price',
  price_provenance: 'USER_ENTERED',
  reference_id: null,
  reference_source_name: null,
  reference_observed_on: null,
  gross_revenue: 3600,
  packaging_cost: 180,
  commission_amount: 180,
  fixed_costs: 180,
  total_expenses: 540,
  net_return: 3060,
  net_per_kg: 34,
  break_even_price_per_kg: 4.21,
  assumptions: ['Sellable quantity = 100.00 kg less 10.00% wastage = 90.00 kg.'],
  provenance: 'ESTIMATE',
  disclaimer: 'Planning estimate, not a quotation.',
  ...overrides,
});

describe('b2c presentation helpers (Phase C)', () => {
  it('labels channels and price provenance without inventing values', () => {
    expect(channelLabel('farm_gate')).toBe('Farm-gate pickup');
    expect(channelLabel('unknown_channel')).toBe('unknown channel');
    expect(priceSourceLabel('VERIFIED_REFERENCE')).toBe('Verified reference');
    expect(priceSourceLabel('USER_ENTERED')).toBe('Your own input');
  });

  it('formats money, weight and percentages', () => {
    expect(formatPricePerKg(null)).toBe('Not supplied');
    expect(formatPricePerKg(40)).toContain('40');
    expect(formatMoney(3060)).toContain('3,060');
    expect(formatMoney(null)).toBe('—');
    expect(formatKg(90)).toBe('90 kg');
    expect(formatPercent(10)).toBe('10%');
    expect(formatPercent(2.5)).toBe('2.5%');
  });

  it('cites a reference with its source, place and observation date', () => {
    expect(referenceLine(reference())).toBe(
      'Field survey, Kolar market · Kolar, Karnataka · observed 2026-11-10',
    );
  });

  it('distinguishes verified references from farmer input', () => {
    expect(usesVerifiedReference(estimate({ price_provenance: 'VERIFIED_REFERENCE' }))).toBe(true);
    expect(usesVerifiedReference(estimate())).toBe(false);
    expect(referenceAppliesToCrop(reference(), 'crop_tomato')).toBe(true);
    expect(referenceAppliesToCrop(reference(), 'crop_onion')).toBe(false);
    expect(referenceAppliesToCrop(reference(), null)).toBe(false);
  });

  it('reports a loss as a loss rather than a negative windfall', () => {
    expect(netReturnLabel(-450)).toMatch(/^Loss of /);
    expect(netReturnLabel(1200)).toContain('1,200');
    expect(netReturnLabel(null)).toBe('Not calculated');
    expect(netReturnTone(-1)).toBe('danger');
    expect(netReturnTone(1)).toBe('success');
    expect(netReturnTone(null)).toBe('neutral');
  });
});

describe('b2c api client (Phase C)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    tokenStore.clear();
  });

  it('loads the channel taxonomy from the public endpoint', async () => {
    tokenStore.set('farmer-token');
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        items: [
          {
            value: 'direct_consumer',
            label: 'Direct to consumers',
            description: 'Sell to households.',
            typical_buyer: 'Households',
            requires_packaging: true,
          },
        ],
        note: 'Channels carry no fee claim.',
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const response = await getChannels();
    expect(response.items[0].value).toBe('direct_consumer');
    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/b2c/channels');
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer farmer-token');
  });

  it('filters reference prices by crop, grade and channel', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ total: 1, items: [reference()], note: null }));
    vi.stubGlobal('fetch', fetchMock);

    const response = await listReferencePrices({
      crop_id: 'crop_tomato',
      grade: 'A',
      channel: 'direct_consumer',
    });
    expect(response.total).toBe(1);
    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/b2c/reference-prices');
    expect(url).toContain('crop_id=crop_tomato');
    expect(url).toContain('grade=A');
    expect(url).toContain('channel=direct_consumer');
  });

  it('posts a cited reference with the administrator bearer token', async () => {
    tokenStore.set('admin-token');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(reference(), 201));
    vi.stubGlobal('fetch', fetchMock);

    const created = await createReferencePrice({
      crop_id: 'crop_tomato',
      price_per_kg: 40,
      source_name: 'Field survey, Kolar market',
      observed_on: '2026-11-10',
    });
    expect(created.provenance).toBe('VERIFIED_REFERENCE');
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(init.method).toBe('POST');
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer admin-token');
    expect(JSON.parse(String(init.body))).toMatchObject({
      crop_id: 'crop_tomato',
      price_per_kg: 40,
      observed_on: '2026-11-10',
    });
  });

  it('deactivates a reference through the nested endpoint', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse(reference({ is_active: false })));
    vi.stubGlobal('fetch', fetchMock);

    const retired = await deactivateReferencePrice(4);
    expect(retired.is_active).toBe(false);
    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/b2c/reference-prices/4/deactivate');
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(init.method).toBe('POST');
  });

  it('loads the farmer catalogue and a single entry', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        total: 1,
        page: 1,
        page_size: 100,
        items: [],
        note: 'No produce listings yet.',
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const catalogue = await getCatalogue();
    expect(catalogue.note).toMatch(/No produce listings/);
    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/b2c/catalogue');
    expect(url).toContain('page_size=100');
  });

  it('returns null when no plan has been saved for a lot', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(null));
    vi.stubGlobal('fetch', fetchMock);

    const plan = await getPlan(12);
    expect(plan).toBeNull();
  });

  it('saves plan inputs with PUT and the exact payload', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        listing_id: 12,
        channel: 'farm_gate',
        selling_quantity_kg: 90,
        expected_retail_price_per_kg: 40,
        retail_price_reference_id: null,
        wastage_pct: 10,
        packaging_type: '1 kg pouches',
        packaging_cost_per_kg: 2,
        transport_cost_total: 100,
        marketing_cost_total: 50,
        labour_cost_total: 20,
        other_cost_total: 10,
        commission_pct: 5,
        notes: null,
        updated_at: '2026-11-18T10:00:00',
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const saved = await savePlan(12, {
      channel: 'farm_gate',
      expected_retail_price_per_kg: 40,
      wastage_pct: 10,
      transport_cost_total: 100,
    });
    expect(saved.channel).toBe('farm_gate');
    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/b2c/plans/12');
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(init.method).toBe('PUT');
    expect(JSON.parse(String(init.body))).toMatchObject({ wastage_pct: 10, transport_cost_total: 100 });
  });

  it('requests an estimate with POST and optional overrides', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(estimate()));
    vi.stubGlobal('fetch', fetchMock);

    const result = await estimatePlan(12, { commission_pct: 5 });
    expect(result.net_return).toBe(3060);
    expect(result.provenance).toBe('ESTIMATE');
    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/b2c/plans/12/estimate');
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(init.method).toBe('POST');
    expect(JSON.parse(String(init.body))).toEqual({ commission_pct: 5 });
  });

  it('surfaces the server message when a price is missing', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse(
        {
          detail: {
            code: 'invalid_b2c',
            message:
              'No retail price supplied. Select a verified reference or enter your own observed price before calculating.',
          },
        },
        400,
      ),
    );
    vi.stubGlobal('fetch', fetchMock);

    await expect(estimatePlan(12)).rejects.toThrow(/No retail price supplied/);
  });
});

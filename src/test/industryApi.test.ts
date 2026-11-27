import { afterEach, describe, expect, it, vi } from 'vitest';
import { tokenStore } from '../lib/apiClient';
import {
  categoryLabel,
  canPublishRequirement,
  formatDistance,
  formatPricePerKg,
  formatQuantityRange,
  formatValidity,
  gradeList,
  isVerified,
  matchStatusLabel,
  matchStatusTone,
  requirementIsLive,
  sortMatches,
  verificationLabel,
  verificationTone,
} from '../lib/industries';
import type { Industry, IndustryRequirement, MatchResult } from '../lib/industries';
import {
  getIndustryContact,
  listIndustries,
  listPendingIndustries,
  matchListing,
  updateRequirement,
  verifyIndustry,
} from '../services/industriesApi';

const jsonResponse = (body: unknown, status = 200) => ({
  ok: status >= 200 && status < 300,
  status,
  statusText: status === 200 ? 'OK' : 'Error',
  headers: { get: () => 'application/json' },
  json: async () => body,
  text: async () => JSON.stringify(body),
});

const industry = (overrides: Partial<Industry> = {}): Industry => ({
  id: 7,
  buyer_id: 3,
  industry_name: 'Verified Tomato Unit',
  category: 'vegetable_processing',
  description: null,
  address_line: null,
  city: 'Kolar',
  state: 'Karnataka',
  district: 'Kolar',
  pin_code: null,
  latitude: 13.13,
  longitude: 78.13,
  annual_capacity_mt: 1200,
  contact_person: null,
  contact_phone: null,
  contact_email: null,
  website: null,
  acceptable_defects: '<=10%',
  processing_purpose: 'Puree',
  pickup_available: true,
  data_origin: 'user_registered',
  verification: 'verified',
  is_active: true,
  is_demonstration: false,
  contact_visible: false,
  requirements: [],
  created_at: '2026-11-18T10:00:00',
  updated_at: '2026-11-18T10:00:00',
  ...overrides,
});

const requirement = (overrides: Partial<IndustryRequirement> = {}): IndustryRequirement => ({
  id: 11,
  industry_id: 7,
  crop_id: 'crop_tomato',
  variety: 'Hybrid',
  required_grades: 'A,B',
  min_freshness_pct: 70,
  min_quantity_kg: 100,
  max_quantity_kg: 5000,
  offered_price_per_kg: 30,
  procurement_frequency: null,
  delivery_terms: null,
  preferred_state: 'Karnataka',
  preferred_district: 'Kolar',
  max_distance_km: 150,
  processing_purpose: 'Puree',
  valid_from: null,
  valid_to: null,
  is_active: true,
  is_currently_valid: true,
  created_at: '2026-11-18T10:00:00',
  updated_at: '2026-11-18T10:00:00',
  ...overrides,
});

const match = (overrides: Partial<MatchResult> = {}): MatchResult => ({
  industry_id: 7,
  industry_name: 'Verified Tomato Unit',
  requirement_id: 11,
  industry_category: 'vegetable_processing',
  state: 'Karnataka',
  district: 'Kolar',
  match_status: 'matched',
  match_score: 100,
  matched_criteria: [],
  unmatched_criteria: [],
  missing_information: [],
  reasons: [],
  rejection_reasons: [],
  verification: 'verified',
  data_origin: 'user_registered',
  source: 'buyer requirement',
  contact_available: true,
  contact_phone: null,
  contact_email: null,
  website: null,
  disclaimer: 'Not a purchase confirmation.',
  ...overrides,
});

describe('industry presentation helpers (Phase B)', () => {
  it('labels categories and verification states', () => {
    expect(categoryLabel('pulp_and_puree')).toBe('Pulp & purée plant');
    expect(categoryLabel('custom_unit')).toBe('custom unit');
    expect(verificationLabel('verified')).toBe('Verified by administrator');
    expect(verificationTone('pending')).toBe('warning');
    expect(verificationTone('verified')).toBe('success');
    expect(verificationTone('rejected')).toBe('danger');
  });

  it('labels match outcomes and orders the strongest first', () => {
    expect(matchStatusLabel('partial')).toBe('More information needed');
    expect(matchStatusTone('not_matched')).toBe('danger');
    const ordered = sortMatches([
      match({ requirement_id: 1, match_status: 'not_matched', match_score: 10 }),
      match({ requirement_id: 2, match_status: 'matched', match_score: 90 }),
      match({ requirement_id: 3, match_status: 'partial', match_score: 70 }),
    ]);
    expect(ordered.map((item) => item.match_status)).toEqual(['matched', 'partial', 'not_matched']);
  });

  it('formats prices, quantities, distances and validity honestly', () => {
    expect(formatPricePerKg(null)).toBe('Not published');
    expect(formatPricePerKg(30)).toContain('30');
    expect(formatQuantityRange(100, 5000)).toBe('100 – 5,000 kg');
    expect(formatQuantityRange(100, null)).toBe('≥ 100 kg');
    expect(formatDistance(null)).toBe('No distance limit');
    expect(formatDistance(150)).toBe('Within 150 km');
    expect(formatValidity(null, null)).toBe('No validity window published');
    expect(formatValidity('2026-01-01', '2026-12-31')).toBe('2026-01-01 → 2026-12-31');
  });

  it('parses grade lists and gates requirement publishing on verification', () => {
    expect(gradeList('a, b ,,c')).toEqual(['A', 'B', 'C']);
    expect(gradeList(null)).toEqual([]);
    expect(isVerified(industry())).toBe(true);
    expect(isVerified(industry({ verification: 'pending' }))).toBe(false);
    expect(canPublishRequirement(industry())).toBe(true);
    expect(canPublishRequirement(industry({ verification: 'pending' }))).toBe(false);
    expect(canPublishRequirement(industry({ is_active: false }))).toBe(false);
  });

  it('only treats active and currently-valid requirements as live', () => {
    expect(requirementIsLive(requirement())).toBe(true);
    expect(requirementIsLive(requirement({ is_active: false }))).toBe(false);
    expect(requirementIsLive(requirement({ is_currently_valid: false }))).toBe(false);
  });
});

describe('industry api client (Phase B)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    tokenStore.clear();
  });

  it('lists the public directory with filters and bearer auth', async () => {
    tokenStore.set('farmer-token');
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ total: 1, page: 1, page_size: 20, items: [industry()] }));
    vi.stubGlobal('fetch', fetchMock);

    const response = await listIndustries({ crop_id: 'crop_tomato', state: 'Karnataka', verified_only: true });

    expect(response.total).toBe(1);
    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/industries');
    expect(url).toContain('crop_id=crop_tomato');
    expect(url).toContain('verified_only=true');
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer farmer-token');
  });

  it('fetches contact details and hides them for pending industries server-side', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        industry_id: 7,
        industry_name: 'Pending Unit',
        verification: 'pending',
        contact_person: null,
        contact_phone: null,
        contact_email: null,
        website: null,
        note: 'Contact details are withheld until an administrator verifies this industry.',
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const details = await getIndustryContact(7);
    expect(details.contact_phone).toBeNull();
    expect(details.note).toMatch(/withheld/i);
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain('/api/v1/industries/7/contact');
  });

  it('runs a match for a saved listing', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse([match()]));
    vi.stubGlobal('fetch', fetchMock);

    const results = await matchListing('PL-20261118-ABCD1234');
    expect(results[0].match_status).toBe('matched');
    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/industries/match/listing/PL-20261118-ABCD1234');
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(init.method).toBe('POST');
  });

  it('verifies an industry as an administrator', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(industry()));
    vi.stubGlobal('fetch', fetchMock);

    const result = await verifyIndustry(7, true);
    expect(result.verification).toBe('verified');
    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/industries/7/verify?approved=true');
  });

  it('surfaces backend validation errors instead of swallowing them', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ detail: { code: 'invalid_industry', message: 'Unknown crop' } }, 400),
    );
    vi.stubGlobal('fetch', fetchMock);

    await expect(updateRequirement(11, { min_quantity_kg: 10 })).rejects.toThrow(/Unknown crop/);
  });

  it('loads the pending verification queue for admins', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse([industry({ verification: 'pending' })]));
    vi.stubGlobal('fetch', fetchMock);

    const pending = await listPendingIndustries();
    expect(pending[0].verification).toBe('pending');
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain('/api/v1/industries/admin/pending');
  });
});

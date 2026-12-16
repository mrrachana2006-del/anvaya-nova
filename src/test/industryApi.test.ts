import { afterEach, describe, expect, it, vi } from 'vitest';
import { tokenStore } from '../lib/apiClient';
import {
  canCloseRequirement,
  canEditRequirement,
  canPauseRequirement,
  canPublishRequirement,
  canPublishRequirementStatus,
  canResumeRequirement,
  canSubmitForReview,
  categoryLabel,
  factorStatusLabel,
  factorStatusTone,
  filterListingMatches,
  filterMatches,
  formatDistance,
  formatDistanceKm,
  formatPricePerKg,
  formatPriceRange,
  formatQuantityRange,
  formatTotalQuantity,
  formatValidity,
  gradeList,
  isVerified,
  matchStatusLabel,
  matchStatusTone,
  qualitySourceLabel,
  requirementIsLive,
  requirementStatusLabel,
  requirementStatusTone,
  sortListingMatches,
  sortMatches,
  sortMatchesBy,
  verificationLabel,
  verificationTone,
  workflowStateLabel,
  workflowStateTone,
} from '../lib/industries';
import type {
  Industry,
  IndustryRequirement,
  ListingMatchResult,
  MatchResult,
} from '../lib/industries';
import {
  closeRequirement,
  getIndustryContact,
  getIndustryVerificationHistory,
  getRequirementHistory,
  listAllRequirements,
  listIndustries,
  listMyIndustries,
  listMyRequirements,
  listPendingIndustries,
  matchListing,
  matchRequirement,
  pauseRequirement,
  publishRequirement,
  reinstateIndustry,
  resumeRequirement,
  submitIndustryForReview,
  suspendIndustry,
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
  business_registration_number: null,
  business_registration_type: null,
  gstin: null,
  supported_commodities: [],
  processing_capacity_note: null,
  data_origin: 'user_registered',
  verification: 'verified',
  workflow_state: 'verified',
  review_started_at: null,
  reviewed_at: null,
  reviewed_by: null,
  verification_note: null,
  suspended_at: null,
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
  eligible: true,
  score_breakdown: [],
  unmet_requirements: [],
  explanation: 'Recommended for the verified unit.',
  distance_km: null,
  quantity_kg: 500,
  required_min_quantity_kg: 100,
  required_max_quantity_kg: 5000,
  remaining_capacity_kg: null,
  required_grades: 'A,B',
  min_freshness_pct: 70,
  max_distance_km: null,
  offered_price_per_kg: 30,
  price_type: 'indicative',
  price_note: 'Indicative price only.',
  quality_source: 'farmer_declared',
  quality_certified: false,
  ...overrides,
});

const listingMatch = (
  overrides: Partial<ListingMatchResult> = {},
): ListingMatchResult => ({
  listing_id: 21,
  listing_code: 'PL-20261210-ABCD1234',
  title: 'Fresh tomato lot',
  crop_id: 'crop_tomato',
  variety: 'Hybrid',
  grade: 'A',
  freshness_label: 'Fresh',
  freshness_score: 85,
  quantity_kg: 500,
  unit: 'kg',
  available_from: '2026-12-10',
  available_until: '2026-12-20',
  state: 'Karnataka',
  district: 'Kolar',
  village: 'Vemgal',
  collection_location: 'Kolar APMC',
  asking_price_per_kg: 25,
  price_unit: 'INR_per_kg',
  quality_source: 'ai_assisted',
  quality_certified: false,
  distance_km: null,
  match_status: 'matched',
  match_score: 92,
  eligible: true,
  matched_criteria: [],
  unmatched_criteria: [],
  missing_information: [],
  reasons: [],
  rejection_reasons: [],
  unmet_requirements: [],
  score_breakdown: [],
  explanation: 'Listing satisfies the requirement.',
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

  it('labels workflow states and gates review submission honestly', () => {
    expect(workflowStateLabel('under_review')).toContain('Under review');
    expect(workflowStateTone('registered')).toBe('warning');
    expect(workflowStateTone('under_review')).toBe('info');
    expect(workflowStateTone('verified')).toBe('success');
    expect(workflowStateTone('suspended')).toBe('danger');
    expect(canSubmitForReview(industry({ workflow_state: 'registered' }))).toBe(true);
    expect(canSubmitForReview(industry({ workflow_state: 'rejected' }))).toBe(true);
    expect(canSubmitForReview(industry({ workflow_state: 'under_review' }))).toBe(false);
    expect(canSubmitForReview(industry({ workflow_state: 'verified' }))).toBe(false);
    expect(
      canSubmitForReview(industry({ workflow_state: 'registered', is_demonstration: true })),
    ).toBe(false);
  });

  it('filters and sorts explainable matches', () => {
    expect(factorStatusLabel('missing')).toBe('Unknown');
    expect(factorStatusTone('matched')).toBe('success');
    expect(factorStatusTone('unmet')).toBe('danger');
    expect(qualitySourceLabel('ai_assisted')).toContain('AI-assisted');
    expect(formatDistanceKm(null)).toBe('Distance unavailable');
    expect(formatDistanceKm(12.34)).toContain('12.3');

    const results = [
      match({ requirement_id: 1, match_status: 'matched', match_score: 90, eligible: true, distance_km: 30 }),
      match({ requirement_id: 2, match_status: 'partial', match_score: 70, eligible: false, distance_km: 5 }),
      match({ requirement_id: 3, match_status: 'matched', match_score: 60, eligible: true, distance_km: null }),
    ];
    expect(filterMatches(results, { eligibleOnly: true }).map((item) => item.requirement_id)).toEqual([
      1, 3,
    ]);
    expect(
      filterMatches(results, { minScore: 65 }).map((item) => item.requirement_id),
    ).toEqual([1, 2]);
    expect(sortMatchesBy(results, 'score').map((item) => item.requirement_id)).toEqual([1, 3, 2]);
    expect(sortMatchesBy(results, 'distance').map((item) => item.requirement_id)).toEqual([2, 1, 3]);
  });

  it('filters and sorts industry-side listing matches without inventing distance', () => {
    const items = [
      listingMatch({ listing_id: 1, grade: 'A', quantity_kg: 500, state: 'Karnataka', match_score: 90, distance_km: null }),
      listingMatch({ listing_id: 2, grade: 'C', quantity_kg: 50, state: 'Tamil Nadu', match_score: 40, distance_km: 8 }),
      listingMatch({ listing_id: 3, grade: 'A', quantity_kg: 800, state: 'Karnataka', match_score: 70, distance_km: 20 }),
    ];
    expect(
      filterListingMatches(items, { grade: 'A', state: 'karnataka', minQuantityKg: 100 }).map(
        (item) => item.listing_id,
      ),
    ).toEqual([1, 3]);
    expect(
      filterListingMatches(items, { minScore: 60 }).map((item) => item.listing_id),
    ).toEqual([1, 3]);
    expect(sortListingMatches(items, 'score').map((item) => item.listing_id)).toEqual([1, 3, 2]);
    expect(sortListingMatches(items, 'distance').map((item) => item.listing_id)).toEqual([2, 3, 1]);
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

  it('loads industry-side listing matches with filters and no farmer contact fields', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        requirement_id: 11,
        industry_id: 7,
        total: 1,
        eligible_total: 1,
        sort_by: 'distance',
        items: [listingMatch()],
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const response = await matchRequirement(11, {
      state: 'Karnataka',
      grade: 'A',
      min_quantity_kg: 100,
      sort_by: 'distance',
      eligible_only: true,
    });
    expect(response.items[0].listing_code).toBe('PL-20261210-ABCD1234');
    expect(response.items[0]).not.toHaveProperty('farmer_id');
    expect(response.items[0]).not.toHaveProperty('contact_phone');

    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/industries/requirements/11/matches');
    expect(url).toContain('state=Karnataka');
    expect(url).toContain('grade=A');
    expect(url).toContain('min_quantity_kg=100');
    expect(url).toContain('sort_by=distance');
    expect(url).toContain('eligible_only=true');
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(init.method).toBe('GET');
  });

  it('verifies an industry as an administrator with stored evidence', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(industry()));
    vi.stubGlobal('fetch', fetchMock);

    const result = await verifyIndustry(7, true, {
      evidence_type: 'registry_certificate',
      evidence_reference: 'CERT-001',
    });
    expect(result.verification).toBe('verified');
    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/industries/7/verify?approved=true');
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(JSON.parse(String(init.body))).toMatchObject({
      evidence_type: 'registry_certificate',
      evidence_reference: 'CERT-001',
    });
  });

  it('submits a registration for review', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse(industry({ workflow_state: 'under_review' })));
    vi.stubGlobal('fetch', fetchMock);

    const result = await submitIndustryForReview(7);
    expect(result.workflow_state).toBe('under_review');
    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/industries/7/submit-review');
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(init.method).toBe('POST');
  });

  it('suspends and reinstates an industry', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(industry({ verification: 'suspended', workflow_state: 'suspended' })))
      .mockResolvedValueOnce(jsonResponse(industry({ verification: 'pending', workflow_state: 'under_review' })));
    vi.stubGlobal('fetch', fetchMock);

    const suspended = await suspendIndustry(7, 'Registry suspension');
    expect(suspended.workflow_state).toBe('suspended');
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain('/industries/7/suspend');

    const reinstated = await reinstateIndustry(7, 'Suspension lifted');
    expect(reinstated.workflow_state).toBe('under_review');
    expect(String(fetchMock.mock.calls[1]?.[0] ?? '')).toContain('/industries/7/reinstate');
  });

  it('loads the append-only verification history', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        industry_id: 7,
        total: 1,
        items: [
          {
            id: 1,
            industry_id: 7,
            action: 'submitted_for_review',
            from_state: 'registered',
            to_state: 'under_review',
            actor_user_id: 3,
            actor_role: 'buyer',
            reason: null,
            evidence_type: null,
            evidence_reference: null,
            notes: null,
            created_at: '2026-12-01T10:00:00',
          },
        ],
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const history = await getIndustryVerificationHistory(7);
    expect(history.items[0].action).toBe('submitted_for_review');
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain(
      '/industries/7/verification-history',
    );
  });

  it('surfaces backend validation errors instead of swallowing them', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ detail: { code: 'invalid_industry', message: 'Unknown crop' } }, 400),
    );
    vi.stubGlobal('fetch', fetchMock);

    await expect(updateRequirement(11, { min_quantity_kg: 10 })).rejects.toThrow(/Unknown crop/);
  });

  it('loads the pending verification queue for admins', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        total: 1,
        page: 1,
        page_size: 100,
        items: [industry({ verification: 'pending' })],
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const pending = await listPendingIndustries();
    expect(pending[0].verification).toBe('pending');
    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/industries/admin/pending');
    expect(url).toContain('page=1');
    expect(url).toContain('page_size=100');
  });

  it('unwraps the paginated owner industry list', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        total: 1,
        page: 1,
        page_size: 100,
        items: [industry({ id: 4 })],
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const mine = await listMyIndustries();
    expect(mine[0].id).toBe(4);
    const url = String(fetchMock.mock.calls[0]?.[0] ?? '');
    expect(url).toContain('/api/v1/industries/mine/list');
    expect(url).toContain('page=1');
    expect(url).toContain('page_size=100');
  });
});

describe('procurement requirement lifecycle (Stage 6.2)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    tokenStore.clear();
  });

  it('labels statuses and gates actions by lifecycle state', () => {
    expect(requirementStatusLabel('draft')).toBe('Draft');
    expect(requirementStatusLabel('published')).toBe('Published');
    expect(requirementStatusLabel('paused')).toBe('Paused');
    expect(requirementStatusLabel('closed')).toBe('Closed');
    expect(requirementStatusLabel('expired')).toBe('Expired');
    expect(requirementStatusTone('published')).toBe('success');
    expect(requirementStatusTone('draft')).toBe('info');
    expect(requirementStatusTone('paused')).toBe('warning');
    expect(requirementStatusTone('expired')).toBe('danger');

    const states: Array<NonNullable<IndustryRequirement['status']>> = [
      'draft',
      'published',
      'paused',
      'closed',
      'expired',
    ];
    for (const status of states) {
      const item = requirement({ status, is_active: status === 'published' });
      expect(canEditRequirement(item)).toBe(
        status === 'draft' || status === 'published' || status === 'paused',
      );
      expect(canPublishRequirementStatus(item)).toBe(status === 'draft');
      expect(canPauseRequirement(item)).toBe(status === 'published');
      expect(canResumeRequirement(item)).toBe(status === 'paused');
      expect(canCloseRequirement(item)).toBe(
        status === 'draft' || status === 'published' || status === 'paused',
      );
    }
  });

  it('formats price ranges, totals and only treats published items as live', () => {
    expect(formatPriceRange(30, null, null)).toContain('30');
    expect(formatPriceRange(null, 20, 35)).toContain('20');
    expect(formatPriceRange(null, 20, 35)).toContain('35');
    expect(formatPriceRange(null, null, 40)).toContain('40');
    expect(formatTotalQuantity(5000, 'kg')).toBe('5,000 kg');
    expect(formatTotalQuantity(null)).toBe('Not published');

    expect(requirementIsLive(requirement({ status: 'published' }))).toBe(true);
    expect(requirementIsLive(requirement({ status: 'draft', is_active: true }))).toBe(false);
    expect(requirementIsLive(requirement({ status: 'paused', is_active: true }))).toBe(false);
    expect(requirementIsLive(requirement({ status: 'closed', is_active: true }))).toBe(false);
    expect(requirementIsLive(requirement({ status: 'expired', is_active: true }))).toBe(false);
  });

  it('loads owner and admin requirement lists', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        jsonResponse({ total: 1, page: 1, page_size: 100, items: [requirement({ status: 'draft' })] }),
      )
      .mockResolvedValueOnce(
        jsonResponse({ total: 1, page: 1, page_size: 100, items: [requirement({ status: 'published' })] }),
      );
    vi.stubGlobal('fetch', fetchMock);

    const mine = await listMyRequirements();
    expect(mine.items[0].status).toBe('draft');
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain(
      '/api/v1/industries/requirements/mine',
    );

    const all = await listAllRequirements({ status: 'published' });
    expect(all.items[0].status).toBe('published');
    const adminUrl = String(fetchMock.mock.calls[1]?.[0] ?? '');
    expect(adminUrl).toContain('/api/v1/industries/requirements/admin/all');
    expect(adminUrl).toContain('status=published');
  });

  it('posts every lifecycle transition with the expected version', async () => {
    const fetchMock = vi
      .fn()
      .mockImplementation(() =>
        Promise.resolve(jsonResponse(requirement({ status: 'published' }))),
      );
    vi.stubGlobal('fetch', fetchMock);

    await publishRequirement(11, { reason: 'Ready', expected_version: 2 });
    await pauseRequirement(11, { expected_version: 3 });
    await resumeRequirement(11, { expected_version: 4 });
    await closeRequirement(11, { reason: 'Sourced', expected_version: 5 });

    const calls = fetchMock.mock.calls.map((call) => ({
      url: String(call[0] ?? ''),
      init: call[1] as RequestInit,
    }));
    expect(calls[0].url).toContain('/requirements/11/publish');
    expect(calls[1].url).toContain('/requirements/11/pause');
    expect(calls[2].url).toContain('/requirements/11/resume');
    expect(calls[3].url).toContain('/requirements/11/close');
    for (const call of calls) {
      expect(call.init.method).toBe('POST');
    }
    expect(JSON.parse(String(calls[0].init.body))).toMatchObject({
      reason: 'Ready',
      expected_version: 2,
    });
    expect(JSON.parse(String(calls[3].init.body))).toMatchObject({
      reason: 'Sourced',
      expected_version: 5,
    });
  });

  it('loads the append-only requirement history', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        requirement_id: 11,
        total: 1,
        items: [
          {
            id: 1,
            requirement_id: 11,
            action: 'published',
            from_status: 'draft',
            to_status: 'published',
            actor_user_id: 3,
            actor_role: 'buyer',
            reason: null,
            changes: null,
            created_at: '2026-12-02T10:00:00',
          },
        ],
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const history = await getRequirementHistory(11);
    expect(history.items[0].action).toBe('published');
    expect(String(fetchMock.mock.calls[0]?.[0] ?? '')).toContain(
      '/requirements/11/history',
    );
  });

  it('sends new procurement fields when saving a requirement', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse(requirement({ status: 'draft' })));
    vi.stubGlobal('fetch', fetchMock);

    await updateRequirement(11, {
      title: 'Tomato requirement',
      status: 'draft',
      total_quantity_kg: 5000,
      min_price_per_kg: 20,
      max_price_per_kg: 30,
      price_type: 'confirmed',
      collection_location: 'Kolar APMC',
      quality_requirements: 'Firm and uniform',
      moisture_max_pct: 12,
      expected_version: 4,
    });

    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(JSON.parse(String(init.body))).toMatchObject({
      title: 'Tomato requirement',
      total_quantity_kg: 5000,
      price_type: 'confirmed',
      expected_version: 4,
    });
  });
});

import '@testing-library/jest-dom/vitest';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { IndustryConnectPage } from '../pages/IndustryConnectPage';
import type { Industry, IndustryRequirement, MatchResult } from '../lib/industries';

const mocks = vi.hoisted(() => ({
  role: { value: 'farmer' as 'farmer' | 'buyer' | 'admin' },
  listIndustries: vi.fn(),
  matchListing: vi.fn(),
  matchRequirement: vi.fn(),
  listMyIndustries: vi.fn(),
  getCrops: vi.fn(),
  apiGet: vi.fn(),
}));

vi.mock('../lib/auth', () => ({
  useAuth: () => ({ user: { role: mocks.role.value } }),
}));

vi.mock('../lib/apiClient', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/apiClient')>();
  return {
    ...actual,
    api: {
      get: mocks.apiGet,
      post: vi.fn(),
      patch: vi.fn(),
      del: vi.fn(),
      upload: vi.fn(),
    },
  };
});

vi.mock('../services/api', () => ({
  getCrops: mocks.getCrops,
}));

vi.mock('../services/industriesApi', () => ({
  listIndustries: mocks.listIndustries,
  matchListing: mocks.matchListing,
  matchRequirement: mocks.matchRequirement,
  listMyIndustries: mocks.listMyIndustries,
  listPendingIndustries: vi.fn(),
  closeRequirement: vi.fn(),
  createRequirement: vi.fn(),
  getIndustryVerificationHistory: vi.fn(),
  getRequirementHistory: vi.fn(),
  pauseRequirement: vi.fn(),
  publishRequirement: vi.fn(),
  resumeRequirement: vi.fn(),
  submitIndustryForReview: vi.fn(),
  updateIndustry: vi.fn(),
  updateRequirement: vi.fn(),
  verifyIndustry: vi.fn(),
}));

const listing = {
  id: 21,
  listing_code: 'PL-20261210-ABCD1234',
  farmer_id: 1,
  title: 'Fresh tomato lot',
  crop_id: 'crop_tomato',
  variety: 'Hybrid',
  quantity_kg: 500,
  quantity: 500,
  unit: 'kg',
  grade: 'A',
  freshness_score: 85,
  freshness_label: 'Fresh',
  harvest_date: null,
  available_from: '2026-12-10',
  available_until: '2026-12-20',
  state: 'Karnataka',
  district: 'Kolar',
  village: 'Vemgal',
  collection_location: 'Kolar APMC',
  asking_price_per_kg: 25,
  price_original: 25,
  price_unit: 'INR_per_kg',
  status: 'published' as const,
  notes: null,
  quality_analysis_id: null,
  quality: null,
  image_paths: [],
  published_at: '2026-12-10T08:00:00',
  withdrawn_at: null,
  expired_at: null,
  version: 1,
  is_expired: false,
  created_at: '2026-12-10T08:00:00',
  updated_at: '2026-12-10T08:00:00',
};

const farmerMatch = (overrides: Partial<MatchResult> = {}): MatchResult => ({
  industry_id: 7,
  industry_name: 'Verified Tomato Unit',
  requirement_id: 11,
  industry_category: 'vegetable_processing',
  state: 'Karnataka',
  district: 'Kolar',
  match_status: 'matched',
  match_score: 91,
  matched_criteria: [],
  unmatched_criteria: [],
  missing_information: [],
  reasons: [],
  rejection_reasons: [],
  verification: 'verified',
  data_origin: 'user_registered',
  source: 'buyer requirement',
  contact_available: false,
  contact_phone: null,
  contact_email: null,
  website: null,
  disclaimer: 'Not an offer or confirmed purchase.',
  eligible: true,
  score_breakdown: [
    {
      factor: 'commodity',
      label: 'Commodity compatibility',
      weight: 0.3,
      status: 'matched',
      contribution: 0.3,
      detail: 'accepts crop_tomato',
    },
    {
      factor: 'quantity',
      label: 'Quantity compatibility',
      weight: 0.15,
      status: 'matched',
      contribution: 0.15,
      detail: '500 kg within 100-5000 kg',
    },
  ],
  unmet_requirements: ['Quality compatibility'],
  explanation:
    'Recommended for Verified Tomato Unit: satisfies Commodity compatibility. The score is a weighted rule-based comparison, not an AI accuracy percentage and not a guarantee of purchase.',
  distance_km: 12.5,
  quantity_kg: 500,
  required_min_quantity_kg: 100,
  required_max_quantity_kg: 5000,
  remaining_capacity_kg: 4000,
  required_grades: 'A,B',
  min_freshness_pct: 70,
  max_distance_km: 150,
  offered_price_per_kg: 30,
  price_type: 'indicative',
  price_note: 'Indicative price only; it is not a confirmed buying offer.',
  quality_source: 'farmer_declared',
  quality_certified: false,
  ...overrides,
});

const requirement: IndustryRequirement = {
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
  valid_from: '2026-12-01',
  valid_to: '2027-01-01',
  is_active: true,
  is_currently_valid: true,
  status: 'published',
  title: 'Tomato procurement requirement',
  total_quantity_kg: 5000,
  quantity_unit: 'kg',
  currency: 'INR',
  price_unit: 'INR_per_kg',
  price_type: 'indicative',
  min_price_per_kg: null,
  max_price_per_kg: null,
  collection_location: 'Kolar APMC',
  quality_requirements: 'Firm and uniform',
  moisture_max_pct: 12,
  version: 1,
  created_at: '2026-12-01T08:00:00',
  updated_at: '2026-12-01T08:00:00',
};

const industry: Industry = {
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
  supported_commodities: ['crop_tomato'],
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
  contact_visible: true,
  requirements: [requirement],
  created_at: '2026-12-01T08:00:00',
  updated_at: '2026-12-01T08:00:00',
};

const renderPage = () =>
  render(
    <MemoryRouter>
      <IndustryConnectPage />
    </MemoryRouter>,
  );

beforeEach(() => {
  vi.clearAllMocks();
  mocks.role.value = 'farmer';
  mocks.getCrops.mockResolvedValue({
    crops: [{ crop_id: 'crop_tomato', common_name: 'Tomato' }],
  });
  mocks.listIndustries.mockResolvedValue({ total: 0, page: 1, page_size: 50, items: [] });
  mocks.apiGet.mockResolvedValue({ total: 1, items: [listing] });
  mocks.listMyIndustries.mockResolvedValue([industry]);
});

describe('Stage 6.4 matching views', () => {
  it('shows farmer matches with score, explanation and factor breakdown', async () => {
    mocks.matchListing.mockResolvedValue([farmerMatch()]);

    renderPage();
    await userEvent.click(await screen.findByRole('tab', { name: 'Match my produce' }));
    await screen.findByText('Match one of your listings');

    const listingSelect = screen.getAllByRole('combobox')[0];
    await userEvent.selectOptions(listingSelect, listing.listing_code);
    await userEvent.click(screen.getByRole('button', { name: 'Run match' }));

    expect(await screen.findByText('Score 91')).toBeInTheDocument();
    expect(screen.getByText(/12.5 km away/)).toBeInTheDocument();
    expect(screen.getByText('Eligible')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Why this result' }));

    expect(
      screen.getByText(/weighted rule-based comparison, not an AI accuracy percentage/),
    ).toBeInTheDocument();
    expect(screen.getByText(/Score breakdown/)).toBeInTheDocument();
    expect(screen.getAllByText(/Commodity compatibility/).length).toBeGreaterThan(0);
    expect(screen.getByText(/Unmet requirements: Quality compatibility/)).toBeInTheDocument();
    expect(screen.getByText(/not laboratory-certified/)).toBeInTheDocument();
  });

  it('shows an honest empty state when no requirement covers the lot', async () => {
    mocks.matchListing.mockResolvedValue([]);

    renderPage();
    await userEvent.click(await screen.findByRole('tab', { name: 'Match my produce' }));
    await screen.findByText('Match one of your listings');
    const listingSelect = screen.getAllByRole('combobox')[0];
    await userEvent.selectOptions(listingSelect, listing.listing_code);
    await userEvent.click(screen.getByRole('button', { name: 'Run match' }));

    expect(
      await screen.findByText('No verified industry requirement covers this lot'),
    ).toBeInTheDocument();
  });

  it('lets an industry open published listings for a live requirement', async () => {
    mocks.role.value = 'buyer';
    mocks.matchRequirement.mockResolvedValue({
      requirement_id: 11,
      industry_id: 7,
      total: 1,
      eligible_total: 1,
      sort_by: 'score',
      items: [
        {
          listing_id: 21,
          listing_code: listing.listing_code,
          title: listing.title,
          crop_id: listing.crop_id,
          variety: listing.variety,
          grade: listing.grade,
          freshness_label: listing.freshness_label,
          freshness_score: listing.freshness_score,
          quantity_kg: listing.quantity_kg,
          unit: listing.unit,
          available_from: listing.available_from,
          available_until: listing.available_until,
          state: listing.state,
          district: listing.district,
          village: listing.village,
          collection_location: listing.collection_location,
          asking_price_per_kg: listing.asking_price_per_kg,
          price_unit: listing.price_unit,
          quality_source: 'ai_assisted',
          quality_certified: false,
          distance_km: null,
          match_status: 'matched',
          match_score: 88,
          eligible: true,
          matched_criteria: [],
          unmatched_criteria: [],
          missing_information: ['farmer_coordinates'],
          reasons: [],
          rejection_reasons: [],
          unmet_requirements: [],
          score_breakdown: [],
          explanation: 'Listing satisfies the published requirement.',
          disclaimer: 'Not a purchase agreement.',
        },
      ],
    });

    renderPage();
    await userEvent.click(await screen.findByRole('tab', { name: 'My industry' }));
    await userEvent.click(
      await screen.findByRole('button', { name: 'Find matching listings' }),
    );

    expect(await screen.findByText('Matching farmer listings')).toBeInTheDocument();
    expect(screen.getByText(/Score 88/)).toBeInTheDocument();
    expect(screen.getByText(/AI-assisted farmer assessment/)).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Why this listing' }));
    expect(screen.getByText(/Listing satisfies the published requirement/)).toBeInTheDocument();
    expect(screen.getByText(/Missing information: farmer_coordinates/)).toBeInTheDocument();
  });

  it('shows an error state when requirement matching fails', async () => {
    mocks.role.value = 'buyer';
    mocks.matchRequirement.mockRejectedValue(new Error('Requirement is paused.'));

    renderPage();
    await userEvent.click(await screen.findByRole('tab', { name: 'My industry' }));
    await userEvent.click(
      await screen.findByRole('button', { name: 'Find matching listings' }),
    );

    expect(
      await screen.findByText('Could not load matching listings'),
    ).toBeInTheDocument();
    expect(screen.getByText(/Requirement is paused/)).toBeInTheDocument();
  });
});

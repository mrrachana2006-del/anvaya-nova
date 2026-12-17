import '@testing-library/jest-dom/vitest';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { IndustryConnectPage } from '../pages/IndustryConnectPage';
import type { MatchResult } from '../lib/industries';
import type { Enquiry, EnquiryEvent } from '../lib/enquiries';
import { ENQUIRY_DISCLAIMER } from '../lib/enquiries';

const mocks = vi.hoisted(() => ({
  role: { value: 'farmer' as 'farmer' | 'buyer' | 'admin' },
  listIndustries: vi.fn(),
  matchListing: vi.fn(),
  matchRequirement: vi.fn(),
  listMyIndustries: vi.fn(),
  listPendingIndustries: vi.fn(),
  getCrops: vi.fn(),
  apiGet: vi.fn(),
  listMyEnquiries: vi.fn(),
  listIncomingEnquiries: vi.fn(),
  getEnquiryHistory: vi.fn(),
  createEnquiry: vi.fn(),
  withdrawEnquiry: vi.fn(),
  reviewEnquiry: vi.fn(),
  requestEnquiryInformation: vi.fn(),
  respondToEnquiry: vi.fn(),
  acceptEnquiry: vi.fn(),
  rejectEnquiry: vi.fn(),
  provideEnquiryInformation: vi.fn(),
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
  listPendingIndustries: mocks.listPendingIndustries,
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

vi.mock('../services/enquiriesApi', () => ({
  listMyEnquiries: mocks.listMyEnquiries,
  listIncomingEnquiries: mocks.listIncomingEnquiries,
  getEnquiry: vi.fn(),
  getEnquiryHistory: mocks.getEnquiryHistory,
  createEnquiry: mocks.createEnquiry,
  withdrawEnquiry: mocks.withdrawEnquiry,
  reviewEnquiry: mocks.reviewEnquiry,
  requestEnquiryInformation: mocks.requestEnquiryInformation,
  respondToEnquiry: mocks.respondToEnquiry,
  acceptEnquiry: mocks.acceptEnquiry,
  rejectEnquiry: mocks.rejectEnquiry,
  provideEnquiryInformation: mocks.provideEnquiryInformation,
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
  score_breakdown: [],
  unmet_requirements: [],
  explanation: 'Commodity and quantity match.',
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
  price_note: 'Indicative price only.',
  quality_source: 'farmer_declared',
  quality_certified: false,
  ...overrides,
});

const baseEnquiry = (overrides: Partial<Enquiry> = {}): Enquiry => ({
  id: 101,
  enquiry_code: 'ENQ-20261210-AAAA1111',
  status: 'submitted',
  is_terminal: false,
  awaits_farmer_response: false,
  message: 'We can supply this lot next week.',
  last_response: null,
  last_farmer_message: null,
  version: 1,
  farmer_id: 1,
  farmer_name: 'Stage 6.5 Farmer',
  farmer_code: 'ANVF-2026-0001',
  listing_id: 21,
  listing_code: listing.listing_code,
  industry_id: 7,
  industry_name: 'Verified Tomato Unit',
  industry_category: 'vegetable_processing',
  buyer_id: 3,
  requirement_id: 11,
  crop_id: 'crop_tomato',
  quantity_kg: 500,
  listing: {
    listing_id: 21,
    listing_code: listing.listing_code,
    title: listing.title,
    crop_id: 'crop_tomato',
    variety: 'Hybrid',
    grade: 'A',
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
    status: 'published',
  },
  requirement: {
    requirement_id: 11,
    industry_id: 7,
    title: 'Tomato procurement requirement',
    crop_id: 'crop_tomato',
    variety: 'Hybrid',
    required_grades: 'A,B',
    min_quantity_kg: 100,
    max_quantity_kg: 5000,
    offered_price_per_kg: 30,
    price_unit: 'INR_per_kg',
    price_type: 'indicative',
    valid_from: '2026-12-01',
    valid_to: '2027-01-01',
    status: 'published',
  },
  submitted_at: '2026-12-10T09:00:00',
  review_started_at: null,
  information_requested_at: null,
  accepted_at: null,
  rejected_at: null,
  withdrawn_at: null,
  created_at: '2026-12-10T09:00:00',
  updated_at: '2026-12-10T09:00:00',
  disclaimer: ENQUIRY_DISCLAIMER,
  ...overrides,
});

const historyEvent = (overrides: Partial<EnquiryEvent> = {}): EnquiryEvent => ({
  id: 1,
  enquiry_id: 101,
  action: 'submitted',
  from_status: null,
  to_status: 'submitted',
  actor_user_id: 1,
  actor_role: 'farmer',
  reason: null,
  message: 'We can supply this lot next week.',
  created_at: '2026-12-10T09:00:00',
  ...overrides,
});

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
  mocks.listMyIndustries.mockResolvedValue([]);
  mocks.listPendingIndustries.mockResolvedValue([]);
  mocks.apiGet.mockResolvedValue({ total: 1, items: [listing] });
  mocks.listMyEnquiries.mockResolvedValue({
    total: 0,
    page: 1,
    page_size: 100,
    items: [],
    status_counts: {},
  });
  mocks.listIncomingEnquiries.mockResolvedValue({
    total: 0,
    page: 1,
    page_size: 100,
    items: [],
    status_counts: {},
  });
  mocks.getEnquiryHistory.mockResolvedValue({ enquiry_id: 101, total: 1, items: [historyEvent()] });
});

describe('Stage 6.5 farmer enquiries and industry responses', () => {
  it('sends an enquiry from an eligible match and shows the real response notice', { timeout: 15000 }, async () => {
    mocks.matchListing.mockResolvedValue([farmerMatch()]);
    mocks.createEnquiry.mockResolvedValue(baseEnquiry());

    renderPage();
    await userEvent.click(await screen.findByRole('tab', { name: 'Match my produce' }));
    await screen.findByText('Match one of your listings');
    await userEvent.selectOptions(screen.getAllByRole('combobox')[0], listing.listing_code);
    await userEvent.click(screen.getByRole('button', { name: 'Run match' }));

    await userEvent.click(await screen.findByRole('button', { name: 'Send enquiry' }));
    expect(
      screen.getByText(/This sends a message about one of your published listings/),
    ).toBeInTheDocument();

    await userEvent.type(
      screen.getByPlaceholderText('Write a message about this enquiry.'),
      'We can supply 500 kg of grade A tomatoes.',
    );
    const submitButtons = screen.getAllByRole('button', { name: 'Send enquiry' });
    await userEvent.click(submitButtons[submitButtons.length - 1]);

    expect(mocks.createEnquiry).toHaveBeenCalledWith({
      listing_code: listing.listing_code,
      requirement_id: 11,
      message: 'We can supply 500 kg of grade A tomatoes.',
    });
    expect(
      await screen.findByText('Enquiry sent. The industry can now review it.'),
    ).toBeInTheDocument();
  });

  it('shows a farmer sent enquiry, its response, information request and history', async () => {
    mocks.listMyEnquiries.mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 100,
      items: [
        baseEnquiry({
          status: 'information_requested',
          awaits_farmer_response: true,
          last_response: 'Please confirm the harvest date and batch size.',
          information_requested_at: '2026-12-10T10:00:00',
          version: 2,
        }),
      ],
      status_counts: { information_requested: 1 },
    });
    mocks.provideEnquiryInformation.mockResolvedValue(
      baseEnquiry({ status: 'under_review', last_farmer_message: 'Harvested on the 3rd.', version: 3 }),
    );

    renderPage();
    await userEvent.click(await screen.findByRole('tab', { name: 'My enquiries' }));

    expect(await screen.findByText('ENQ-20261210-AAAA1111')).toBeInTheDocument();
    expect(screen.getAllByText('Information requested').length).toBeGreaterThan(0);
    expect(
      screen.getByText('Please confirm the harvest date and batch size.'),
    ).toBeInTheDocument();
    expect(screen.getByText(/waiting for the farmer/)).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Provide information' }));
    await userEvent.type(
      screen.getByPlaceholderText('Provide the information the industry requested.'),
      'Harvested on the 3rd; 500 kg in one lot.',
    );
    await userEvent.click(screen.getByRole('button', { name: 'Submit information' }));

    expect(mocks.provideEnquiryInformation).toHaveBeenCalledWith(101, {
      message: 'Harvested on the 3rd; 500 kg in one lot.',
      expected_version: 2,
    });
    expect(
      await screen.findByText('Information submitted. The enquiry is back under industry review.'),
    ).toBeInTheDocument();

    mocks.getEnquiryHistory.mockResolvedValue({
      enquiry_id: 101,
      total: 2,
      items: [
        historyEvent(),
        historyEvent({
          id: 2,
          action: 'reviewed',
          from_status: 'submitted',
          to_status: 'under_review',
          actor_role: 'buyer',
          message: null,
        }),
      ],
    });
    await userEvent.click(screen.getByRole('button', { name: 'View history' }));
    expect(await screen.findByText('Enquiry submitted')).toBeInTheDocument();
    expect(screen.getByText('Review started')).toBeInTheDocument();
  });

  it('requires confirmation before an industry accepts and never claims it is a purchase', async () => {
    mocks.role.value = 'buyer';
    mocks.listIncomingEnquiries.mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 100,
      items: [baseEnquiry()],
      status_counts: { submitted: 1 },
    });
    mocks.acceptEnquiry.mockResolvedValue(
      baseEnquiry({
        status: 'accepted',
        is_terminal: true,
        accepted_at: '2026-12-10T11:00:00',
        version: 2,
      }),
    );

    renderPage();
    await userEvent.click(await screen.findByRole('tab', { name: 'Incoming enquiries' }));
    expect(await screen.findByText('Stage 6.5 Farmer · ANVF-2026-0001')).toBeInTheDocument();
    expect(screen.getAllByText('Submitted').length).toBeGreaterThan(0);

    await userEvent.click(screen.getByRole('button', { name: 'Accept' }));
    await userEvent.click(screen.getByRole('button', { name: 'Accept enquiry' }));
    expect(
      await screen.findByText('Confirm that you understand this action before continuing.'),
    ).toBeInTheDocument();
    expect(mocks.acceptEnquiry).not.toHaveBeenCalled();

    await userEvent.click(
      screen.getByRole('checkbox', {
        name: /I understand that acceptance records interest only/i,
      }),
    );
    await userEvent.type(
      screen.getByPlaceholderText('Write a message about this enquiry.'),
      'We would like to proceed.',
    );
    await userEvent.click(screen.getByRole('button', { name: 'Accept enquiry' }));

    expect(mocks.acceptEnquiry).toHaveBeenCalledWith(101, {
      message: 'We would like to proceed.',
      expected_version: 1,
    });
    expect(
      await screen.findByText(/Enquiry accepted. This records buyer interest only/),
    ).toBeInTheDocument();
    expect(screen.getByText(ENQUIRY_DISCLAIMER)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Accept' })).not.toBeInTheDocument();
  });

  it('requires a reason and confirmation before rejecting', async () => {
    mocks.role.value = 'buyer';
    mocks.listIncomingEnquiries.mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 100,
      items: [baseEnquiry()],
      status_counts: { submitted: 1 },
    });
    mocks.rejectEnquiry.mockResolvedValue(
      baseEnquiry({
        status: 'rejected',
        is_terminal: true,
        last_response: 'No capacity this month.',
        rejected_at: '2026-12-10T11:00:00',
        version: 2,
      }),
    );

    renderPage();
    await userEvent.click(await screen.findByRole('tab', { name: 'Incoming enquiries' }));
    await screen.findByText('Stage 6.5 Farmer · ANVF-2026-0001');

    await userEvent.click(screen.getByRole('button', { name: 'Reject' }));
    await userEvent.click(screen.getByRole('button', { name: 'Reject enquiry' }));
    expect(
      await screen.findByText('A reason is required to reject an enquiry.'),
    ).toBeInTheDocument();
    expect(mocks.rejectEnquiry).not.toHaveBeenCalled();

    await userEvent.type(
      screen.getByPlaceholderText('Explain why this enquiry cannot proceed.'),
      'No capacity this month.',
    );
    await userEvent.click(
      screen.getByRole('checkbox', {
        name: /I understand that rejection is final/i,
      }),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Reject enquiry' }));

    expect(mocks.rejectEnquiry).toHaveBeenCalledWith(101, {
      reason: 'No capacity this month.',
      expected_version: 1,
    });
    expect(
      await screen.findByText('Enquiry rejected. The reason was added to the history.'),
    ).toBeInTheDocument();
    expect(screen.getByText(/This enquiry is closed/)).toBeInTheDocument();
  });

  it('requires confirmation before a farmer withdraws an enquiry', async () => {
    mocks.listMyEnquiries.mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 100,
      items: [baseEnquiry()],
      status_counts: { submitted: 1 },
    });
    mocks.withdrawEnquiry.mockResolvedValue(
      baseEnquiry({
        status: 'withdrawn',
        is_terminal: true,
        withdrawn_at: '2026-12-10T11:00:00',
        version: 2,
      }),
    );

    renderPage();
    await userEvent.click(await screen.findByRole('tab', { name: 'My enquiries' }));
    await screen.findByText('ENQ-20261210-AAAA1111');

    await userEvent.click(screen.getByRole('button', { name: 'Withdraw' }));
    await userEvent.click(screen.getByRole('button', { name: 'Withdraw enquiry' }));
    expect(
      await screen.findByText('Confirm that you understand this action before continuing.'),
    ).toBeInTheDocument();
    expect(mocks.withdrawEnquiry).not.toHaveBeenCalled();

    await userEvent.click(
      screen.getByRole('checkbox', {
        name: /I understand that withdrawal is final/i,
      }),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Withdraw enquiry' }));

    expect(mocks.withdrawEnquiry).toHaveBeenCalledWith(101, {
      message: null,
      expected_version: 1,
    });
    expect(
      await screen.findByText('Enquiry withdrawn. The history was preserved.'),
    ).toBeInTheDocument();
    expect(screen.getByText(/The farmer withdrew this enquiry/)).toBeInTheDocument();
  });

  it('keeps the administrator view read-only', async () => {
    mocks.role.value = 'admin';
    mocks.listIncomingEnquiries.mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 100,
      items: [baseEnquiry()],
      status_counts: { submitted: 1 },
    });

    renderPage();
    await userEvent.click(await screen.findByRole('tab', { name: 'All enquiries' }));
    expect(await screen.findByText('ENQ-20261210-AAAA1111')).toBeInTheDocument();
    expect(screen.getByText(/Administrators can read every enquiry/)).toBeInTheDocument();

    for (const label of ['Start review', 'Respond', 'Request information', 'Accept', 'Reject', 'Withdraw']) {
      expect(screen.queryByRole('button', { name: label })).not.toBeInTheDocument();
    }
    expect(screen.getByRole('button', { name: 'View history' })).toBeInTheDocument();
  });
});

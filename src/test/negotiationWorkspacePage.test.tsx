import '@testing-library/jest-dom/vitest';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { NegotiationWorkspacePage } from '../pages/NegotiationWorkspacePage';
import type { Enquiry } from '../lib/enquiries';
import type {
  Agreement,
  AgreementEvent,
  Negotiation,
  NegotiationEvent,
  NegotiationProposal,
} from '../lib/negotiations';

const mocks = vi.hoisted(() => ({
  role: { value: 'farmer' as 'farmer' | 'buyer' | 'admin' },
  listMyNegotiations: vi.fn(),
  listIncomingNegotiations: vi.fn(),
  getNegotiationHistory: vi.fn(),
  createNegotiation: vi.fn(),
  submitProposal: vi.fn(),
  acceptProposal: vi.fn(),
  rejectProposal: vi.fn(),
  withdrawProposal: vi.fn(),
  cancelNegotiation: vi.fn(),
  rejectNegotiation: vi.fn(),
  listMyAgreements: vi.fn(),
  listIncomingAgreements: vi.fn(),
  getAgreement: vi.fn(),
  getAgreementHistory: vi.fn(),
  createAgreement: vi.fn(),
  updateAgreementStatus: vi.fn(),
  listMyEnquiries: vi.fn(),
  listIncomingEnquiries: vi.fn(),
}));

vi.mock('../lib/auth', () => ({
  useAuth: () => ({ user: { role: mocks.role.value } }),
}));

vi.mock('../services/negotiationsApi', () => ({
  listMyNegotiations: mocks.listMyNegotiations,
  listIncomingNegotiations: mocks.listIncomingNegotiations,
  getNegotiationHistory: mocks.getNegotiationHistory,
  createNegotiation: mocks.createNegotiation,
  submitProposal: mocks.submitProposal,
  acceptProposal: mocks.acceptProposal,
  rejectProposal: mocks.rejectProposal,
  withdrawProposal: mocks.withdrawProposal,
  cancelNegotiation: mocks.cancelNegotiation,
  rejectNegotiation: mocks.rejectNegotiation,
  listMyAgreements: mocks.listMyAgreements,
  listIncomingAgreements: mocks.listIncomingAgreements,
  getAgreement: mocks.getAgreement,
  getAgreementHistory: mocks.getAgreementHistory,
  createAgreement: mocks.createAgreement,
  updateAgreementStatus: mocks.updateAgreementStatus,
}));

vi.mock('../services/enquiriesApi', () => ({
  listMyEnquiries: mocks.listMyEnquiries,
  listIncomingEnquiries: mocks.listIncomingEnquiries,
}));

const proposal = (
  overrides: Partial<NegotiationProposal> = {},
): NegotiationProposal => ({
  id: 11,
  proposal_code: 'PROP-20261211-ABCD1234',
  negotiation_id: 1,
  parent_proposal_id: null,
  actor_user_id: 2,
  actor_role: 'farmer',
  quantity: 500,
  unit: 'kg',
  quantity_kg: 500,
  price_per_unit: 25,
  price_per_kg: 25,
  currency: 'INR',
  total_value: 12500,
  collection_or_delivery_date: '2099-12-20',
  location: 'Kolar collection point',
  terms: 'Farmer-gate loading.',
  status: 'pending',
  status_changed_at: null,
  created_at: '2026-12-11T09:00:00',
  ...overrides,
});

const negotiation = (
  overrides: Partial<Negotiation> = {},
): Negotiation => ({
  id: 1,
  negotiation_code: 'NEG-20261211-ABCD1234',
  status: 'proposal_submitted',
  is_terminal: false,
  awaiting_party: 'industry',
  version: 3,
  enquiry_id: 3,
  enquiry_code: 'ENQ-20261211-ABCD1234',
  farmer_id: 1,
  farmer_name: 'Farmer One',
  farmer_code: 'FMR-001',
  listing_id: 4,
  listing_code: 'PL-20261211-ABCD1234',
  listing_title: 'Tomato lot',
  industry_id: 5,
  industry_name: 'Puree Works',
  buyer_id: 6,
  buyer_organization: 'Puree Org',
  requirement_id: 7,
  requirement_title: 'Tomato requirement',
  crop_id: 'crop_tomato',
  initiation_note: 'Let us discuss terms.',
  expires_at: null,
  agreed_at: null,
  rejected_at: null,
  expired_at: null,
  cancelled_at: null,
  cancelled_by_role: null,
  cancellation_reason: null,
  proposal_count: 1,
  proposals: [proposal()],
  latest_proposal: proposal(),
  agreement_id: null,
  agreement_code: null,
  created_at: '2026-12-11T09:00:00',
  updated_at: '2026-12-11T09:05:00',
  disclaimer: 'No payment or delivery is confirmed.',
  ...overrides,
});

const agreement = (overrides: Partial<Agreement> = {}): Agreement => ({
  id: 9,
  agreement_code: 'AGR-20261211-ABCD1234',
  status: 'confirmed',
  is_terminal: false,
  version: 2,
  negotiation_id: 1,
  negotiation_code: 'NEG-20261211-ABCD1234',
  accepted_proposal_id: 11,
  proposal_code: 'PROP-20261211-ABCD1234',
  enquiry_id: 3,
  enquiry_code: 'ENQ-20261211-ABCD1234',
  farmer_id: 1,
  farmer_name: 'Farmer One',
  farmer_code: 'FMR-001',
  listing_id: 4,
  listing_code: 'PL-20261211-ABCD1234',
  industry_id: 5,
  industry_name: 'Puree Works',
  buyer_id: 6,
  buyer_organization: 'Puree Org',
  requirement_id: 7,
  crop_id: 'crop_tomato',
  quantity: 500,
  unit: 'kg',
  quantity_kg: 500,
  price_per_unit: 28,
  price_per_kg: 28,
  currency: 'INR',
  total_value: 14000,
  collection_or_delivery_date: '2099-12-20',
  location: 'Kolar',
  terms: 'Recorded terms.',
  confirmed_at: '2026-12-11T10:05:00',
  in_progress_at: null,
  completed_at: null,
  cancelled_at: null,
  disputed_at: null,
  cancelled_by_role: null,
  cancellation_reason: null,
  dispute_reason: null,
  created_at: '2026-12-11T10:00:00',
  updated_at: '2026-12-11T10:05:00',
  disclaimer: 'Not proof of payment or delivery.',
  ...overrides,
});

const negotiationHistory: NegotiationEvent[] = [
  {
    id: 1,
    negotiation_id: 1,
    proposal_id: null,
    action: 'negotiation_initiated',
    from_status: null,
    to_status: 'initiated',
    actor_user_id: 2,
    actor_role: 'farmer',
    reason: null,
    message: 'Let us discuss terms.',
    created_at: '2026-12-11T09:00:00',
  },
  {
    id: 2,
    negotiation_id: 1,
    proposal_id: 11,
    action: 'proposal_submitted',
    from_status: 'initiated',
    to_status: 'proposal_submitted',
    actor_user_id: 2,
    actor_role: 'farmer',
    reason: null,
    message: 'Farmer-gate loading.',
    created_at: '2026-12-11T09:05:00',
  },
];

const agreementHistory: AgreementEvent[] = [
  {
    id: 1,
    agreement_id: 9,
    action: 'agreement_created',
    from_status: null,
    to_status: 'draft',
    actor_user_id: 2,
    actor_role: 'farmer',
    reason: null,
    message: 'Recorded from the agreed negotiation.',
    created_at: '2026-12-11T10:00:00',
  },
];

const acceptedEnquiry: Enquiry = {
  id: 3,
  enquiry_code: 'ENQ-20261211-ABCD1234',
  status: 'accepted',
  is_terminal: true,
  awaits_farmer_response: false,
  message: 'Interested in this requirement.',
  last_response: 'Interested; let us negotiate.',
  last_farmer_message: null,
  version: 2,
  farmer_id: 1,
  farmer_name: 'Farmer One',
  farmer_code: 'FMR-001',
  listing_id: 4,
  listing_code: 'PL-20261211-ABCD1234',
  industry_id: 5,
  industry_name: 'Puree Works',
  industry_category: 'food_processing',
  buyer_id: 6,
  requirement_id: 7,
  crop_id: 'crop_tomato',
  quantity_kg: 500,
  listing: {
    listing_id: 4,
    listing_code: 'PL-20261211-ABCD1234',
    title: 'Tomato lot',
    crop_id: 'crop_tomato',
    variety: 'Hybrid',
    grade: 'A',
    quantity_kg: 500,
    unit: 'kg',
    available_from: null,
    available_until: null,
    state: 'Karnataka',
    district: 'Kolar',
    village: null,
    collection_location: 'Kolar mandi',
    asking_price_per_kg: 25,
    price_unit: 'INR_per_kg',
    status: 'active',
  },
  requirement: {
    requirement_id: 7,
    industry_id: 5,
    title: 'Tomato requirement',
    crop_id: 'crop_tomato',
    variety: 'Hybrid',
    required_grades: 'A,B',
    min_quantity_kg: 100,
    max_quantity_kg: 5000,
    offered_price_per_kg: 30,
    price_unit: 'INR_per_kg',
    price_type: 'indicative',
    valid_from: null,
    valid_to: null,
    status: 'published',
  },
  submitted_at: '2026-12-10T09:00:00',
  review_started_at: null,
  information_requested_at: null,
  accepted_at: '2026-12-10T10:00:00',
  rejected_at: null,
  withdrawn_at: null,
  created_at: '2026-12-10T09:00:00',
  updated_at: '2026-12-10T10:00:00',
  disclaimer: 'Interest only.',
};

function renderPage(initialEntry = '/') {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <NegotiationWorkspacePage />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  mocks.role.value = 'farmer';
  mocks.listMyNegotiations.mockResolvedValue({
    total: 1,
    page: 1,
    page_size: 100,
    items: [negotiation()],
    status_counts: {
      initiated: 0,
      negotiating: 0,
      proposal_submitted: 1,
      counter_proposed: 0,
      agreed: 0,
      rejected: 0,
      cancelled: 0,
      expired: 0,
    },
  });
  mocks.listIncomingNegotiations.mockResolvedValue({
    total: 0,
    page: 1,
    page_size: 100,
    items: [],
    status_counts: {},
  });
  mocks.listMyAgreements.mockResolvedValue({
    total: 1,
    page: 1,
    page_size: 100,
    items: [agreement()],
    status_counts: {
      draft: 0,
      confirmed: 1,
      in_progress: 0,
      completed: 0,
      cancelled: 0,
      disputed: 0,
    },
  });
  mocks.listIncomingAgreements.mockResolvedValue({
    total: 0,
    page: 1,
    page_size: 100,
    items: [],
    status_counts: {},
  });
  mocks.getNegotiationHistory.mockResolvedValue({
    negotiation_id: 1,
    total: negotiationHistory.length,
    items: negotiationHistory,
  });
  mocks.getAgreementHistory.mockResolvedValue({
    agreement_id: 9,
    total: agreementHistory.length,
    items: agreementHistory,
  });
  mocks.listMyEnquiries.mockResolvedValue({
    total: 1,
    page: 1,
    page_size: 100,
    items: [acceptedEnquiry],
    status_counts: { accepted: 1 },
  });
  mocks.listIncomingEnquiries.mockResolvedValue({
    total: 1,
    page: 1,
    page_size: 100,
    items: [acceptedEnquiry],
    status_counts: { accepted: 1 },
  });
});

describe('NegotiationWorkspacePage', () => {
  it('shows the tracking dashboard and negotiation history entry point', async () => {
    renderPage();

    expect(
      await screen.findByRole('heading', { name: /Negotiations & agreements/i }),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole('button', {
        name: 'Open negotiation NEG-20261211-ABCD1234',
      }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Active negotiations/i)).toBeInTheDocument();
    expect(screen.getByText(/Pending proposals/i)).toBeInTheDocument();
    expect(
      screen.getByText(/A negotiation records proposals and counterproposals/i),
    ).toBeInTheDocument();
    expect(mocks.listMyNegotiations).toHaveBeenCalled();
    expect(mocks.listMyAgreements).toHaveBeenCalled();
  });

  it('requires explicit confirmation and sends an optimistic version when accepting', async () => {
    const buyerProposal = proposal({ actor_user_id: 6, actor_role: 'buyer' });
    mocks.listMyNegotiations.mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 100,
      items: [
        negotiation({
          awaiting_party: 'farmer',
          proposals: [buyerProposal],
          latest_proposal: buyerProposal,
        }),
      ],
      status_counts: { proposal_submitted: 1 },
    });
    mocks.acceptProposal.mockResolvedValue(
      negotiation({
        status: 'agreed',
        is_terminal: true,
        awaiting_party: null,
        version: 4,
        agreed_at: '2026-12-11T09:10:00',
        proposals: [proposal({ status: 'accepted' })],
        latest_proposal: proposal({ status: 'accepted' }),
      }),
    );
    const user = userEvent.setup();
    renderPage();

    await screen.findByRole('button', {
      name: 'Open negotiation NEG-20261211-ABCD1234',
    });
    await user.click(
      screen.getByRole('button', { name: 'Open negotiation NEG-20261211-ABCD1234' }),
    );
    expect(await screen.findByText('Negotiation NEG-20261211-ABCD1234')).toBeInTheDocument();
    expect(mocks.getNegotiationHistory).toHaveBeenCalledWith(1);
    expect(await screen.findByText(/Negotiation started/i)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Accept proposal' }));
    await user.click(screen.getByRole('button', { name: 'Confirm acceptance' }));
    expect(
      await screen.findByText(/explicitly accept the recorded terms/i),
    ).toBeInTheDocument();
    expect(mocks.acceptProposal).not.toHaveBeenCalled();

    await user.click(
      screen.getByRole('checkbox', {
        name: /I explicitly accept the recorded quantity, price, date, location and terms/i,
      }),
    );
    await user.click(screen.getByRole('button', { name: 'Confirm acceptance' }));

    await waitFor(() =>
      expect(mocks.acceptProposal).toHaveBeenCalledWith(1, 11, {
        message: null,
        expected_version: 3,
      }),
    );
    expect(
      await screen.findByText(/Proposal accepted\. Create an agreement explicitly/i),
    ).toBeInTheDocument();
  });

  it('starts a negotiation from an accepted enquiry and validates the opening proposal', async () => {
    mocks.createNegotiation.mockResolvedValue(negotiation());
    const user = userEvent.setup();
    renderPage();

    await screen.findByRole('button', {
      name: 'Open negotiation NEG-20261211-ABCD1234',
    });
    await user.click(screen.getByRole('button', { name: 'Start negotiation' }));
    expect(await screen.findByText('Start a negotiation')).toBeInTheDocument();
    expect(mocks.listMyEnquiries).toHaveBeenCalledWith({
      status: 'accepted',
      page_size: 100,
    });

    await user.selectOptions(
      await screen.findByLabelText(/Accepted enquiry/i),
      '3',
    );
    const price = screen.getByLabelText(/Price per unit \(INR\)/i);
    expect(price).toHaveValue(30);
    await user.clear(price);
    await user.click(screen.getByRole('button', { name: 'Open negotiation thread' }));
    expect(await screen.findByText('Enter a price per unit.')).toBeInTheDocument();
    expect(mocks.createNegotiation).not.toHaveBeenCalled();

    await user.type(price, '32');
    await user.click(screen.getByRole('button', { name: 'Open negotiation thread' }));

    await waitFor(() =>
      expect(mocks.createNegotiation).toHaveBeenCalledWith({
        enquiry_id: 3,
        message: null,
        expires_at: null,
        initial_proposal: {
          quantity: 500,
          unit: 'kg',
          price_per_unit: 32,
          currency: 'INR',
          collection_or_delivery_date: null,
          location: 'Kolar mandi',
          terms: null,
          parent_proposal_id: null,
        },
      }),
    );
    expect(await screen.findByText(/Negotiation NEG-20261211-ABCD1234 is ready/i)).toBeInTheDocument();
  });

  it('opens the agreements tab from a notification deep link', async () => {
    renderPage('/negotiations?tab=agreements');

    await screen.findByText('AGR-20261211-ABCD1234');
    expect(document.getElementById('panel-agreements')).toBeInTheDocument();
  });

  it('requires a reason before disputing an agreement and sends the lifecycle update', async () => {
    const disputed = agreement({
      status: 'disputed',
      is_terminal: false,
      version: 3,
      disputed_at: '2026-12-11T11:00:00',
      dispute_reason: 'Recorded quantity differs from the collection note.',
    });
    mocks.updateAgreementStatus.mockResolvedValue(disputed);
    const user = userEvent.setup();
    renderPage();

    await screen.findByRole('button', {
      name: 'Open negotiation NEG-20261211-ABCD1234',
    });
    await user.click(screen.getByRole('tab', { name: /Agreements/i }));
    expect(await screen.findByText('AGR-20261211-ABCD1234')).toBeInTheDocument();
    await user.click(
      screen.getByRole('button', { name: 'Open agreement AGR-20261211-ABCD1234' }),
    );
    expect(await screen.findByText('Agreement AGR-20261211-ABCD1234')).toBeInTheDocument();
    expect(mocks.getAgreementHistory).toHaveBeenCalledWith(9);

    await user.click(screen.getByRole('button', { name: 'Mark disputed' }));
    await user.click(screen.getByRole('button', { name: 'Update agreement' }));
    expect(
      await screen.findByText(/A reason is required for this status/i),
    ).toBeInTheDocument();
    expect(mocks.updateAgreementStatus).not.toHaveBeenCalled();

    await user.type(
      screen.getByLabelText(/Reason \(required\)/i),
      'Recorded quantity differs from the collection note.',
    );
    await user.click(
      screen.getByRole('checkbox', {
        name: /I confirm this recorded status change is understood by both parties/i,
      }),
    );
    await user.click(screen.getByRole('button', { name: 'Update agreement' }));

    await waitFor(() =>
      expect(mocks.updateAgreementStatus).toHaveBeenCalledWith(9, {
        status: 'disputed',
        reason: 'Recorded quantity differs from the collection note.',
        message: null,
        expected_version: 2,
      }),
    );
    expect(await screen.findByText(/Agreement marked disputed/i)).toBeInTheDocument();
  });

  it('keeps administrators read-only and loads every incoming negotiation', async () => {
    mocks.role.value = 'admin';
    mocks.listIncomingNegotiations.mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 100,
      items: [negotiation()],
      status_counts: { proposal_submitted: 1 },
    });
    const user = userEvent.setup();
    renderPage();

    await screen.findByRole('button', {
      name: 'Open negotiation NEG-20261211-ABCD1234',
    });
    expect(mocks.listIncomingNegotiations).toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: 'Start negotiation' })).not.toBeInTheDocument();

    await user.click(
      screen.getByRole('button', { name: 'Open negotiation NEG-20261211-ABCD1234' }),
    );
    expect(await screen.findByText('Negotiation NEG-20261211-ABCD1234')).toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: 'Accept proposal' }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: 'Cancel negotiation' }),
    ).not.toBeInTheDocument();
  });
});

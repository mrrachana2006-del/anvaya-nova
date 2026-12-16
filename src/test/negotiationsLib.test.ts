import { describe, expect, it } from 'vitest';
import {
  actorLabel,
  agreementReasonRequired,
  agreementStatusLabel,
  agreementStatusTone,
  canCancelNegotiation,
  canCreateAgreement,
  canRespondToProposal,
  canSubmitNewProposal,
  canUpdateAgreement,
  canWithdrawProposal,
  formatDate,
  formatDateTime,
  formatInr,
  formatQuantity,
  isNegotiationActive,
  negotiationEventLabel,
  negotiationStatusHint,
  negotiationStatusLabel,
  negotiationStatusTone,
  nextAgreementStatuses,
  proposalStatusLabel,
  proposalStatusTone,
  validateProposalForm,
} from '../lib/negotiations';
import type { Agreement, Negotiation, NegotiationProposal } from '../lib/negotiations';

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
  collection_or_delivery_date: '2026-12-20',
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
  version: 2,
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
  initiation_note: null,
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
  status: 'draft',
  is_terminal: false,
  version: 1,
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
  collection_or_delivery_date: '2026-12-20',
  location: 'Kolar',
  terms: 'Recorded terms.',
  confirmed_at: null,
  in_progress_at: null,
  completed_at: null,
  cancelled_at: null,
  disputed_at: null,
  cancelled_by_role: null,
  cancellation_reason: null,
  dispute_reason: null,
  created_at: '2026-12-11T10:00:00',
  updated_at: '2026-12-11T10:00:00',
  disclaimer: 'Not proof of payment or delivery.',
  ...overrides,
});

describe('negotiation presentation rules', () => {
  it('labels statuses honestly and maps tones', () => {
    expect(negotiationStatusLabel('agreed')).toContain('agreement not created');
    expect(negotiationStatusLabel('counter_proposed')).toBe('Counterproposal');
    expect(negotiationStatusLabel(null)).toBe('Unknown');
    expect(proposalStatusLabel('pending')).toBe('Awaiting response');
    expect(agreementStatusLabel('in_progress')).toBe('In progress');
    expect(negotiationStatusTone('agreed')).toBe('success');
    expect(negotiationStatusTone('cancelled')).toBe('danger');
    expect(proposalStatusTone('pending')).toBe('warning');
    expect(agreementStatusTone('completed')).toBe('success');
    expect(agreementStatusTone('disputed')).toBe('danger');
  });

  it('explains what each negotiation state does and does not mean', () => {
    expect(negotiationStatusHint('agreed')).toMatch(/create an agreement explicitly/i);
    expect(negotiationStatusHint('expired')).toMatch(/expiry date/i);
    expect(negotiationStatusHint('cancelled')).toMatch(/reason is preserved/i);
    expect(negotiationEventLabel('proposal_accepted')).toMatch(/terms agreed/i);
  });

  it('treats only non-terminal open statuses as active', () => {
    expect(isNegotiationActive(negotiation())).toBe(true);
    expect(isNegotiationActive(negotiation({ status: 'agreed', is_terminal: true }))).toBe(false);
    expect(isNegotiationActive(negotiation({ status: 'expired', is_terminal: true }))).toBe(false);
  });

  it('lets only the other party respond to a pending proposal', () => {
    const current = negotiation();
    expect(canRespondToProposal(current, 'buyer')).toBe(true);
    expect(canRespondToProposal(current, 'farmer')).toBe(false);
    expect(canRespondToProposal(current, 'admin')).toBe(false);
    expect(canRespondToProposal(current, null)).toBe(false);
    expect(
      canRespondToProposal(
        negotiation({
          latest_proposal: proposal({ status: 'accepted' }),
        }),
        'buyer',
      ),
    ).toBe(false);
  });

  it('lets only the proposer withdraw a pending proposal', () => {
    const current = negotiation();
    expect(canWithdrawProposal(current, 'farmer')).toBe(true);
    expect(canWithdrawProposal(current, 'buyer')).toBe(false);
    expect(
      canWithdrawProposal(
        negotiation({ latest_proposal: proposal({ status: 'countered' }) }),
        'farmer',
      ),
    ).toBe(false);
  });

  it('allows a new proposal only when nothing is pending', () => {
    expect(canSubmitNewProposal(negotiation({ latest_proposal: null }), 'farmer')).toBe(true);
    expect(
      canSubmitNewProposal(
        negotiation({ latest_proposal: proposal({ status: 'withdrawn' }) }),
        'buyer',
      ),
    ).toBe(true);
    expect(canSubmitNewProposal(negotiation(), 'farmer')).toBe(false);
  });

  it('requires an agreed negotiation without an agreement before recording one', () => {
    expect(
      canCreateAgreement(
        negotiation({ status: 'agreed', is_terminal: true, agreement_id: null }),
        'farmer',
      ),
    ).toBe(true);
    expect(
      canCreateAgreement(negotiation({ status: 'agreed', agreement_id: 9 }), 'farmer'),
    ).toBe(false);
    expect(canCreateAgreement(negotiation(), 'farmer')).toBe(false);
    expect(canCreateAgreement(negotiation({ status: 'agreed' }), 'admin')).toBe(false);
  });

  it('allows only authorised parties to progress a non-terminal agreement', () => {
    expect(canUpdateAgreement(agreement(), 'farmer')).toBe(true);
    expect(canUpdateAgreement(agreement(), 'buyer')).toBe(true);
    expect(canUpdateAgreement(agreement(), 'admin')).toBe(false);
    expect(
      canUpdateAgreement(agreement({ status: 'completed', is_terminal: true }), 'farmer'),
    ).toBe(false);
  });

  it('follows the explicit agreement transition map', () => {
    expect(nextAgreementStatuses('draft')).toEqual(['confirmed', 'cancelled']);
    expect(nextAgreementStatuses('confirmed')).toEqual([
      'in_progress',
      'cancelled',
      'disputed',
    ]);
    expect(nextAgreementStatuses('disputed')).toEqual([
      'confirmed',
      'in_progress',
      'completed',
      'cancelled',
    ]);
    expect(nextAgreementStatuses('completed')).toEqual([]);
    expect(nextAgreementStatuses('cancelled')).toEqual([]);
    expect(nextAgreementStatuses(null)).toEqual([]);
    expect(agreementReasonRequired('cancelled')).toBe(true);
    expect(agreementReasonRequired('disputed')).toBe(true);
    expect(agreementReasonRequired('completed')).toBe(false);
  });

  it('cancels only a live negotiation for a participating party', () => {
    expect(canCancelNegotiation(negotiation(), 'farmer')).toBe(true);
    expect(canCancelNegotiation(negotiation(), 'admin')).toBe(false);
    expect(
      canCancelNegotiation(negotiation({ status: 'agreed', is_terminal: true }), 'buyer'),
    ).toBe(false);
  });

  it('formats quantities, money, dates and actors without inventing values', () => {
    expect(formatInr(14000)).toMatch(/₹14,000/);
    expect(formatInr(null)).toBe('—');
    expect(formatQuantity(2, 'quintal')).toBe('2 quintal');
    expect(formatDate('2026-12-20')).toContain('2026');
    expect(formatDateTime(null)).toBe('—');
    expect(actorLabel('buyer')).toBe('Industry');
    expect(actorLabel('system')).toBe('System');
    expect(actorLabel('nobody')).toBe('Participant');
  });
});

describe('proposal form validation', () => {
  const values = {
    quantity: '500',
    unit: 'kg',
    price_per_unit: '25',
    collection_or_delivery_date: '2026-12-20',
    location: 'Kolar',
    terms: 'Farmer-gate loading.',
  };
  const options = { today: new Date('2026-12-11T00:00:00') };

  it('normalises units and builds an INR payload', () => {
    const result = validateProposalForm(
      { ...values, unit: 'ton' },
      { ...options, parentProposalId: 11 },
    );
    expect(result.errors).toEqual({});
    expect(result.payload).toMatchObject({
      quantity: 500,
      unit: 'tonne',
      price_per_unit: 25,
      currency: 'INR',
      location: 'Kolar',
      parent_proposal_id: 11,
    });
  });

  it('rejects missing, non-positive and over-precise values', () => {
    expect(validateProposalForm({ ...values, quantity: '' }, options).errors.quantity).toMatch(
      /enter a quantity/i,
    );
    expect(validateProposalForm({ ...values, quantity: '0' }, options).errors.quantity).toMatch(
      /greater than zero/i,
    );
    expect(
      validateProposalForm({ ...values, quantity: '1.2345' }, options).errors.quantity,
    ).toMatch(/three decimal places/i);
    expect(validateProposalForm({ ...values, unit: 'litre' }, options).errors.unit).toMatch(
      /kg, quintal or tonne/i,
    );
    expect(
      validateProposalForm({ ...values, price_per_unit: '25.999' }, options).errors
        .price_per_unit,
    ).toMatch(/two decimal places/i);
    expect(
      validateProposalForm({ ...values, price_per_unit: '0' }, options).errors.price_per_unit,
    ).toMatch(/greater than zero/i);
  });

  it('rejects a collection date in the past and invalid dates', () => {
    expect(
      validateProposalForm(
        { ...values, collection_or_delivery_date: '2026-12-10' },
        options,
      ).errors.collection_or_delivery_date,
    ).toMatch(/cannot be in the past/i);
    expect(
      validateProposalForm(
        { ...values, collection_or_delivery_date: '20/12/2026' },
        options,
      ).errors.collection_or_delivery_date,
    ).toMatch(/valid date/i);
  });
});

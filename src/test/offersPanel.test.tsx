import '@testing-library/jest-dom/vitest';
import React from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { OffersPanel } from '../components/procurement/OffersPanel';
import * as api from '../services/api';

vi.mock('../services/api', () => ({
  getMyOffers: vi.fn(),
  getIncomingOffers: vi.fn(),
  createOffer: vi.fn(),
  withdrawOffer: vi.fn(),
  acceptMyOffer: vi.fn(),
  declineMyOffer: vi.fn(),
  counterMyOffer: vi.fn(),
  acceptIncomingOffer: vi.fn(),
  declineIncomingOffer: vi.fn(),
  counterIncomingOffer: vi.fn(),
  getMyOfferHistory: vi.fn(),
  getIncomingOfferHistory: vi.fn(),
  getMyContracts: vi.fn(),
  getIncomingContracts: vi.fn(),
  generateContractFromOffer: vi.fn(),
  generateContractFromIncomingOffer: vi.fn(),
}));

const request = {
  id: 4,
  request_code: 'PR-20261117-A63B3500',
  farmer_id: 1,
  listing_id: 1,
  crop_id: 'crop_tomato',
  quantity_kg: 2,
  required_grade: 'A',
  target_price_per_kg: 25,
  delivery_location: 'Kolar hub',
  delivery_date: '2026-11-27',
  status: 'pending',
  decline_reason: null,
  buyer_organization: '[DEMO] Sample Processing Pvt Ltd',
  created_at: '2026-11-17T10:00:00',
  updated_at: '2026-11-17T10:00:00',
};

const listing = {
  id: 1,
  listing_code: 'PL-1',
  farmer_id: 1,
  crop_id: 'crop_tomato',
  variety: null,
  quantity_kg: 5,
  quantity: 5,
  unit: 'kg',
  grade: 'A',
  freshness_score: null,
  freshness_label: null,
  harvest_date: null,
  state: 'Karnataka',
  district: 'Kolar',
  asking_price_per_kg: 25,
  status: 'active',
  notes: null,
  quality_analysis_id: null,
  created_at: '2026-11-17T10:00:00',
  updated_at: '2026-11-17T10:00:00',
};

const buyerOffer = {
  id: 11,
  offer_code: 'OF-20261117-B6C2850E',
  request_id: 4,
  request_code: request.request_code,
  listing_id: 1,
  crop_id: 'crop_tomato',
  request_quantity_kg: 2,
  offered_price_per_kg: 26,
  quantity_kg: 2,
  delivery_terms: 'Ex-farm',
  pickup_arranged: true,
  message: 'Opening offer.',
  response_note: null,
  parent_offer_id: null,
  actor_user_id: 3,
  actor_role: 'buyer',
  status: 'countered',
  buyer_organization: request.buyer_organization,
  created_at: '2026-11-17T10:00:00',
  updated_at: '2026-11-17T10:00:00',
};

const farmerCounter = {
  ...buyerOffer,
  id: 12,
  offer_code: 'OF-20261117-1E408775',
  offered_price_per_kg: 29,
  actor_user_id: 2,
  actor_role: 'farmer',
  status: 'pending',
  parent_offer_id: 11,
  message: '29/kg is my best price.',
};

const crops = [{ crop_id: 'crop_tomato', common_name: 'Tomato' }] as unknown as api.CropSummary[];

const renderPanel = (role: 'buyer' | 'farmer') =>
  render(<OffersPanel role={role} requests={[request as any]} listings={[listing as any]} crops={crops} />);

describe('OffersPanel (Phase 3.2.2.2)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.getMyOffers).mockResolvedValue({ total: 0, page: 1, page_size: 20, items: [] });
    vi.mocked(api.getIncomingOffers).mockResolvedValue({ total: 0, page: 1, page_size: 20, items: [] });
    vi.mocked(api.getMyContracts).mockResolvedValue({ total: 0, page: 1, page_size: 20, items: [] });
    vi.mocked(api.getIncomingContracts).mockResolvedValue({ total: 0, page: 1, page_size: 20, items: [] });
  });

  it('shows buyer offers, farmer responses and the chronological negotiation history', async () => {
    vi.mocked(api.getMyOffers).mockResolvedValue({
      total: 2,
      page: 1,
      page_size: 20,
      items: [farmerCounter as any, buyerOffer as any],
    });
    vi.mocked(api.getMyOfferHistory).mockResolvedValue({
      request_id: 4,
      offer_id: 12,
      items: [buyerOffer as any, farmerCounter as any],
    });
    const user = userEvent.setup();

    renderPanel('buyer');

    expect(await screen.findByText(/farmer counteroffer/i)).toBeInTheDocument();
    expect(screen.getByText(/₹29\/kg/)).toBeInTheDocument();
    expect(screen.getByText(/your offer/i)).toBeInTheDocument();

    await user.click(screen.getAllByRole('button', { name: /history/i })[0]);

    expect(await screen.findByText('Negotiation history')).toBeInTheDocument();
    expect(api.getMyOfferHistory).toHaveBeenCalledWith(12);
    expect(screen.getByText('Buyer offer')).toBeInTheDocument();
    expect(screen.getAllByText(/farmer counteroffer/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('₹26/kg · 2 kg')).toBeInTheDocument();
  });

  it('lets a buyer accept a farmer counteroffer', async () => {
    vi.mocked(api.getMyOffers).mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 20,
      items: [farmerCounter as any],
    });
    vi.mocked(api.acceptMyOffer).mockResolvedValue({ ...farmerCounter, status: 'accepted' } as any);
    const user = userEvent.setup();

    renderPanel('buyer');
    await user.click(await screen.findByRole('button', { name: /^accept$/i }));

    expect(api.acceptMyOffer).toHaveBeenCalledWith(12);
    expect(await screen.findByText(/accepted at ₹29\/kg/i)).toBeInTheDocument();
  });

  it('lets a farmer counter an incoming buyer offer with validated values', async () => {
    vi.mocked(api.getIncomingOffers).mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 20,
      items: [{ ...buyerOffer, status: 'pending' } as any],
    });
    vi.mocked(api.counterIncomingOffer).mockResolvedValue({
      ...farmerCounter,
      offered_price_per_kg: 31,
    } as any);
    const user = userEvent.setup();

    renderPanel('farmer');
    await user.click(await screen.findByRole('button', { name: /^counter$/i }));

    expect(await screen.findByText('Send a counteroffer')).toBeInTheDocument();
    const price = screen.getByDisplayValue('26');
    await user.clear(price);
    await user.type(price, '31');
    await user.click(screen.getByRole('button', { name: /send counteroffer/i }));

    expect(api.counterIncomingOffer).toHaveBeenCalledWith(
      11,
      expect.objectContaining({ offered_price_per_kg: 31, quantity_kg: 2 }),
    );
  });

  it('lets a buyer create an offer against an eligible request', async () => {
    vi.mocked(api.createOffer).mockResolvedValue({
      ...buyerOffer,
      status: 'pending',
      message: 'Revised offer.',
    } as any);
    const user = userEvent.setup();

    renderPanel('buyer');
    await user.click(await screen.findByRole('button', { name: /make offer/i }));

    expect(await screen.findByText('Make an offer')).toBeInTheDocument();
    const price = screen.getByDisplayValue('25');
    await user.clear(price);
    await user.type(price, '23');
    await user.click(screen.getByRole('button', { name: /send offer/i }));

    expect(api.createOffer).toHaveBeenCalledWith(
      4,
      expect.objectContaining({ offered_price_per_kg: 23, quantity_kg: 2 }),
    );
  });
});

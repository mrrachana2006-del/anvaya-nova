import '@testing-library/jest-dom/vitest';
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { FarmerListingsPage } from '../pages/FarmerListingsPage';
import { api } from '../lib/apiClient';
import {
  getCrops,
  getIncomingProcurementRequests,
  getQualityAnalyses,
} from '../services/api';
import type { ProduceListing } from '../data/types';

vi.mock('../lib/auth', () => ({
  useAuth: () => ({
    farmerProfile: { id: 1, farmer_code: 'F-1', state: 'Karnataka', district: 'Kolar' },
  }),
}));

vi.mock('../lib/apiClient', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/apiClient')>();
  return {
    ...actual,
    api: {
      get: vi.fn(),
      post: vi.fn(),
      patch: vi.fn(),
      del: vi.fn(),
      upload: vi.fn(),
    },
  };
});

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>();
  return {
    ...actual,
    getCrops: vi.fn(),
    getQualityAnalyses: vi.fn(),
    getIncomingProcurementRequests: vi.fn(),
    declineProcurementRequest: vi.fn(),
  };
});

const CROPS = {
  total_crops: 1,
  crops: [
    {
      crop_id: 'crop_tomato',
      common_name: 'Tomato',
      scientific_name: 'Solanum lycopersicum',
      category: 'vegetable',
      provenance_type: 'REAL_DATA',
      verification_status: 'verified',
    },
  ],
};

function makeListing(overrides: Partial<ProduceListing> = {}): ProduceListing {
  return {
    id: 10,
    listing_code: 'PL-TEST-10',
    farmer_id: 1,
    title: 'Tomato lot',
    crop_id: 'crop_tomato',
    variety: 'Roma',
    quantity_kg: 200,
    quantity: 2,
    unit: 'quintal',
    grade: 'A',
    freshness_score: 85,
    freshness_label: 'Fresh',
    harvest_date: '2026-01-01',
    available_from: '2026-01-02',
    available_until: '2026-12-31',
    state: 'Karnataka',
    district: 'Kolar',
    village: 'Vemgal',
    collection_location: 'Farm gate',
    asking_price_per_kg: 28,
    price_original: 2800,
    price_unit: 'INR_per_quintal',
    status: 'draft',
    notes: null,
    quality_analysis_id: null,
    quality: null,
    image_paths: [],
    published_at: null,
    withdrawn_at: null,
    expired_at: null,
    version: 1,
    is_expired: false,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  };
}

function setupBaseMocks(listings: ProduceListing[] = []) {
  vi.mocked(getCrops).mockResolvedValue(CROPS as any);
  vi.mocked(getQualityAnalyses).mockResolvedValue({ total: 0, items: [] } as any);
  vi.mocked(getIncomingProcurementRequests).mockResolvedValue({ total: 0, items: [] } as any);
  vi.mocked(api.get).mockResolvedValue({ total: listings.length, items: listings } as any);
}

function renderPage() {
  return render(<FarmerListingsPage onNavigate={vi.fn()} />);
}

async function openCreateForm() {
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Create listing' }));
  return user;
}

function selectCrop(value = 'crop_tomato') {
  const crop = document.getElementById('listing-crop') as HTMLSelectElement;
  expect(crop).toBeTruthy();
  return crop;
}

describe('FarmerListingsPage Stage 6.3', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    setupBaseMocks();
  });

  it('blocks a non-positive quantity before calling the API', async () => {
    renderPage();
    const user = await openCreateForm();

    const crop = selectCrop();
    await user.selectOptions(crop, 'crop_tomato');
    await user.type(screen.getByPlaceholderText('e.g. 25'), '0');
    await user.click(screen.getByRole('button', { name: 'Save listing' }));

    expect(await screen.findByText('Quantity must be greater than zero.')).toBeInTheDocument();
    expect(api.post).not.toHaveBeenCalled();
  });

  it('sends explicit quantity and price units when publishing', async () => {
    vi.mocked(api.post).mockResolvedValue(makeListing({ status: 'published' }) as any);
    renderPage();
    const user = await openCreateForm();

    await user.selectOptions(selectCrop(), 'crop_tomato');
    await user.type(screen.getByPlaceholderText('e.g. 25'), '2');
    await user.selectOptions(screen.getByLabelText('Unit'), 'quintal');
    await user.type(screen.getByPlaceholderText('e.g. 28'), '2800');
    await user.selectOptions(screen.getByLabelText('Price unit'), 'INR_per_quintal');
    await user.click(screen.getByRole('button', { name: 'Save listing' }));

    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    expect(api.post).toHaveBeenCalledWith(
      '/listings',
      expect.objectContaining({
        crop_id: 'crop_tomato',
        quantity: 2,
        unit: 'quintal',
        price_original: 2800,
        price_unit: 'INR_per_quintal',
        status: 'published',
      }),
    );
    expect(
      await screen.findByText(/saved as published/i),
    ).toBeInTheDocument();
    expect(api.upload).not.toHaveBeenCalled();
  });

  it('saves a draft when the farmer chooses draft status', async () => {
    vi.mocked(api.post).mockResolvedValue(makeListing({ status: 'draft' }) as any);
    renderPage();
    const user = await openCreateForm();

    await user.selectOptions(selectCrop(), 'crop_tomato');
    await user.type(screen.getByPlaceholderText('e.g. 25'), '5');
    const status = document.getElementById('listing-status') as HTMLSelectElement;
    await user.selectOptions(status, 'draft');
    await user.click(screen.getByRole('button', { name: 'Save listing' }));

    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    expect(api.post).toHaveBeenCalledWith(
      '/listings',
      expect.objectContaining({ quantity: 5, unit: 'kg', status: 'draft' }),
    );
    expect(await screen.findByText(/saved as a draft/i)).toBeInTheDocument();
  });

  it('shows a clear error when the API rejects the listing', async () => {
    vi.mocked(api.post).mockRejectedValue({ message: 'Commodity is not allowed.' });
    renderPage();
    const user = await openCreateForm();

    await user.selectOptions(selectCrop(), 'crop_tomato');
    await user.type(screen.getByPlaceholderText('e.g. 25'), '5');
    await user.click(screen.getByRole('button', { name: 'Save listing' }));

    expect(await screen.findByText('Not saved')).toBeInTheDocument();
    expect(await screen.findByText('Commodity is not allowed.')).toBeInTheDocument();
  });

  it('publishes a draft with its optimistic version', async () => {
    setupBaseMocks([makeListing({ status: 'draft', version: 4 })]);
    vi.mocked(api.post).mockResolvedValue(makeListing({ status: 'published', version: 5 }) as any);
    renderPage();

    const user = userEvent.setup();
    await user.click(await screen.findByRole('button', { name: 'Publish' }));

    await waitFor(() =>
      expect(api.post).toHaveBeenCalledWith('/listings/mine/10/publish', { version: 4 }),
    );
  });

  it('withdraws a published listing with its optimistic version', async () => {
    setupBaseMocks([makeListing({ status: 'published', version: 3 })]);
    vi.mocked(api.post).mockResolvedValue(makeListing({ status: 'withdrawn', version: 4 }) as any);
    renderPage();

    const user = userEvent.setup();
    await user.click(await screen.findByRole('button', { name: 'Withdraw' }));

    await waitFor(() =>
      expect(api.post).toHaveBeenCalledWith('/listings/mine/10/withdraw', { version: 3 }),
    );
  });
});

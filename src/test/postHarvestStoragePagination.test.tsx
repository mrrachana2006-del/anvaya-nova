import '@testing-library/jest-dom/vitest';
import React from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { PostHarvestManagementPage } from '../pages/PostHarvestManagementPage';
import * as api from '../services/api';

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>();
  return {
    ...actual,
    getPostHarvestStorageIndex: vi.fn(),
    getCropKnowledge: vi.fn(),
    getPostHarvestProtocol: vi.fn(),
    getChillingInjuryDetails: vi.fn(),
    getValueAdditionIndex: vi.fn(),
    getAllValueAdditionPathways: vi.fn(),
    generateFarmerActionPlan: vi.fn(),
    listStorageRecords: vi.fn(),
    createStorageRecord: vi.fn(),
  };
});

const makeRecord = (id: number): api.StorageRecordOut =>
  ({
    id,
    record_code: `SR-${id}`,
    farmer_id: 1,
    crop_id: 'crop_tomato',
    quantity_kg: 100,
    storage_start_date: '2026-11-01',
    storage_facility: null,
    status: 'active',
  }) as api.StorageRecordOut;

describe('PostHarvest storage create and Load more', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.getPostHarvestStorageIndex).mockResolvedValue(null as any);
    vi.mocked(api.getCropKnowledge).mockResolvedValue(null as any);
    vi.mocked(api.getPostHarvestProtocol).mockResolvedValue(null as any);
    vi.mocked(api.getChillingInjuryDetails).mockResolvedValue(null as any);
    vi.mocked(api.getValueAdditionIndex).mockResolvedValue(null as any);
    vi.mocked(api.getAllValueAdditionPathways).mockResolvedValue([]);
    vi.mocked(api.generateFarmerActionPlan).mockResolvedValue(null as any);
  });

  it('refreshes page one after create and never duplicates a record on Load more', async () => {
    let serverRecords = Array.from({ length: 50 }, (_, index) => makeRecord(50 - index));

    vi.mocked(api.listStorageRecords).mockImplementation(async (page = 1, pageSize = 50) => {
      const start = (page - 1) * pageSize;
      return {
        total: serverRecords.length,
        page,
        page_size: pageSize,
        items: serverRecords.slice(start, start + pageSize),
      };
    });

    vi.mocked(api.createStorageRecord).mockImplementation(async () => {
      const created = makeRecord(51);
      serverRecords = [created, ...serverRecords];
      return created;
    });

    const user = userEvent.setup();
    const { container } = render(
      <PostHarvestManagementPage onNavigate={() => undefined} />,
    );

    expect(await screen.findByText(/Showing 50 of 50 storage records/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Create storage record' }));

    // The server total is authoritative: page one now has 50 of 51 rows.
    expect(await screen.findByText(/Showing 50 of 51 storage records/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Load more' })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Load more' }));

    expect(await screen.findByText(/Showing 51 of 51 storage records/)).toBeInTheDocument();
    expect(screen.queryByText(/Showing 52 of/)).not.toBeInTheDocument();

    const rows = Array.from(
      container.querySelectorAll<HTMLElement>('[data-testid="storage-record"]'),
    );
    const ids = rows.map((row) => row.getAttribute('data-record-id'));
    expect(rows).toHaveLength(51);
    expect(new Set(ids).size).toBe(51);
    expect(ids).toContain('51');
    expect(vi.mocked(api.createStorageRecord)).toHaveBeenCalledTimes(1);
  });
});

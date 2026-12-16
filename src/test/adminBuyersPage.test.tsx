import '@testing-library/jest-dom/vitest';
import React from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AdminBuyersPage } from '../pages/AdminBuyersPage';
import { api } from '../lib/apiClient';

vi.mock('../lib/apiClient', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

const makeBuyer = (id: number) => ({
  id,
  organization_name: `Org ${id}`,
  buyer_code: `BUY-${id}`,
  organization_type: 'processor',
  gstin: null,
  contact_person: `Contact ${id}`,
  user_full_name: `User ${id}`,
  contact_email: `buyer${id}@example.com`,
  user_email: `buyer${id}@example.com`,
  is_approved: false,
  rejection_reason: null,
});

describe('AdminBuyersPage pagination recovery', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('returns to the last valid page when an action empties the current page', async () => {
    const firstPage = Array.from({ length: 20 }, (_, index) => makeBuyer(index + 1));
    let approved = false;

    vi.mocked(api.get).mockImplementation((async (
      _path: string,
      params: Record<string, string | number> = {},
    ) => {
      if (params.page === 2) {
        return approved
          ? { total: 20, buyers: [] }
          : { total: 21, buyers: [makeBuyer(21)] };
      }
      return { total: approved ? 20 : 21, buyers: firstPage };
    }) as any);

    vi.mocked(api.post).mockImplementation((async () => {
      approved = true;
      return {};
    }) as any);

    const user = userEvent.setup();
    render(<AdminBuyersPage />);

    expect(await screen.findByText('Org 1')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Next' }));
    expect(await screen.findByText('Org 21')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Approve' }));
    expect(await screen.findByText('Approve this buyer?')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Confirm' }));

    expect(await screen.findByText(/Showing 1.20 of 20/)).toBeInTheDocument();
    expect(screen.queryByText('No buyers found.')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Previous' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Next' })).toBeInTheDocument();
    expect(screen.queryByText(/Showing 21.20 of 20/)).not.toBeInTheDocument();

    const requestedPages = vi
      .mocked(api.get)
      .mock.calls.map(([, params]) => (params as Record<string, number> | undefined)?.page);
    expect(requestedPages).toContain(2);
    expect(requestedPages[requestedPages.length - 1]).toBe(1);
    expect(vi.mocked(api.get)).toHaveBeenCalledTimes(4);
    expect(vi.mocked(api.post)).toHaveBeenCalledWith('/admin/buyers/21/approve', {});
  });
});

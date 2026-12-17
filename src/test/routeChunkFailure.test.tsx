import '@testing-library/jest-dom/vitest';
import React from 'react';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppShell } from '../app/AppShell';
import { ToastProvider } from '../lib/toast';

/**
 * A page component that simulates a failed lazy chunk by throwing during render.
 * This is more reliable in test environments than a rejecting React.lazy promise.
 */
const FailingPage: React.FC = () => {
  // This simulates what happens when React.lazy's promise rejects - the error
  // boundary catches it during the render phase.
  throw new Error('Failed to fetch dynamically imported module: FarmerDashboardPage');
};

vi.mock('../lib/auth', () => ({
  useAuth: () => ({
    user: {
      id: 1,
      email: 'farmer@example.com',
      role: 'farmer',
      full_name: 'Farmer user',
      is_active: true,
      is_verified: true,
    },
    farmerProfile: null,
    buyerProfile: null,
    permissions: [],
    loading: false,
    error: null,
    isAuthenticated: true,
    can: () => false,
    login: vi.fn(),
    registerFarmer: vi.fn(),
    registerBuyer: vi.fn(),
    logout: vi.fn(),
    refreshMe: vi.fn(),
  }),
}));

vi.mock('../app/LotContext', () => ({
  useLot: () => ({
    currentLot: {
      id: 'lot-1',
      name: 'Test lot',
      weightKg: 100,
      harvestDate: '2026-11-01',
      location: 'Test location',
      status: 'available',
      calibrated: true,
      freshnessScore: 90,
      gradeA: 50,
      gradeB: 30,
      gradeC: 15,
      culls: 5,
    },
    lots: [],
    selectLot: vi.fn(),
    isUserSelected: false,
    lotModalOpen: false,
    openLotModal: vi.fn(),
    closeLotModal: vi.fn(),
  }),
}));

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>();
  return {
    ...actual,
    getHealth: vi.fn().mockResolvedValue({ status: 'healthy' }),
  };
});

describe('route chunk-load failure', () => {
  const preventExpectedWindowError = (event: ErrorEvent) => {
    // React surfaces the caught lazy rejection as a window error in jsdom as well. The assertion
    // below verifies the boundary handled it; prevent the test runner from printing the duplicate.
    event.preventDefault();
  };

  beforeEach(() => {
    window.addEventListener('error', preventExpectedWindowError);
  });

  afterEach(() => {
    window.removeEventListener('error', preventExpectedWindowError);
    vi.restoreAllMocks();
  });

  it('shows the page-level error boundary while preserving the shell', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});

    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <ToastProvider>
          <Routes>
            <Route element={<AppShell />}>
              <Route path="/dashboard" element={<FailingPage />} />
              <Route path="/quality" element={<div>Recovered page</div>} />
            </Route>
          </Routes>
        </ToastProvider>
      </MemoryRouter>,
    );

    // Wait for the error boundary to catch the lazy rejection and render
    await screen.findByText('This page could not be loaded');
    expect(screen.getByRole('alert')).toBeInTheDocument();
    expect(screen.getByText('This page could not be loaded')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Reload page' })).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Main navigation' })).toBeInTheDocument();

    fireEvent.click(
      within(screen.getByRole('navigation', { name: 'Main navigation' })).getByRole('button', {
        name: 'Check quality',
      }),
    );
    expect(await screen.findByText('Recovered page')).toBeInTheDocument();
    expect(screen.queryByText('This page could not be loaded')).not.toBeInTheDocument();
  });
});

import '@testing-library/jest-dom/vitest';
import React from 'react';
import { act, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { AppRouter } from '../app/AppRouter';
import { ToastProvider } from '../lib/toast';

const gate = vi.hoisted(() => {
  let release!: () => void;
  const promise = new Promise<void>((resolve) => {
    release = resolve;
  });
  return { promise, release: () => release() };
});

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

vi.mock('../pages/auth/LoginPage', () => ({
  LoginPage: () => <div>Login page loaded</div>,
}));

vi.mock('../pages/FarmerDashboardPage', async () => {
  await gate.promise;
  return {
    FarmerDashboardPage: () => <div>Farmer dashboard loaded</div>,
  };
});

describe('route loading fallback', () => {
  it('keeps the sidebar and header visible while a page chunk is pending', async () => {
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <ToastProvider>
          <AppRouter />
        </ToastProvider>
      </MemoryRouter>,
    );

    expect(screen.getByText('Loading module…')).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Main navigation' })).toBeInTheDocument();
    expect(screen.getAllByText('ANVAYA NOVA').length).toBeGreaterThan(0);
    expect(screen.queryByText('Farmer dashboard loaded')).not.toBeInTheDocument();

    await act(async () => {
      gate.release();
    });

    expect(await screen.findByText('Farmer dashboard loaded')).toBeInTheDocument();
    expect(screen.queryByText('Loading module…')).not.toBeInTheDocument();
  });
});

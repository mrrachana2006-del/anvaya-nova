import '@testing-library/jest-dom/vitest';
import React from 'react';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRouter } from '../app/AppRouter';
import { ToastProvider } from '../lib/toast';

type Role = 'farmer' | 'buyer' | 'admin';

const auth = vi.hoisted(() => ({
  user: null as null | {
    id: number;
    email: string;
    role: Role;
    full_name: string;
    is_active: boolean;
    is_verified: boolean;
  },
}));

function signIn(role: Role) {
  auth.user = {
    id: 1,
    email: `${role}@example.com`,
    role,
    full_name: `${role} user`,
    is_active: true,
    is_verified: true,
  };
}

vi.mock('../lib/auth', () => ({
  useAuth: () => ({
    user: auth.user,
    farmerProfile: null,
    buyerProfile: null,
    permissions: [],
    loading: false,
    error: null,
    isAuthenticated: Boolean(auth.user),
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

vi.mock('../pages/FarmerDashboardPage', () => ({
  FarmerDashboardPage: () => <div>Farmer dashboard loaded</div>,
}));

vi.mock('../pages/TomatoQualityAnalyzerPage', () => ({
  TomatoQualityAnalyzerPage: () => <div>Quality page loaded</div>,
}));

vi.mock('../pages/IndustryProfilePage', () => ({
  IndustryProfilePage: () => <div>Industry profile loaded</div>,
}));

vi.mock('../pages/SettlementWorkspacePage', () => ({
  SettlementWorkspacePage: () => <div>Settlement workspace loaded</div>,
}));

vi.mock('../pages/ContractWorkspacePage', () => ({
  ContractWorkspacePage: ({ role }: { role: string }) => (
    <div>Contracts page: {role}</div>
  ),
}));

vi.mock('../pages/B2CSellingPage', () => ({
  B2CSellingPage: () => <div>B2C selling loaded</div>,
}));

vi.mock('../pages/AdminBuyersPage', () => ({
  AdminBuyersPage: () => <div>Admin buyers loaded</div>,
}));

vi.mock('../pages/planned', () => ({
  AdminOverviewPage: () => <div>Admin overview loaded</div>,
  BuyerDashboardPage: () => <div>Buyer dashboard loaded</div>,
  BuyerRequirementsPage: () => <div>Buyer requirements loaded</div>,
}));

function renderRoute(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ToastProvider>
        <AppRouter />
      </ToastProvider>
    </MemoryRouter>,
  );
}

describe('route-level lazy loading and guards', () => {
  beforeEach(() => {
    auth.user = null;
  });

  it('redirects unauthenticated users to the eagerly loaded login page', async () => {
    renderRoute('/dashboard');

    expect(await screen.findByText('Login page loaded')).toBeInTheDocument();
    expect(screen.queryByText('Loading module…')).not.toBeInTheDocument();
  });

  it('renders the farmer dashboard through the lazy route boundary', async () => {
    signIn('farmer');
    renderRoute('/dashboard');

    // Wait for the lazy chunk to resolve and render
    await screen.findByText('Farmer dashboard loaded');
    expect(screen.getByRole('navigation', { name: 'Main navigation' })).toBeInTheDocument();
  });

  it('keeps farmer-only routes blocked for buyers', async () => {
    signIn('buyer');
    renderRoute('/b2c-selling');

    expect(await screen.findByText('You do not have access to this page')).toBeInTheDocument();
    expect(screen.queryByText('B2C selling loaded')).not.toBeInTheDocument();
  });

  it('keeps admin routes blocked for farmers', async () => {
    signIn('farmer');
    renderRoute('/admin');

    expect(await screen.findByText('You do not have access to this page')).toBeInTheDocument();
    expect(screen.queryByText('Admin overview loaded')).not.toBeInTheDocument();
  });

  it('renders the buyer dashboard for a buyer', async () => {
    signIn('buyer');
    renderRoute('/buyer/dashboard');

    expect(await screen.findByText('Buyer dashboard loaded')).toBeInTheDocument();
  });

  it('renders the admin overview for the admin landing route', async () => {
    signIn('admin');
    renderRoute('/');

    expect(await screen.findByText('Admin overview loaded')).toBeInTheDocument();
  });

  it('reuses the contract page lazy reference for both role routes', async () => {
    signIn('farmer');
    const farmerRender = renderRoute('/contracts');
    expect(await screen.findByText('Contracts page: farmer')).toBeInTheDocument();
    farmerRender.unmount();

    signIn('buyer');
    renderRoute('/buyer/contracts');
    expect(await screen.findByText('Contracts page: buyer')).toBeInTheDocument();
  });

  it('preserves parameterized industry and settlement routes', async () => {
    signIn('farmer');
    const industryRender = renderRoute('/industry-connect/42');
    expect(await screen.findByText('Industry profile loaded')).toBeInTheDocument();
    industryRender.unmount();

    renderRoute('/settlements/STL-42');
    expect(await screen.findByText('Settlement workspace loaded')).toBeInTheDocument();
  });

  it('renders a separate lazy admin buyers page', async () => {
    signIn('admin');
    renderRoute('/admin/buyers');

    expect(await screen.findByText('Admin buyers loaded')).toBeInTheDocument();
  });
});

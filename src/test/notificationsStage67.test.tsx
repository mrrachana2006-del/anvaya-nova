import '@testing-library/jest-dom/vitest';
import React from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { NotificationsPage } from '../pages/NotificationsPage';
import { BuyerDashboardPage } from '../pages/BuyerDashboardPage';
import { AdminOverviewPage } from '../pages/AdminOverviewPage';
import { TopHeader } from '../components/navigation/TopHeader';
import { NotificationsProvider } from '../lib/notifications';
import { api } from '../lib/apiClient';
import type { NotificationItem } from '../services/notifications';

vi.mock('../services/api', () => ({
  getHealth: vi.fn().mockResolvedValue({ status: 'healthy', version: 'test' }),
}));

vi.mock('../lib/auth', () => ({
  useAuth: () => ({
    user: { id: 7, full_name: 'Stage Seven Farmer', email: 'farmer@example.com', role: 'farmer' },
    farmerProfile: null,
  }),
}));

vi.mock('../lib/apiClient', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

const notification = (id: number, overrides: Record<string, unknown> = {}) => ({
  id,
  event_type: 'enquiry_received',
  category: 'enquiry',
  severity: 'info',
  title: `Notice ${id}`,
  message: `Message ${id}`,
  link: '/industry-connect?tab=enquiries',
  entity_type: 'industry_enquiry',
  entity_id: String(id),
  is_read: false,
  created_at: '2026-12-12T09:00:00',
  read_at: null,
  ...overrides,
});

const buyerSummary = {
  role: 'buyer',
  buyer_profile_id: 3,
  has_profile: true,
  generated_at: '2026-12-12T09:00:00',
  counts: {
    industries: 2,
    verified_industries: 1,
    pending_industries: 1,
    demonstration_industries: 1,
    requirements: 4,
    published_requirements: 3,
    enquiries_received: 5,
    enquiries_by_status: { accepted: 2, submitted: 3 },
    enquiries_awaiting_response: 3,
    negotiations: 2,
    negotiations_by_status: { negotiating: 2 },
    active_negotiations: 2,
    agreements: 1,
    agreements_by_status: { confirmed: 1 },
    active_agreements: 1,
    active_agreement_value_inr: 15000,
    upcoming_dates: 1,
    unread_notifications: 2,
  },
  recent_enquiries: [
    {
      id: 11,
      enquiry_code: 'ENQ-0011',
      listing_code: 'PL-1',
      crop_id: 'crop_tomato',
      status: 'accepted',
      industry_name: 'Kolar Processing',
      farmer_name: 'Ravi',
      created_at: '2026-12-12T08:00:00',
      link: '/industry-connect?tab=enquiries',
    },
  ],
  recent_negotiations: [],
  recent_agreements: [],
  upcoming_agreements: [],
  recent_notifications: [],
};

const adminSummary = {
  role: 'admin',
  generated_at: '2026-12-12T09:00:00',
  counts: {
    users: 10,
    farmers: 6,
    buyers: 3,
    admins: 1,
    pending_buyer_approvals: 2,
    industries: 2,
    demonstration_industries: 1,
    industries_pending_review: 1,
    industries_verified: 1,
    industries_rejected: 0,
    industries_suspended: 0,
    requirements: 4,
    enquiries: 5,
    negotiations: 2,
    agreements: 1,
    agreements_by_status: { confirmed: 1 },
    active_agreement_value_inr: 15000,
    unread_notifications: 2,
  },
  pending_industries: [
    {
      id: 9,
      industry_name: 'Real Kolar Unit',
      verification: 'pending',
      review_started_at: '2026-12-11T09:00:00',
      created_at: '2026-12-10T09:00:00',
      link: '/admin/buyers',
      data_origin: 'user_registered',
    },
  ],
  recent_enquiries: [],
  recent_negotiations: [],
  recent_agreements: [],
  recent_activity: [
    {
      type: 'enquiry',
      code: 'ENQ-0001',
      summary: 'Enquiry ENQ-0001 for crop_tomato',
      status: 'submitted',
      created_at: '2026-12-12T08:00:00',
      link: '/industry-connect?tab=enquiries',
    },
  ],
  recent_notifications: [],
  demonstration_notice:
    'Demonstration industries are labelled and excluded from real industry totals. They cannot be verified or transact.',
};

describe('Stage 6.7 notification page', () => {
  let items: NotificationItem[];

  beforeEach(() => {
    vi.clearAllMocks();
    items = [notification(1), notification(2, { is_read: true })];

    vi.mocked(api.get).mockImplementation((async (path: string, query: any = {}) => {
      if (path === '/notifications') {
        const page = Number(query.page ?? 1);
        const pageSize = Number(query.page_size ?? 20);
        const filtered = query.unread_only ? items.filter((item) => !item.is_read) : items;
        return {
          total: filtered.length,
          page,
          page_size: pageSize,
          unread_count: items.filter((item) => !item.is_read).length,
          items: filtered,
        };
      }
      throw new Error(`Unexpected GET ${path}`);
    }) as any);

    vi.mocked(api.post).mockImplementation((async (path: string) => {
      if (path === '/notifications/read-all') {
        items = items.map((item) => ({ ...item, is_read: true, read_at: '2026-12-12T10:00:00' }));
        return { marked_read: items.length, unread_count: 0 };
      }
      const match = /^\/notifications\/(\d+)\/read$/.exec(path);
      if (match) {
        const id = Number(match[1]);
        const updated = {
          ...items.find((item) => item.id === id)!,
          is_read: true,
          read_at: '2026-12-12T10:00:00',
        };
        items = items.map((item) => (item.id === id ? updated : item));
        return updated;
      }
      throw new Error(`Unexpected POST ${path}`);
    }) as any);
  });

  it('lists real notifications and marks all read', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <NotificationsProvider>
          <NotificationsPage />
        </NotificationsProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText('Notice 1')).toBeInTheDocument();
    expect(screen.getByText('Notice 2')).toBeInTheDocument();
    expect(screen.getAllByText('Enquiry received').length).toBeGreaterThan(0);

    await user.click(screen.getByRole('button', { name: 'Mark all read' }));

    expect(await screen.findByText(/You are up to date/i)).toBeInTheDocument();
    expect(vi.mocked(api.post)).toHaveBeenCalledWith('/notifications/read-all');
  });

  it('filters to unread items and paginates', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <NotificationsProvider>
          <NotificationsPage />
        </NotificationsProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText('Notice 1')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Unread only' }));

    expect(await screen.findByText('Notice 1')).toBeInTheDocument();
    expect(screen.queryByText('Notice 2')).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /^All notifications$/ }));
    expect(await screen.findByText('Notice 2')).toBeInTheDocument();
  });

  it('shows the real unread badge in the header bell', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <NotificationsProvider>
          <TopHeader
            currentLot={{ id: 'lot-1', name: 'Stage 6.7 Lot' } as any}
            onSelectLot={() => undefined}
            viewportMode="desktop"
            onChangeViewport={() => undefined}
          />
        </NotificationsProvider>
      </MemoryRouter>,
    );

    const bell = await screen.findByRole('button', { name: 'Notifications, 1 unread' });
    expect(bell).toHaveTextContent('1');
    await user.click(bell);
    expect(await screen.findByText('Notice 1')).toBeInTheDocument();
  });
});

describe('Stage 6.7 dashboards', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders the industry dashboard from persisted metrics', async () => {
    vi.mocked(api.get).mockResolvedValue(buyerSummary as any);

    render(
      <MemoryRouter>
        <BuyerDashboardPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText('Enquiries received')).toBeInTheDocument();
    expect(screen.getByText('ENQ-0011')).toBeInTheDocument();
    expect(screen.getByText(/1 demonstration facility/i)).toBeInTheDocument();
    expect(
      screen.getByText(/No confirmed or in-progress agreement has a collection/i),
    ).toBeInTheDocument();
  });

  it('renders an explicit industry empty state without a profile', async () => {
    vi.mocked(api.get).mockResolvedValue({
      ...buyerSummary,
      has_profile: false,
      buyer_profile_id: null,
    } as any);

    render(
      <MemoryRouter>
        <BuyerDashboardPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText('No organisation profile yet')).toBeInTheDocument();
  });

  it('renders the admin dashboard with pending review and a demonstration notice', async () => {
    vi.mocked(api.get).mockResolvedValue(adminSummary as any);

    render(
      <MemoryRouter>
        <AdminOverviewPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText('Real Kolar Unit')).toBeInTheDocument();
    expect(screen.getByText('ENQ-0001')).toBeInTheDocument();
    expect(screen.getByText(/Demonstration industries are labelled/i)).toBeInTheDocument();
    expect(screen.getByText('Platform overview')).toBeInTheDocument();
  });
});

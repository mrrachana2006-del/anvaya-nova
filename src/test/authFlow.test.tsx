import '@testing-library/jest-dom/vitest';
import React from 'react';
import { act, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import {
  ApiError,
  SESSION_EXPIRED_EVENT,
  api,
  notifySessionExpired,
  tokenStore,
  clearGetCache,
} from '../lib/apiClient';
import { AuthProvider, useAuth } from '../lib/auth';
import { ToastProvider } from '../lib/toast';
import { LoginPage } from '../pages/auth/LoginPage';

const jsonResponse = (body: unknown, status = 200): Response => {
  const headers = new Headers({ 'content-type': 'application/json' });
  const response = {
    ok: status >= 200 && status < 300,
    status,
    statusText: status === 200 ? 'OK' : 'Error',
    headers,
    json: async () => body,
    text: async () => JSON.stringify(body),
    redirected: false,
    type: 'default' as ResponseType,
    url: '',
    clone: () => response,
    arrayBuffer: async () => new ArrayBuffer(0),
    blob: async () => new Blob(),
    formData: async () => new FormData(),
    bytes: async () => new Uint8Array(),
    body: null,
    bodyUsed: false,
  } as Response;
  return response;
};

const me = {
  user: {
    id: 7,
    email: 'farmer@example.com',
    role: 'farmer',
    full_name: 'Session Farmer',
    is_active: true,
    is_verified: true,
  },
  farmer_profile: null,
  buyer_profile: null,
  permissions: ['listing:create'],
};

let originalFetch: typeof globalThis.fetch;

beforeAll(() => {
  originalFetch = globalThis.fetch;
});

afterEach(() => {
  globalThis.fetch = originalFetch;
  vi.restoreAllMocks();
  tokenStore.clear();
  clearGetCache();
});

describe('auth session-expiry flow (SEC-04)', () => {
  it('clears stored credentials and emits a session-expired event when refresh is rejected', async () => {
    tokenStore.set('stale-access', 'stale-refresh');
    const seen: Array<string | undefined> = [];
    const listener = (event: Event) => {
      seen.push((event as CustomEvent<{ reason?: string }>).detail?.reason);
    };
    window.addEventListener(SESSION_EXPIRED_EVENT, listener);

    globalThis.fetch = vi.fn((input: RequestInfo | URL) => {
      const url = input instanceof Request ? input.url : String(input);
      if (url.includes('/auth/refresh')) {
        return Promise.resolve(jsonResponse({ detail: { code: 'refresh_replay' } }, 401));
      }
      return Promise.resolve(
        jsonResponse({ detail: { code: 'unauthorized', message: 'Session invalid' } }, 401),
      );
    });

    await expect(api.get('/settlements/mine')).rejects.toBeInstanceOf(ApiError);

    expect(tokenStore.access).toBeNull();
    expect(tokenStore.refresh).toBeNull();
    expect(seen).toEqual(['refresh_replay']);
    window.removeEventListener(SESSION_EXPIRED_EVENT, listener);
  });

  it('keeps the normal single-refresh retry working for a valid session', async () => {
    tokenStore.set('expired-access', 'valid-refresh');
    let protectedCalls = 0;
    globalThis.fetch = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = input instanceof Request ? input.url : String(input);
      if (url.includes('/auth/refresh')) {
        return Promise.resolve(
          jsonResponse({ access_token: 'fresh-access', refresh_token: 'fresh-refresh' }, 200),
        );
      }
      protectedCalls += 1;
      if (protectedCalls === 1) {
        return Promise.resolve(
          jsonResponse({ detail: { code: 'token_expired', message: 'Expired' } }, 401),
        );
      }
      const authHeader = (init?.headers as Record<string, string> | undefined)?.Authorization;
      expect(authHeader).toBe('Bearer fresh-access');
      return Promise.resolve(jsonResponse({ ok: true }, 200));
    });

    await expect(api.get<{ ok: boolean }>('/settlements/mine')).resolves.toEqual({ ok: true });
    expect(tokenStore.access).toBe('fresh-access');
    expect(tokenStore.refresh).toBe('fresh-refresh');
    // Verify refresh was called once
    const refreshCalls = (globalThis.fetch as ReturnType<typeof vi.fn>).mock.calls.filter(([url]) =>
      String(url).includes('/auth/refresh'),
    );
    expect(refreshCalls).toHaveLength(1);
  });

  it('clears authenticated state and redirects to login with a session-expired message', async () => {
    tokenStore.set('live-access', 'live-refresh');
    globalThis.fetch = vi.fn(() => Promise.resolve(jsonResponse(me, 200)));

    const DashboardProbe = () => {
      const { isAuthenticated } = useAuth();
      return <div>dashboard-auth:{String(isAuthenticated)}</div>;
    };
    const LoginProbe = () => {
      const { isAuthenticated } = useAuth();
      const location = useLocation();
      const state = location.state as { sessionExpired?: boolean; reason?: string } | null;
      return (
        <div>
          login-route-auth:{String(isAuthenticated)} expired:
          {String(state?.sessionExpired)} reason:{state?.reason ?? 'none'}
        </div>
      );
    };

    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <ToastProvider>
          <AuthProvider>
            <Routes>
              <Route path="/dashboard" element={<DashboardProbe />} />
              <Route path="/login" element={<LoginProbe />} />
            </Routes>
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>,
    );

    await waitFor(() => expect(screen.getByText('dashboard-auth:true')).toBeInTheDocument());

    act(() => {
      notifySessionExpired('refresh_replay');
    });

    await waitFor(() =>
      expect(
        screen.getByText('login-route-auth:false expired:true reason:refresh_replay'),
      ).toBeInTheDocument(),
    );
    expect(tokenStore.access).toBeNull();
    expect(tokenStore.refresh).toBeNull();
  });

  it('shows the session-expired notice on the login page', async () => {
    globalThis.fetch = vi.fn(() => Promise.resolve(jsonResponse(me, 200)));

    render(
      <MemoryRouter
        initialEntries={[
          { pathname: '/login', state: { sessionExpired: true, reason: 'refresh_replay' } },
        ]}
      >
        <ToastProvider>
          <AuthProvider>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
            </Routes>
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>,
    );

    expect(screen.getByText('Session expired')).toBeInTheDocument();
    expect(
      screen.getByText('Your session was ended for security reasons. Please sign in again to continue.'),
    ).toBeInTheDocument();
  });
});
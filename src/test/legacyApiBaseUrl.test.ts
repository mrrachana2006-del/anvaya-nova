/**
 * PR-01A regression: the legacy service layer must follow the documented
 * VITE_API_URL when VITE_API_BASE_URL is not set, instead of silently falling
 * back to http://127.0.0.1:8000 while the newer client uses another host.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });

describe('legacy API base URL', () => {
  beforeEach(() => {
    vi.resetModules();
    vi.unstubAllEnvs();
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it('derives the origin from VITE_API_URL when VITE_API_BASE_URL is not set', async () => {
    vi.stubEnv('VITE_API_URL', 'https://api.example.test/api/v1');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ status: 'ok' }));
    vi.stubGlobal('fetch', fetchMock);

    const apiModule = await import('../services/api');
    await apiModule.getHealth();

    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      'https://api.example.test/api/v1/health',
    );
  });

  it('keeps VITE_API_BASE_URL precedence when both variables are configured', async () => {
    vi.stubEnv('VITE_API_URL', 'https://api.example.test/api/v1');
    vi.stubEnv('VITE_API_BASE_URL', 'https://legacy.example.test');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ status: 'ok' }));
    vi.stubGlobal('fetch', fetchMock);

    const apiModule = await import('../services/api');
    await apiModule.getHealth();

    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      'https://legacy.example.test/api/v1/health',
    );
  });
});

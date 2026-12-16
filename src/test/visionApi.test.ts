/**
 * SEC-01: vision inference request protection.
 *
 * Verifies the multipart vision request carries the stored bearer token, refreshes exactly once
 * on 401 and retries exactly once, preserves the SEC-04 session-expiry behaviour on a rejected
 * refresh, shares the VITE_API_URL base, exposes ApiError.status, and keeps abort/timeout handling.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  API_BASE_URL,
  ApiError,
  SESSION_EXPIRED_EVENT,
  tokenStore,
} from '../lib/apiClient';
import { analyzeTomatoVision } from '../services/api';

const jsonResponse = (body: unknown, status = 200) => ({
  ok: status >= 200 && status < 300,
  status,
  statusText: status === 200 ? 'OK' : 'Error',
  headers: { get: () => 'application/json' },
  json: async () => body,
  text: async () => JSON.stringify(body),
});

const visionResponse = {
  status: 'success',
  pipeline_version: '1.0.0',
  provenance: {
    detector_model: 'YOLO11n-SingleClass',
    detector_weights_sha256: 'a'.repeat(64),
    freshness_model: 'EfficientNet-B0-Binary',
    freshness_weights_sha256: 'b'.repeat(64),
    grading_model: 'EfficientNet-B0-AGMARK',
    grading_weights_sha256: 'c'.repeat(64),
    crop_id: 'crop_tomato',
    grading_standard_id: 'agmark_tomato_2008',
    device_used: 'cpu',
    timestamp: '2026-11-30T00:00:00Z',
    provenance_type: 'AI_PREDICTION',
    verification_status: 'EXPERIMENTAL_PROTOTYPE',
  },
  image_metadata: {
    original_width: 400,
    original_height: 400,
    format: 'JPEG',
    file_size_kb: 10,
    brightness_mean: 128,
    sharpness_score: 1.5,
  },
  batch_summary: {
    total_detected: 0,
    fresh_count: 0,
    rotten_count: 0,
    grade_a_count: 0,
    grade_b_count: 0,
    grade_c_count: 0,
    reject_count: 0,
    marketable_recovery_percentage: 0,
    cull_percentage: 0,
  },
  specimens: [],
  disclaimers: {
    statutory_notice: 'Experimental classification — not official AGMARK certification.',
    confidence_notice: 'Uncalibrated prototype confidence.',
    physical_limitations: 'Does not measure Brix, firmness or internal quality.',
  },
};

const image = () => new Blob([new Uint8Array([1, 2, 3])], { type: 'image/jpeg' });

const visionCalls = (fetchMock: ReturnType<typeof vi.fn>) =>
  fetchMock.mock.calls.filter(([url]) => String(url).includes('/vision/inference'));

const refreshCalls = (fetchMock: ReturnType<typeof vi.fn>) =>
  fetchMock.mock.calls.filter(([url]) => String(url).includes('/auth/refresh'));

describe('vision inference request protection (SEC-01)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
    tokenStore.clear();
  });

  it('sends the stored bearer token to the shared VITE_API_URL vision endpoint', async () => {
    tokenStore.set('farmer-access', 'farmer-refresh');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(visionResponse));
    vi.stubGlobal('fetch', fetchMock);

    const result = await analyzeTomatoVision(image(), { confidenceThreshold: 0.4 });

    expect(result.status).toBe('success');
    expect(fetchMock).toHaveBeenCalledTimes(1);

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe(`${API_BASE_URL}/vision/inference`);
    expect(url).toContain('/api/v1/vision/inference');
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer farmer-access');
    expect(init.body).toBeInstanceOf(FormData);
    expect(init.method).toBe('POST');
  });

  it('refreshes once on 401 and retries once with the new access token', async () => {
    tokenStore.set('expired-access', 'valid-refresh');
    let protectedCalls = 0;
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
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
      expect((init?.headers as Record<string, string>).Authorization).toBe('Bearer fresh-access');
      return Promise.resolve(jsonResponse(visionResponse, 200));
    });
    vi.stubGlobal('fetch', fetchMock);

    await expect(analyzeTomatoVision(image())).resolves.toMatchObject({ status: 'success' });

    expect(visionCalls(fetchMock)).toHaveLength(2);
    expect(refreshCalls(fetchMock)).toHaveLength(1);
    expect(tokenStore.access).toBe('fresh-access');
  });

  it('retries at most once and surfaces a second 401 without looping', async () => {
    tokenStore.set('expired-access', 'valid-refresh');
    const fetchMock = vi.fn((url: string) => {
      if (url.includes('/auth/refresh')) {
        return Promise.resolve(
          jsonResponse({ access_token: 'fresh-access', refresh_token: 'fresh-refresh' }, 200),
        );
      }
      return Promise.resolve(
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Still unauthorized' } }, 401),
      );
    });
    vi.stubGlobal('fetch', fetchMock);

    const error = await analyzeTomatoVision(image()).catch((err) => err);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(401);
    expect((error as ApiError).code).toBe('not_authenticated');
    expect(visionCalls(fetchMock)).toHaveLength(2);
    expect(refreshCalls(fetchMock)).toHaveLength(1);
  });

  it('preserves SEC-04 session expiry when the refresh is rejected', async () => {
    tokenStore.set('expired-access', 'stale-refresh');
    const seen: Array<string | undefined> = [];
    const listener = (event: Event) => {
      seen.push((event as CustomEvent<{ reason?: string }>).detail?.reason);
    };
    window.addEventListener(SESSION_EXPIRED_EVENT, listener);

    const fetchMock = vi.fn((url: string) => {
      if (url.includes('/auth/refresh')) {
        return Promise.resolve(
          jsonResponse({ detail: { code: 'refresh_replay', message: 'Replay' } }, 401),
        );
      }
      return Promise.resolve(
        jsonResponse({ detail: { code: 'token_expired', message: 'Expired' } }, 401),
      );
    });
    vi.stubGlobal('fetch', fetchMock);

    await expect(analyzeTomatoVision(image())).rejects.toBeInstanceOf(ApiError);

    expect(tokenStore.access).toBeNull();
    expect(tokenStore.refresh).toBeNull();
    expect(seen).toEqual(['refresh_replay']);
    expect(visionCalls(fetchMock)).toHaveLength(1);
    expect(refreshCalls(fetchMock)).toHaveLength(1);

    window.removeEventListener(SESSION_EXPIRED_EVENT, listener);
  });

  it('honours VITE_API_URL for the vision endpoint', async () => {
    vi.resetModules();
    vi.stubEnv('VITE_API_URL', 'https://api.example.test/api/v1');
    const apiModule = await import('../services/api');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(visionResponse));
    vi.stubGlobal('fetch', fetchMock);

    await apiModule.analyzeTomatoVision(image());

    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      'https://api.example.test/api/v1/vision/inference',
    );
  });

  it('builds ApiError with the real HTTP status and backend message', async () => {
    tokenStore.set('buyer-access', 'buyer-refresh');
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse(
        { detail: { code: 'insufficient_role', message: 'This action requires the farmer role.' } },
        403,
      ),
    );
    vi.stubGlobal('fetch', fetchMock);

    const error = await analyzeTomatoVision(image()).catch((err) => err);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(403);
    expect((error as ApiError).code).toBe('insufficient_role');
    expect((error as ApiError).message).toBe('This action requires the farmer role.');
    // Only a 401 may trigger a refresh.
    expect(refreshCalls(fetchMock)).toHaveLength(0);
  });

  it('preserves abort/timeout behaviour', async () => {
    const fetchMock = vi.fn().mockRejectedValue(
      Object.assign(new Error('Aborted'), { name: 'AbortError' }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const error = await analyzeTomatoVision(image(), { timeoutMs: 5 }).catch((err) => err);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(0);
    expect((error as ApiError).code).toBe('request_timeout');
    expect((error as ApiError).message).toContain('timed out after 5ms');
  });
});

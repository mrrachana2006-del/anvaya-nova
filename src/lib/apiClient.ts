/**
 * Typed API client for the ANVAYA NOVA backend.
 *
 * Responsibilities:
 *  - resolve the API base URL (env override, sensible local default)
 *  - attach the bearer access token
 *  - transparently refresh an expired access token exactly once per request
 *  - normalise every backend error into a single `ApiError` shape
 *
 * No secret is ever embedded in the bundle: only the short-lived access token issued at sign-in.
 */
export const API_BASE_URL: string =
  (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') ??
  'http://127.0.0.1:8000/api/v1';

const ACCESS_TOKEN_KEY = 'anvaya.access_token';
const REFRESH_TOKEN_KEY = 'anvaya.refresh_token';

/**
 * Fired once when the backend rejects a refresh token because the session was invalidated
 * (replay detection, family revocation, expiry). `AuthProvider` listens, clears its state and
 * sends the user to the login page with a session-expired message.
 */
export const SESSION_EXPIRED_EVENT = 'anvaya:session-expired';

export interface SessionExpiredDetail {
  reason?: string;
}

export function notifySessionExpired(reason?: string) {
  try {
    window.dispatchEvent(
      new CustomEvent<SessionExpiredDetail>(SESSION_EXPIRED_EVENT, { detail: { reason } }),
    );
  } catch {
    /* non-browser test environment */
  }
}

export const tokenStore = {
  get access(): string | null {
    try {
      return window.localStorage.getItem(ACCESS_TOKEN_KEY);
    } catch {
      return null;
    }
  },
  get refresh(): string | null {
    try {
      return window.localStorage.getItem(REFRESH_TOKEN_KEY);
    } catch {
      return null;
    }
  },
  set(access: string, refresh?: string) {
    try {
      window.localStorage.setItem(ACCESS_TOKEN_KEY, access);
      if (refresh) window.localStorage.setItem(REFRESH_TOKEN_KEY, refresh);
    } catch {
      /* storage may be unavailable in private mode */
    }
  },
  clear() {
    try {
      window.localStorage.removeItem(ACCESS_TOKEN_KEY);
      window.localStorage.removeItem(REFRESH_TOKEN_KEY);
    } catch {
      /* ignore */
    }
  },
};

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }

  /** True when the request failed because the caller is not signed in / session expired. */
  get isAuthError(): boolean {
    return this.status === 401;
  }

  /** Human-readable field errors for forms. */
  get fieldErrors(): Record<string, string> {
    const out: Record<string, string> = {};
    const details = this.details;
    if (Array.isArray(details)) {
      for (const item of details as Array<Record<string, unknown>>) {
        const loc = Array.isArray(item.loc) ? item.loc : [];
        const field = String(loc[loc.length - 1] ?? '');
        const msg = String(item.msg ?? 'Invalid value');
        if (field) out[field] = msg.replace(/^Value error,\s*/i, '');
      }
    }
    return out;
  }
}

type QueryValue = string | number | boolean | null | undefined;

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';
  body?: unknown;
  query?: Record<string, QueryValue>;
  formData?: FormData;
  signal?: AbortSignal;
  /** Set false for endpoints that must not send a token (login/register). */
  auth?: boolean;
  /** Internal: prevents infinite refresh loops. */
  allowRefresh?: boolean;
}

let refreshInFlight: Promise<boolean> | null = null;

export async function refreshAccessToken(): Promise<boolean> {
  const refresh = tokenStore.refresh;
  if (!refresh) return false;

  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      try {
        const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: refresh }),
        });
        if (!response.ok) {
          tokenStore.clear();
          if (response.status === 401) {
            let reason: string | undefined;
            try {
              const errorBody = (await response.json()) as {
                detail?: { code?: string };
              };
              reason = errorBody?.detail?.code;
            } catch {
              /* non-JSON body */
            }
            notifySessionExpired(reason);
          }
          return false;
        }
        const data = (await response.json()) as {
          access_token: string;
          refresh_token: string;
        };
        tokenStore.set(data.access_token, data.refresh_token);
        return true;
      } catch {
        return false;
      } finally {
        // Clear immediately once this attempt settles: waiters already hold the shared promise,
        // while later requests should start a fresh attempt instead of reusing a stale result.
        refreshInFlight = null;
      }
    })();
  }
  return refreshInFlight;
}

function buildUrl(path: string, query?: Record<string, QueryValue>): string {
  const url = new URL(
    path.startsWith('http') ? path : `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`,
  );
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value === undefined || value === null || value === '') continue;
      url.searchParams.set(key, String(value));
    }
  }
  return url.toString();
}

async function parseError(response: Response): Promise<ApiError> {
  let code = `http_${response.status}`;
  let message = response.statusText || 'Request failed.';
  let details: unknown;

  try {
    const data = await response.json();
    const detail = (data as Record<string, any>)?.detail ?? data;
    if (typeof detail === 'string') {
      message = detail;
    } else if (detail && typeof detail === 'object') {
      code = String(detail.code ?? code);
      message = String(detail.message ?? message);
      details = detail.details ?? detail;
    }
  } catch {
    /* non-JSON error body (e.g. proxy page) */
  }

  if (response.status >= 500) {
    message = 'The server could not complete this request. Please try again.';
  }
  return new ApiError(response.status, code, message, details);
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const {
    method = 'GET',
    body,
    query,
    formData,
    signal,
    auth = true,
    allowRefresh = true,
  } = options;

  const headers: Record<string, string> = { Accept: 'application/json' };
  if (auth) {
    const token = tokenStore.access;
    if (token) headers.Authorization = `Bearer ${token}`;
  }

  let payload: BodyInit | undefined;
  if (formData) {
    payload = formData; // browser sets the multipart boundary
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }

  let response: Response;
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers,
      body: payload,
      signal,
    });
  } catch (error) {
    if ((error as Error).name === 'AbortError') throw error;
    throw new ApiError(
      0,
      'network_error',
      'Cannot reach the ANVAYA NOVA API. Check that the backend is running and CORS allows this origin.',
    );
  }

  if (response.status === 401 && auth && allowRefresh && tokenStore.refresh) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      return request<T>(path, { ...options, allowRefresh: false });
    }
  }

  if (!response.ok) {
    throw await parseError(response);
  }

  if (response.status === 204) return undefined as T;

  const contentType = response.headers.get('content-type') ?? '';
  if (contentType.includes('application/json')) {
    return (await response.json()) as T;
  }
  return (await response.text()) as unknown as T;
}

export const api = {
  get: <T>(path: string, query?: Record<string, QueryValue>, signal?: AbortSignal) =>
    request<T>(path, { method: 'GET', query, signal }),
  post: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>(path, { ...options, method: 'POST', body }),
  patch: <T>(path: string, body?: unknown) => request<T>(path, { method: 'PATCH', body }),
  put: <T>(path: string, body?: unknown) => request<T>(path, { method: 'PUT', body }),
  del: <T>(path: string, body?: unknown) => request<T>(path, { method: 'DELETE', body }),
  upload: <T>(path: string, formData: FormData) =>
    request<T>(path, { method: 'POST', formData }),
  /** Download a binary/file endpoint and trigger a browser save dialog. */
  async download(path: string, fallbackName: string, query?: Record<string, QueryValue>) {
    const token = tokenStore.access;
    const response = await fetch(buildUrl(path, query), {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!response.ok) throw await parseError(response);
    const blob = await response.blob();
    const disposition = response.headers.get('content-disposition') ?? '';
    const match = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition);
    const filename = match?.[1] ? decodeURIComponent(match[1]) : fallbackName;
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  },
};

export interface PageResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

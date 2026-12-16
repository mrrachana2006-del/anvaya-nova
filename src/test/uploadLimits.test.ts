/**
 * PERF-06: client-side pre-flight upload limit.
 *
 * These checks are UX only; the backend middleware is the security boundary.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';

describe('upload limit pre-flight', () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.resetModules();
  });

  it('falls back to the 8 MB default when VITE_MAX_UPLOAD_BYTES is unset', async () => {
    vi.stubEnv('VITE_MAX_UPLOAD_BYTES', '');
    vi.resetModules();
    const { MAX_UPLOAD_BYTES, MAX_UPLOAD_MB } = await import('../lib/uploadLimits');
    expect(MAX_UPLOAD_BYTES).toBe(8 * 1024 * 1024);
    expect(MAX_UPLOAD_MB).toBe(8);
  });

  it('honours the configured VITE_MAX_UPLOAD_BYTES', async () => {
    vi.stubEnv('VITE_MAX_UPLOAD_BYTES', String(2 * 1024 * 1024));
    vi.resetModules();
    const { MAX_UPLOAD_BYTES, MAX_UPLOAD_MB } = await import('../lib/uploadLimits');
    expect(MAX_UPLOAD_BYTES).toBe(2 * 1024 * 1024);
    expect(MAX_UPLOAD_MB).toBe(2);
  });

  it('reports a clear message only when the file is too large', async () => {
    vi.stubEnv('VITE_MAX_UPLOAD_BYTES', String(2 * 1024 * 1024));
    vi.resetModules();
    const { uploadSizeError } = await import('../lib/uploadLimits');
    expect(uploadSizeError(2 * 1024 * 1024, 'ok.jpg')).toBeNull();
    expect(uploadSizeError(2 * 1024 * 1024 + 1, 'big.jpg')).toBe(
      'File "big.jpg" exceeds the 2 MB upload limit.',
    );
  });
});

/**
 * Client-side upload limit mirror for pre-flight UX only.
 *
 * This is NOT a security boundary: the backend ASGI middleware enforces
 * `MAX_UPLOAD_BYTES` before multipart parsing. Keep this value in sync with the
 * backend configuration (`VITE_MAX_UPLOAD_BYTES` should equal `MAX_UPLOAD_BYTES`).
 */
const configuredLimit = Number(import.meta.env.VITE_MAX_UPLOAD_BYTES);
const DEFAULT_MAX_UPLOAD_BYTES = 8 * 1024 * 1024;

export const MAX_UPLOAD_BYTES =
  Number.isFinite(configuredLimit) && configuredLimit > 0
    ? configuredLimit
    : DEFAULT_MAX_UPLOAD_BYTES;

export const MAX_UPLOAD_MB = Math.round(MAX_UPLOAD_BYTES / (1024 * 1024));

/** Returns a user-facing message when `sizeBytes` exceeds the configured limit. */
export function uploadSizeError(sizeBytes: number, name?: string): string | null {
  if (sizeBytes <= MAX_UPLOAD_BYTES) return null;
  const subject = name ? `File "${name}"` : 'File';
  return `${subject} exceeds the ${MAX_UPLOAD_MB} MB upload limit.`;
}

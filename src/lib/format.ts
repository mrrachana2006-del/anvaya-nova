/**
 * Display formatters.
 *
 * Every helper here is deterministic and locale-pinned to `en-IN` so a price rendered in a table,
 * a PDF and a tooltip always agree. `null`/`undefined` always render as an em dash rather than
 * "0", because a missing market price is *unknown*, not zero.
 */

export const EM_DASH = '—';

const inrFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
});

const inrPreciseFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const numberFormatter = new Intl.NumberFormat('en-IN');

const decimalFormatter = new Intl.NumberFormat('en-IN', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function isMissing(value: unknown): boolean {
  return value === null || value === undefined || (typeof value === 'number' && Number.isNaN(value));
}

/** ₹1,23,456 — for totals, contract values and settlement amounts. */
export function inr(value: number | null | undefined): string {
  if (isMissing(value)) return EM_DASH;
  return inrFormatter.format(value as number);
}

/** ₹24.50 — for per-kilogram prices where paise matter. */
export function inrPrecise(value: number | null | undefined): string {
  if (isMissing(value)) return EM_DASH;
  return inrPreciseFormatter.format(value as number);
}

/** ₹24.50/kg — the canonical price display in market and offer tables. */
export function inrPerKg(value: number | null | undefined): string {
  if (isMissing(value)) return EM_DASH;
  return `${inrPrecise(value)}/kg`;
}

/** 1,23,456 — plain Indian-grouped number. */
export function num(value: number | null | undefined, fallback = EM_DASH): string {
  if (isMissing(value)) return fallback;
  return numberFormatter.format(value as number);
}

/** 24.50 — two-decimal number, used for averages and indices. */
export function decimal(value: number | null | undefined, digits = 2): string {
  if (isMissing(value)) return EM_DASH;
  if (digits === 2) return decimalFormatter.format(value as number);
  return new Intl.NumberFormat('en-IN', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value as number);
}

/** 1.2 t / 350 kg — weights are stored in kg, displayed in the most readable unit. */
export function weight(kg: number | null | undefined): string {
  if (isMissing(kg)) return EM_DASH;
  const value = kg as number;
  if (Math.abs(value) >= 1000) {
    return `${decimal(value / 1000, 2)} t`;
  }
  return `${num(Math.round(value))} kg`;
}

/** 82% or 82.4% depending on `digits`. */
export function percent(value: number | null | undefined, digits = 0): string {
  if (isMissing(value)) return EM_DASH;
  return `${decimal(value, digits)}%`;
}

/** Signed percentage change, e.g. +4.2% / −1.8%. Never hides the sign. */
export function signedPercent(value: number | null | undefined, digits = 1): string {
  if (isMissing(value)) return EM_DASH;
  const v = value as number;
  const sign = v > 0 ? '+' : v < 0 ? '−' : '';
  return `${sign}${decimal(Math.abs(v), digits)}%`;
}

/** 15 Nov 2026 */
export function dateLabel(value: string | Date | null | undefined): string {
  const date = toDate(value);
  if (!date) return EM_DASH;
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(date);
}

/** 15 Nov 2026, 6:09 pm */
export function dateTimeLabel(value: string | Date | null | undefined): string {
  const date = toDate(value);
  if (!date) return EM_DASH;
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  }).format(date);
}

/** 09:41 */
export function timeLabel(value: string | Date | null | undefined): string {
  const date = toDate(value);
  if (!date) return EM_DASH;
  return new Intl.DateTimeFormat('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(date);
}

const RELATIVE_STEPS: Array<[Intl.RelativeTimeFormatUnit, number]> = [
  ['year', 365 * 24 * 60 * 60 * 1000],
  ['month', 30 * 24 * 60 * 60 * 1000],
  ['day', 24 * 60 * 60 * 1000],
  ['hour', 60 * 60 * 1000],
  ['minute', 60 * 1000],
];

const relativeFormatter = new Intl.RelativeTimeFormat('en-IN', { numeric: 'auto' });

/** "3 days ago". Falls back to an absolute date beyond a year. */
export function relativeTime(value: string | Date | null | undefined): string {
  const date = toDate(value);
  if (!date) return EM_DASH;
  const diff = date.getTime() - Date.now();
  const abs = Math.abs(diff);
  for (const [unit, ms] of RELATIVE_STEPS) {
    if (abs >= ms) {
      return relativeFormatter.format(Math.round(diff / ms), unit);
    }
  }
  return 'just now';
}

/** A short label for a duration in days: "12 days", "1 day". */
export function daysLabel(days: number | null | undefined): string {
  if (isMissing(days)) return EM_DASH;
  const value = days as number;
  return `${decimal(value, Number.isInteger(value) ? 0 : 1)} ${value === 1 ? 'day' : 'days'}`;
}

function toDate(value: string | Date | null | undefined): Date | null {
  if (!value) return null;
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

/** `snake_case` → `Sentence case`. Used for enum values that arrive from the API. */
export function humanize(value: string | null | undefined): string {
  if (!value) return EM_DASH;
  const text = value.replace(/[_-]+/g, ' ').trim().toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** `Ravi Kumar` → `RK` */
export function initials(name: string | null | undefined): string {
  if (!name) return '?';
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return '?';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

/** Truncate long strings for table cells without cutting mid-word where avoidable. */
export function truncate(value: string | null | undefined, max = 48): string {
  if (!value) return EM_DASH;
  if (value.length <= max) return value;
  const slice = value.slice(0, max - 1);
  const lastSpace = slice.lastIndexOf(' ');
  return `${(lastSpace > max * 0.6 ? slice.slice(0, lastSpace) : slice).trimEnd()}…`;
}

/** Tailwind class joiner without pulling in `clsx` at every call site. */
export function cx(...values: Array<string | false | null | undefined>): string {
  return values.filter(Boolean).join(' ');
}

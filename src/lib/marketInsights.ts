import type { MarketPriceItem } from '../services/api';

/**
 * Small, pure helpers for reading official Agmarknet observations.
 *
 * The API stores dates in more than one shape (`yyyy-mm-dd` and `dd/mm/yyyy`). Everything here
 * normalises first so a table, a sort and a freshness badge can never disagree.
 */

export interface DistrictPriceSummary {
  district: string;
  markets: string[];
  marketCount: number;
  minModalPrice: number;
  maxModalPrice: number;
  averageModalPrice: number;
  minPrice: number;
  maxPrice: number;
  arrivalsQtl: number;
  observationDate: string;
  recordCount: number;
}

export interface ModalPriceRange {
  minPerKg: number;
  maxPerKg: number;
  midPerKg: number;
  marketCount: number;
  districtCount: number;
}

/** Convert `dd/mm/yyyy` or a full ISO timestamp to `yyyy-mm-dd`; leave unknown values untouched. */
export function normaliseObservationDate(value: string | null | undefined): string {
  const raw = (value ?? '').trim();
  if (!raw) return '';
  const dmy = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(raw);
  if (dmy) {
    const day = dmy[1].padStart(2, '0');
    const month = dmy[2].padStart(2, '0');
    return `${dmy[3]}-${month}-${day}`;
  }
  return raw.slice(0, 10);
}

/** 14 Dec 2026 */
export function observationDateLabel(value: string | null | undefined): string {
  const iso = normaliseObservationDate(value);
  if (!iso) return '—';
  const date = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(date);
}

/** Whole days between an observation date and today (local calendar days). */
export function observationAgeDays(
  value: string | null | undefined,
  today: Date = new Date(),
): number | null {
  const iso = normaliseObservationDate(value);
  if (!iso) return null;
  const observed = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(observed.getTime())) return null;
  const end = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const start = new Date(observed.getFullYear(), observed.getMonth(), observed.getDate());
  return Math.round((end.getTime() - start.getTime()) / 86_400_000);
}

/** The newest observation date present in a set of official rows. */
export function latestObservationDate(rows: MarketPriceItem[]): string | null {
  let latest: string | null = null;
  for (const row of rows) {
    const iso = normaliseObservationDate(row.arrival_date);
    if (iso && (!latest || iso > latest)) latest = iso;
  }
  return latest;
}

/** Rows that share the newest observation date. Older quotes are deliberately excluded. */
export function rowsOnLatestDate(rows: MarketPriceItem[]): MarketPriceItem[] {
  const latest = latestObservationDate(rows);
  if (!latest) return [];
  return rows.filter((row) => normaliseObservationDate(row.arrival_date) === latest);
}

/** Latest row per market, keeping each market's own newest date. */
export function latestRowPerMarket(rows: MarketPriceItem[]): MarketPriceItem[] {
  const byMarket = new Map<string, MarketPriceItem>();
  for (const row of rows) {
    const key = `${row.state}|${row.district}|${row.market}`;
    const existing = byMarket.get(key);
    if (
      !existing ||
      normaliseObservationDate(row.arrival_date) > normaliseObservationDate(existing.arrival_date)
    ) {
      byMarket.set(key, row);
    }
  }
  return Array.from(byMarket.values());
}

/** Aggregate rows into district-level summaries. Each district appears at most once. */
export function summariseByDistrict(rows: MarketPriceItem[]): DistrictPriceSummary[] {
  const groups = new Map<string, MarketPriceItem[]>();
  for (const row of rows) {
    const district = row.district || 'Unknown district';
    const bucket = groups.get(district);
    if (bucket) bucket.push(row);
    else groups.set(district, [row]);
  }

  return Array.from(groups.entries())
    .map(([district, districtRows]) => {
      const modals = districtRows.map((row) => row.modal_price).filter((value) => value > 0);
      const mins = districtRows.map((row) => row.min_price).filter((value) => value > 0);
      const maxs = districtRows.map((row) => row.max_price).filter((value) => value > 0);
      const markets = Array.from(new Set(districtRows.map((row) => row.market))).sort();
      const observationDate = districtRows
        .map((row) => normaliseObservationDate(row.arrival_date))
        .sort()
        .reverse()[0] ?? '';
      return {
        district,
        markets,
        marketCount: markets.length,
        minModalPrice: modals.length ? Math.min(...modals) : 0,
        maxModalPrice: modals.length ? Math.max(...modals) : 0,
        averageModalPrice: modals.length
          ? Math.round(modals.reduce((total, value) => total + value, 0) / modals.length)
          : 0,
        minPrice: mins.length ? Math.min(...mins) : 0,
        maxPrice: maxs.length ? Math.max(...maxs) : 0,
        arrivalsQtl: districtRows.reduce((total, row) => total + (row.arrivals_qtl || 0), 0),
        observationDate,
        recordCount: districtRows.length,
      };
    })
    .sort((a, b) => a.district.localeCompare(b.district));
}

/** Modal-price range across the supplied rows, converted from ₹/quintal to ₹/kg. */
export function modalPriceRangePerKg(rows: MarketPriceItem[]): ModalPriceRange | null {
  const modals = rows.map((row) => row.modal_price).filter((value) => value > 0);
  if (!modals.length) return null;
  const min = Math.min(...modals) / 100;
  const max = Math.max(...modals) / 100;
  return {
    minPerKg: min,
    maxPerKg: max,
    midPerKg: (min + max) / 2,
    marketCount: new Set(rows.map((row) => row.market)).size,
    districtCount: new Set(rows.map((row) => row.district)).size,
  };
}

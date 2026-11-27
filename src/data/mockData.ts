/**
 * Demonstration-only lot data.
 *
 * These values are NOT real farmer records. They exist only to keep the UI usable
 * when no produce listing has been created yet. Every consumer must label them
 * "DEMONSTRATION DATA" and prefer real listings from /listings/mine when available.
 */
import { LotInfo } from './types';

export const DEMO_LOT: LotInfo = {
  id: 'DEMO',
  name: 'DEMONSTRATION LOT — not a real harvest',
  weightKg: 0,
  harvestDate: '',
  location: 'Demonstration only',
  status: 'DEMONSTRATION',
  calibrated: false,
  freshnessScore: 0,
  gradeA: 0,
  gradeB: 0,
  gradeC: 0,
  culls: 0,
};

export const DEMO_AVAILABLE_LOTS: LotInfo[] = [DEMO_LOT];

// Fabricated mandi benchmarks, institutional buyers, and recent activities have been removed.
// Use the real /market/prices, /industries, and notifications endpoints instead.
export const MANDI_BENCHMARKS: never[] = [];
export const INSTITUTIONAL_BUYERS: never[] = [];
export const RECENT_ACTIVITIES: { id: string; title: string; timestamp: string; description: string }[] = [];

// Backwards-compatible aliases (deprecated; prefer the DEMO_* names).
export const CURRENT_LOT = DEMO_LOT;
export const AVAILABLE_LOTS = DEMO_AVAILABLE_LOTS;

/** Phase 1 provenance statuses and display helpers. */

export type ProvenanceStatus =
  | 'VERIFIED_OFFICIAL'
  | 'VERIFIED_RESEARCH'
  | 'REAL_TIME'
  | 'LATEST_AVAILABLE'
  | 'FARMER_ENTERED'
  | 'USER_ENTERED'
  | 'EXPERT_VERIFIED'
  | 'ESTIMATE'
  | 'DEMONSTRATION'
  | 'PENDING_VERIFICATION'
  | 'STALE';

export const PROVENANCE_STATUSES: ProvenanceStatus[] = [
  'VERIFIED_OFFICIAL', 'VERIFIED_RESEARCH', 'REAL_TIME', 'LATEST_AVAILABLE',
  'FARMER_ENTERED', 'USER_ENTERED', 'EXPERT_VERIFIED', 'ESTIMATE',
  'DEMONSTRATION', 'PENDING_VERIFICATION', 'STALE',
];

const LABELS: Record<ProvenanceStatus, string> = {
  VERIFIED_OFFICIAL: 'Verified official',
  VERIFIED_RESEARCH: 'Verified research',
  REAL_TIME: 'Real-time',
  LATEST_AVAILABLE: 'Latest available',
  FARMER_ENTERED: 'Farmer entered',
  USER_ENTERED: 'User entered',
  EXPERT_VERIFIED: 'Expert verified',
  ESTIMATE: 'Estimate',
  DEMONSTRATION: 'Demonstration',
  PENDING_VERIFICATION: 'Pending verification',
  STALE: 'Stale',
};

const TONES: Record<ProvenanceStatus, 'live' | 'neutral' | 'warn'> = {
  VERIFIED_OFFICIAL: 'live',
  VERIFIED_RESEARCH: 'live',
  REAL_TIME: 'live',
  LATEST_AVAILABLE: 'neutral',
  FARMER_ENTERED: 'neutral',
  USER_ENTERED: 'neutral',
  EXPERT_VERIFIED: 'live',
  ESTIMATE: 'neutral',
  DEMONSTRATION: 'warn',
  PENDING_VERIFICATION: 'warn',
  STALE: 'warn',
};

export function provenanceLabel(status: string): string {
  return LABELS[status as ProvenanceStatus] ?? status;
}

export function provenanceTone(status: string): 'live' | 'neutral' | 'warn' {
  return TONES[status as ProvenanceStatus] ?? 'warn';
}

export function formatDate(value?: string | null): string {
  if (!value) return 'â€”';
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? value : d.toLocaleDateString('en-IN');
}

export interface ProvenanceMetadata {
  source_name?: string | null;
  source_url?: string | null;
  source_reference?: string | null;
  observed_at?: string | null;
  retrieved_at?: string | null;
  last_verified_at?: string | null;
  verification_status: string;
  data_origin?: string | null;
  notes?: string | null;
}

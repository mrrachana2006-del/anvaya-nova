import { describe, expect, it } from 'vitest';
import {
  PROVENANCE_STATUSES,
  formatDate,
  provenanceLabel,
  provenanceTone,
} from '../lib/provenance';

describe('provenance helpers', () => {
  it('defines all 11 statuses', () => {
    expect(PROVENANCE_STATUSES).toHaveLength(11);
    expect(PROVENANCE_STATUSES).toContain('DEMONSTRATION');
    expect(PROVENANCE_STATUSES).toContain('STALE');
  });

  it('labels and tones statuses', () => {
    expect(provenanceLabel('VERIFIED_OFFICIAL')).toBe('Verified official');
    expect(provenanceTone('DEMONSTRATION')).toBe('warn');
    expect(provenanceTone('STALE')).toBe('warn');
    expect(provenanceTone('VERIFIED_RESEARCH')).toBe('live');
    expect(provenanceTone('UNKNOWN')).toBe('warn');
  });

  it('formats dates honestly', () => {
    expect(formatDate(null)).toBe('â€”');
    expect(formatDate('not-a-date')).toBe('not-a-date');
  });
});

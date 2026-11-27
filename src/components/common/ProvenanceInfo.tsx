import React from 'react';
import { Badge } from './Badge';
import {
  formatDate,
  provenanceLabel,
  provenanceTone,
  type ProvenanceMetadata,
} from '../../lib/provenance';

interface ProvenanceInfoProps {
  metadata: ProvenanceMetadata;
  /** Show source/date details inline; disable for compact badges. */
  detailed?: boolean;
}

/** Reusable provenance/status display (Phase 1). */
export const ProvenanceInfo: React.FC<ProvenanceInfoProps> = ({ metadata, detailed = true }) => {
  const tone = provenanceTone(metadata.verification_status);
  const variant = tone === 'live' ? 'green' : tone === 'warn' ? 'amber' : 'neutral';
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <Badge variant={variant} size="xs">{provenanceLabel(metadata.verification_status)}</Badge>
      {detailed && metadata.source_name && (
        <span className="text-[10.5px] text-[#4F7360]">Source: {metadata.source_name}</span>
      )}
      {detailed && metadata.observed_at && (
        <span className="text-[10.5px] text-[#4F7360]">Observed: {formatDate(metadata.observed_at)}</span>
      )}
      {detailed && metadata.last_verified_at && (
        <span className="text-[10.5px] text-[#4F7360]">Verified: {formatDate(metadata.last_verified_at)}</span>
      )}
      {metadata.verification_status === 'DEMONSTRATION' && (
        <Badge variant="amber" size="xs">DEMONSTRATION DATA</Badge>
      )}
      {metadata.verification_status === 'STALE' && (
        <span className="text-[10.5px] text-[#92400E]">Historical observation â€” not current</span>
      )}
      {metadata.verification_status === 'ESTIMATE' && (
        <span className="text-[10.5px] text-[#4F7360]">Estimate based on stated assumptions</span>
      )}
    </span>
  );
};

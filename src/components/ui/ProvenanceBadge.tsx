import React from 'react';
import { BadgeCheck, Clock3, Database, FlaskConical, Radio, ShieldAlert } from 'lucide-react';
import { cx } from '../../lib/format';

/**
 * Provenance vocabulary shared by the whole app.
 *
 * The rule this component enforces: the user can always tell where a number came from. Anything
 * that is not a real observation is visibly marked — never blended into live analytics.
 */
export type Provenance =
  | 'LIVE'
  | 'DELAYED'
  | 'HISTORICAL'
  | 'CACHED'
  | 'DEMONSTRATION'
  | 'ESTIMATE'
  | 'PENDING_VERIFICATION'
  | 'VERIFIED'
  | 'MODEL_UNAVAILABLE';

interface ProvenanceStyle {
  label: string;
  description: string;
  className: string;
  icon: React.ReactNode;
}

const STYLES: Record<Provenance, ProvenanceStyle> = {
  LIVE: {
    label: 'Live',
    description: 'Fetched directly from the official source during this session.',
    className: 'bg-[#E7F6ED] text-[#0A6B38] border-[#B9E4C9]',
    icon: <Radio className="h-3 w-3" aria-hidden />,
  },
  DELAYED: {
    label: 'Delayed',
    description: 'Official data published with the source’s normal reporting lag.',
    className: 'bg-[#E0F2FE] text-[#075985] border-[#BAE6FD]',
    icon: <Clock3 className="h-3 w-3" aria-hidden />,
  },
  HISTORICAL: {
    label: 'Historical',
    description: 'A past observation, kept for trend analysis. Not the current price.',
    className: 'bg-[#EEF2F6] text-[#374B5C] border-[#D8E1E9]',
    icon: <Database className="h-3 w-3" aria-hidden />,
  },
  CACHED: {
    label: 'Cached',
    description: 'Served from the last successful ingestion run, not re-fetched now.',
    className: 'bg-[#F3F4F6] text-[#4B5563] border-[#DDE0E5]',
    icon: <Database className="h-3 w-3" aria-hidden />,
  },
  DEMONSTRATION: {
    label: 'Demonstration',
    description:
      'Synthetic sample data for interface demonstration only. Never used for real trading decisions.',
    className: 'bg-[#FEF3C7] text-[#92400E] border-[#FCD34D]',
    icon: <FlaskConical className="h-3 w-3" aria-hidden />,
  },
  ESTIMATE: {
    label: 'Estimate',
    description: 'Calculated from the assumptions shown on screen, not a quoted market rate.',
    className: 'bg-[#F5F3FF] text-[#5B21B6] border-[#DDD6FE]',
    icon: <FlaskConical className="h-3 w-3" aria-hidden />,
  },
  PENDING_VERIFICATION: {
    label: 'Pending verification',
    description:
      'Included in the crop library but not yet checked against the primary source document.',
    className: 'bg-[#FFFBEB] text-[#92400E] border-[#FDE68A]',
    icon: <ShieldAlert className="h-3 w-3" aria-hidden />,
  },
  VERIFIED: {
    label: 'Verified',
    description: 'Checked against the named primary source and recorded in the provenance ledger.',
    className: 'bg-[#E7F6ED] text-[#0A6B38] border-[#B9E4C9]',
    icon: <BadgeCheck className="h-3 w-3" aria-hidden />,
  },
  MODEL_UNAVAILABLE: {
    label: 'No model',
    description:
      'No trained weights exist for this crop. Any grade shown is farmer-declared, not AI-measured.',
    className: 'bg-[#FEE2E2] text-[#991B1B] border-[#FECACA]',
    icon: <ShieldAlert className="h-3 w-3" aria-hidden />,
  },
};

export interface ProvenanceBadgeProps {
  provenance: Provenance;
  /** Overrides the default label, e.g. a specific source date. */
  label?: string;
  showIcon?: boolean;
  size?: 'xs' | 'sm';
  className?: string;
  /** Hide the explanatory tooltip for dense table cells. */
  hideTooltip?: boolean;
}

export const ProvenanceBadge: React.FC<ProvenanceBadgeProps> = ({
  provenance,
  label,
  showIcon = true,
  size = 'xs',
  className,
  hideTooltip = false,
}) => {
  const style = STYLES[provenance] ?? STYLES.CACHED;
  return (
    <span
      title={hideTooltip ? undefined : style.description}
      className={cx(
        'inline-flex items-center gap-1 whitespace-nowrap rounded-full border font-bold uppercase tracking-wide',
        size === 'xs' ? 'px-1.5 py-0.5 text-[9.5px]' : 'px-2 py-0.5 text-[10.5px]',
        style.className,
        className,
      )}
    >
      {showIcon && style.icon}
      {label ?? style.label}
    </span>
  );
};

/** Small inline data-authorship line for footers: "Source: … · collected …". */
export const SourceLine: React.FC<{
  source?: React.ReactNode;
  collectedAt?: React.ReactNode;
  note?: React.ReactNode;
  className?: string;
}> = ({ source, collectedAt, note, className }) => {
  if (!source && !collectedAt && !note) return null;
  return (
    <p className={cx('text-[10.5px] leading-relaxed text-[#6B8577]', className)}>
      {source && (
        <>
          Source: <span className="font-semibold text-[#476B58]">{source}</span>
        </>
      )}
      {source && (collectedAt || note) && <span aria-hidden> · </span>}
      {collectedAt && <>Collected: {collectedAt}</>}
      {collectedAt && note && <span aria-hidden> · </span>}
      {note}
    </p>
  );
};

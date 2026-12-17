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
  | 'MODEL_UNAVAILABLE'
  | 'SIMULATED_DATA'
  | 'REAL_DATA';

interface ProvenanceStyle {
  label: string;
  description: string;
  bg: string;
  text: string;
  border: string;
  dotColor: string;
  icon: React.ReactNode;
}

const STYLES: Record<Provenance, ProvenanceStyle> = {
  LIVE: {
    label: 'LIVE',
    description: 'Fetched directly from the official source during this session.',
    bg: '#ECFDF5',
    text: '#059669',
    border: '#A7F3D0',
    dotColor: '#059669',
    icon: <Radio className="h-3 w-3" aria-hidden />,
  },
  DELAYED: {
    label: 'DELAYED',
    description: 'Official data published with the source\'s normal reporting lag.',
    bg: '#EFF6FF',
    text: '#2563EB',
    border: '#BFDBFE',
    dotColor: '#2563EB',
    icon: <Clock3 className="h-3 w-3" aria-hidden />,
  },
  HISTORICAL: {
    label: 'HISTORICAL',
    description: 'A past observation, kept for trend analysis. Not the current price.',
    bg: '#F1F5F9',
    text: '#475569',
    border: '#E2E8F0',
    dotColor: '#475569',
    icon: <Database className="h-3 w-3" aria-hidden />,
  },
  CACHED: {
    label: 'CACHED',
    description: 'Served from the last successful ingestion run, not re-fetched now.',
    bg: '#F3F4F6',
    text: '#6B7280',
    border: '#E5E7EB',
    dotColor: '#6B7280',
    icon: <Database className="h-3 w-3" aria-hidden />,
  },
  DEMONSTRATION: {
    label: 'DEMONSTRATION',
    description: 'Synthetic sample data for interface demonstration only. Never used for real trading decisions.',
    bg: '#FEF3C7',
    text: '#D97706',
    border: '#FDE68A',
    dotColor: '#D97706',
    icon: <FlaskConical className="h-3 w-3" aria-hidden />,
  },
  ESTIMATE: {
    label: 'ESTIMATE',
    description: 'Calculated from the assumptions shown on screen, not a quoted market rate.',
    bg: '#F5F3FF',
    text: '#7C3AED',
    border: '#DDD6FE',
    dotColor: '#7C3AED',
    icon: <FlaskConical className="h-3 w-3" aria-hidden />,
  },
  PENDING_VERIFICATION: {
    label: 'PENDING VERIFICATION',
    description: 'Included in the crop library but not yet checked against the primary source document.',
    bg: '#FEF3C7',
    text: '#D97706',
    border: '#FDE68A',
    dotColor: '#D97706',
    icon: <ShieldAlert className="h-3 w-3" aria-hidden />,
  },
  VERIFIED: {
    label: 'VERIFIED',
    description: 'Checked against the named primary source and recorded in the provenance ledger.',
    bg: '#ECFDF5',
    text: '#059669',
    border: '#A7F3D0',
    dotColor: '#059669',
    icon: <BadgeCheck className="h-3 w-3" aria-hidden />,
  },
  MODEL_UNAVAILABLE: {
    label: 'NO MODEL',
    description: 'No trained weights exist for this crop. Any grade shown is farmer-declared, not AI-measured.',
    bg: '#FEF2F2',
    text: '#E11D48',
    border: '#FECACA',
    dotColor: '#E11D48',
    icon: <ShieldAlert className="h-3 w-3" aria-hidden />,
  },
  SIMULATED_DATA: {
    label: 'SIMULATED DATA',
    description: 'Synthetic sample data for interface demonstration only. Not real farm data.',
    bg: '#FEF3C7',
    text: '#D97706',
    border: '#FDE68A',
    dotColor: '#D97706',
    icon: <FlaskConical className="h-3 w-3" aria-hidden />,
  },
  REAL_DATA: {
    label: 'REAL DATA',
    description: 'Data from your actual account and farm records.',
    bg: '#ECFDF5',
    text: '#059669',
    border: '#A7F3D0',
    dotColor: '#059669',
    icon: <BadgeCheck className="h-3 w-3" aria-hidden />,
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
        `bg-${style.bg.replace('#', '')} text-${style.text.replace('#', '')} border-${style.border.replace('#', '')}`,
        className,
      )}
      style={{ backgroundColor: style.bg, color: style.text, borderColor: style.border }}
    >
      {showIcon && (
        <span className="flex items-center justify-center" style={{ color: style.dotColor }}>
          {style.icon}
        </span>
      )}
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
    <p className={cx('text-[10.5px] leading-relaxed text-slate-500', className)}>
      {source && (
        <>
          Source: <span className="font-semibold text-slate-700">{source}</span>
        </>
      )}
      {source && (collectedAt || note) && <span aria-hidden> · </span>}
      {collectedAt && <>Collected: {collectedAt}</>}
      {collectedAt && note && <span aria-hidden> · </span>}
      {note}
    </p>
  );
};

/** Status badge for non-provenance states (e.g., contract status, listing status) */
export type StatusBadgeTone = 'success' | 'warning' | 'danger' | 'info' | 'neutral';

export interface StatusBadgeProps {
  children: React.ReactNode;
  tone?: StatusBadgeTone;
  dot?: boolean;
  className?: string;
  size?: 'xs' | 'sm';
}

const STATUS_STYLES: Record<StatusBadgeTone, { bg: string; text: string; border: string; dot: string }> = {
  success: { bg: '#ECFDF5', text: '#059669', border: '#A7F3D0', dot: '#059669' },
  warning: { bg: '#FEF3C7', text: '#D97706', border: '#FDE68A', dot: '#D97706' },
  danger: { bg: '#FEF2F2', text: '#E11D48', border: '#FECACA', dot: '#E11D48' },
  info: { bg: '#EEF2FF', text: '#3730A3', border: '#C7D2FE', dot: '#4338CA' },
  neutral: { bg: '#F3F4F6', text: '#6B7280', border: '#E5E7EB', dot: '#9CA3AF' },
};

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  children,
  tone = 'neutral',
  dot = true,
  className,
  size = 'xs',
}) => {
  const style = STATUS_STYLES[tone];
  return (
    <span
      className={cx(
        'inline-flex items-center gap-1 whitespace-nowrap rounded-full border font-bold uppercase tracking-wide',
        size === 'xs' ? 'px-1.5 py-0.5 text-[9.5px]' : 'px-2 py-0.5 text-[10.5px]',
        className,
      )}
      style={{ backgroundColor: style.bg, color: style.text, borderColor: style.border }}
    >
      {dot && <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: style.dot }} />}
      {children}
    </span>
  );
};
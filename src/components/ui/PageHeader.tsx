import React from 'react';
import { cx } from '../../lib/format';

export interface PageHeaderProps {
  title: string;
  subtitle?: React.ReactNode;
  eyebrow?: string;
  icon?: React.ReactNode;
  actions?: React.ReactNode;
  /** Extra line under the subtitle: badges, breadcrumbs, provenance chips. */
  meta?: React.ReactNode;
  className?: string;
}

/**
 * The single page-title treatment. Every route uses this so headings, spacing and action
 * alignment never drift between modules.
 */
export const PageHeader: React.FC<PageHeaderProps> = ({
  title,
  subtitle,
  eyebrow,
  icon,
  actions,
  meta,
  className,
}) => (
  <header className={cx('mb-6', className)}>
    <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
      <div className="flex min-w-0 items-start gap-3.5">
        {icon && (
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-[#4338CA]">
            {icon}
          </span>
        )}
        <div className="min-w-0">
          {eyebrow && (
            <p className="mb-1 text-[10.5px] font-extrabold uppercase tracking-[0.14em] text-slate-500">
              {eyebrow}
            </p>
          )}
          <h1 className="text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">
            {title}
          </h1>
          {subtitle && (
            <p className="mt-1 max-w-2xl text-xs leading-relaxed text-slate-500 sm:text-[13px]">
              {subtitle}
            </p>
          )}
        </div>
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
    {meta && <div className="mt-3 flex flex-wrap items-center gap-2">{meta}</div>}
  </header>
);

export interface StatCardProps {
  label: string;
  value: React.ReactNode;
  delta?: React.ReactNode;
  hint?: React.ReactNode;
  icon?: React.ReactNode;
  tone?: 'default' | 'positive' | 'warning' | 'danger';
  className?: string;
}

const STAT_TONES: Record<NonNullable<StatCardProps['tone']>, { bg: string; text: string; iconBg: string; iconText: string }> = {
  default: { bg: 'white', text: 'text-slate-700', iconBg: '#EEF2FF', iconText: '#3730A3' },
  positive: { bg: 'white', text: 'text-slate-700', iconBg: '#ECFDF5', iconText: '#059669' },
  warning: { bg: 'white', text: 'text-slate-700', iconBg: '#FEF3C7', iconText: '#D97706' },
  danger: { bg: 'white', text: 'text-slate-700', iconBg: '#FEF2F2', iconText: '#E11D48' },
};

export const StatCard: React.FC<StatCardProps> = ({
  label,
  value,
  delta,
  hint,
  icon,
  tone = 'default',
  className,
}) => {
  const colors = STAT_TONES[tone];
  return (
    <div className={cx('rounded-[8px] border border-slate-200 bg-white p-4 shadow-card', className)}>
      <div className="flex items-start justify-between gap-2">
        <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">{label}</p>
        {icon && (
          <span className="flex h-8 w-8 items-center justify-center rounded-lg" style={{ backgroundColor: colors.iconBg, color: colors.iconText }}>
            {icon}
          </span>
        )}
      </div>
      <p className="mt-2 text-xl font-extrabold tracking-tight text-slate-900 tabular-nums">{value}</p>
      <div className="mt-1 flex items-center gap-2 text-[11px]">
        {delta && <span className="font-bold">{delta}</span>}
        {hint && <span className="text-slate-500">{hint}</span>}
      </div>
    </div>
  );
};

/** Hero metric card with indigo gradient background for main KPI */
export interface HeroMetricCardProps {
  label: string;
  value: React.ReactNode;
  delta?: React.ReactNode;
  hint?: React.ReactNode;
  icon?: React.ReactNode;
  provenance?: React.ReactNode;
  className?: string;
}

export const HeroMetricCard: React.FC<HeroMetricCardProps> = ({
  label,
  value,
  delta,
  hint,
  icon,
  provenance,
  className,
}) => (
  <div className={cx('rounded-[8px] border border-slate-200 p-5 shadow-card relative overflow-hidden', className)}>
    {/* Indigo gradient background */}
    <div className="absolute inset-0 bg-gradient-to-br from-[#4338CA] to-[#3730A3] opacity-95" />
    <div className="relative space-y-3">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <span className="text-[10.5px] font-extrabold uppercase tracking-wider text-indigo-100">
            {label}
          </span>
          {provenance && provenance}
        </div>
        {icon && (
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/20 text-white">
            {icon}
          </span>
        )}
      </div>
      <div>
        <p className="text-3xl font-extrabold tracking-tight text-white tabular-nums">{value}</p>
        {delta && <p className="mt-1 text-sm font-semibold text-indigo-100">{delta}</p>}
        {hint && <p className="mt-1 text-sm text-indigo-200">{hint}</p>}
      </div>
    </div>
  </div>
);
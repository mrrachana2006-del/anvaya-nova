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
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border border-[#CEE5D8] bg-[#E6F5ED] text-[#0D472B]">
            {icon}
          </span>
        )}
        <div className="min-w-0">
          {eyebrow && (
            <p className="mb-1 text-[10.5px] font-extrabold uppercase tracking-[0.14em] text-[#4F8B68]">
              {eyebrow}
            </p>
          )}
          <h1 className="text-xl font-extrabold tracking-tight text-[#0B3D23] sm:text-2xl">
            {title}
          </h1>
          {subtitle && (
            <p className="mt-1 max-w-2xl text-xs leading-relaxed text-[#527663] sm:text-[13px]">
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

const STAT_TONES: Record<NonNullable<StatCardProps['tone']>, string> = {
  default: 'text-[#0D472B] bg-[#EAF2ED]',
  positive: 'text-[#0F8A4C] bg-[#E7F6ED]',
  warning: 'text-[#B45309] bg-[#FEF3C7]',
  danger: 'text-[#B91C1C] bg-[#FEE2E2]',
};

export const StatCard: React.FC<StatCardProps> = ({
  label,
  value,
  delta,
  hint,
  icon,
  tone = 'default',
  className,
}) => (
  <div className={cx('rounded-2xl border border-[#DFEBE3] bg-white p-4 shadow-soft', className)}>
    <div className="flex items-start justify-between gap-2">
      <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#5B7C6B]">{label}</p>
      {icon && (
        <span className={cx('flex h-8 w-8 items-center justify-center rounded-lg', STAT_TONES[tone])}>
          {icon}
        </span>
      )}
    </div>
    <p className="mt-2 text-xl font-extrabold tracking-tight text-[#0B3D23]">{value}</p>
    <div className="mt-1 flex items-center gap-2 text-[11px]">
      {delta && <span className="font-bold">{delta}</span>}
      {hint && <span className="text-[#64806F]">{hint}</span>}
    </div>
  </div>
);

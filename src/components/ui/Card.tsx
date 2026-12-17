import React from 'react';
import { cx } from '../../lib/format';

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  /** Adds the standard padding. Disable when the card hosts a full-bleed table. */
  padded?: boolean;
  /** Adds hover shadow elevation */
  hover?: boolean;
}

export const Card: React.FC<CardProps> = ({ className, padded = true, hover = false, children, ...rest }) => (
  <div
    className={cx(
      'rounded-[8px] border border-[#E5E7EB] bg-white shadow-card',
      padded && 'p-5',
      hover && 'transition-shadow hover:shadow-card-hover',
      className,
    )}
    {...rest}
  >
    {children}
  </div>
);

export interface SectionCardProps extends Omit<CardProps, 'title'> {
  title: React.ReactNode;
  subtitle?: React.ReactNode;
  icon?: React.ReactNode;
  actions?: React.ReactNode;
  /** Removes body padding — useful for tables that should reach the card edge. */
  flushBody?: boolean;
}

export const SectionCard: React.FC<SectionCardProps> = ({
  title,
  subtitle,
  icon,
  actions,
  flushBody = false,
  className,
  children,
  ...rest
}) => (
  <section
    className={cx(
      'rounded-[8px] border border-[#E5E7EB] bg-white shadow-card overflow-hidden',
      className,
    )}
    {...rest}
  >
    <header className="flex flex-col gap-3 border-b border-slate-100 p-5 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-start gap-3 min-w-0">
        {icon && (
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-[#4338CA]">
            {icon}
          </span>
        )}
        <div className="min-w-0">
          <h2 className="text-sm font-semibold tracking-tight text-slate-900">{title}</h2>
          {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
        </div>
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </header>
    <div className={flushBody ? '' : 'p-5'}>{children}</div>
  </section>
);
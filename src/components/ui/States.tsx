import React from 'react';
import { AlertTriangle, Inbox, Loader2, RefreshCw, WifiOff } from 'lucide-react';
import { Button } from './Button';
import { cx } from '../../lib/format';

export interface LoadingStateProps {
  label?: string;
  /** Rows of skeleton lines rather than a spinner. */
  skeleton?: boolean;
  rows?: number;
  className?: string;
}

export const LoadingState: React.FC<LoadingStateProps> = ({
  label = 'Loading…',
  skeleton = false,
  rows = 4,
  className,
}) => {
  if (skeleton) {
    return (
      <div className={cx('space-y-3', className)} aria-busy="true" aria-live="polite">
        {Array.from({ length: rows }).map((_, index) => (
          <div
            key={index}
            className="h-10 animate-pulse rounded-lg bg-[#EDF5F0]"
            style={{ animationDelay: `${index * 90}ms` }}
          />
        ))}
        <span className="sr-only">{label}</span>
      </div>
    );
  }

  return (
    <div
      className={cx('flex flex-col items-center justify-center gap-3 py-14 text-center', className)}
      role="status"
      aria-live="polite"
    >
      <Loader2 className="h-7 w-7 animate-spin text-[#0F8A4C]" aria-hidden />
      <p className="text-xs font-semibold text-[#4F7360]">{label}</p>
    </div>
  );
};

export interface ErrorStateProps {
  title?: string;
  message?: string;
  onRetry?: () => void;
  /** Renders the offline treatment for network failures. */
  offline?: boolean;
  className?: string;
}

export const ErrorState: React.FC<ErrorStateProps> = ({
  title = 'Something went wrong',
  message = 'The request could not be completed. Please try again.',
  onRetry,
  offline = false,
  className,
}) => (
  <div
    className={cx(
      'flex flex-col items-center justify-center gap-3 rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-6 py-10 text-center',
      className,
    )}
    role="alert"
  >
    {offline ? (
      <WifiOff className="h-7 w-7 text-[#DC2626]" aria-hidden />
    ) : (
      <AlertTriangle className="h-7 w-7 text-[#DC2626]" aria-hidden />
    )}
    <div>
      <p className="text-sm font-extrabold text-[#7F1D1D]">{title}</p>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-[#9A3412]">{message}</p>
    </div>
    {onRetry && (
      <Button size="sm" variant="outline" onClick={onRetry} icon={<RefreshCw className="w-3.5 h-3.5" />}>
        Retry
      </Button>
    )}
  </div>
);

export interface EmptyStateProps {
  title: string;
  message?: string;
  icon?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  title,
  message,
  icon,
  action,
  className,
}) => (
  <div
    className={cx(
      'flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-[#CFE0D5] bg-[#FAFDFB] px-6 py-12 text-center',
      className,
    )}
  >
    <span className="flex h-11 w-11 items-center justify-center rounded-full bg-[#EAF2ED] text-[#4F7360]">
      {icon ?? <Inbox className="h-5 w-5" aria-hidden />}
    </span>
    <div>
      <p className="text-sm font-bold text-[#204836]">{title}</p>
      {message && <p className="mt-1 max-w-md text-xs leading-relaxed text-[#64806F]">{message}</p>}
    </div>
    {action}
  </div>
);

/** Inline banner used for honest "not configured / unavailable" notices. */
export interface NoticeProps {
  tone?: 'info' | 'warning' | 'success' | 'neutral';
  title?: React.ReactNode;
  children: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}

const NOTICE_TONES: Record<NonNullable<NoticeProps['tone']>, string> = {
  info: 'border-[#BAE6FD] bg-[#F0F9FF] text-[#0C4A6E]',
  warning: 'border-[#FDE68A] bg-[#FFFBEB] text-[#78350F]',
  success: 'border-[#C6EAD3] bg-[#F0FBF4] text-[#0B4F2C]',
  neutral: 'border-[#DDE8E1] bg-[#F7FAF8] text-[#3D5B4B]',
};

export const Notice: React.FC<NoticeProps> = ({
  tone = 'neutral',
  title,
  children,
  action,
  className,
}) => (
  <div className={cx('rounded-xl border p-3.5', NOTICE_TONES[tone], className)}>
    <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
      <div className="min-w-0 text-xs leading-relaxed">
        {title && <p className="mb-0.5 font-extrabold">{title}</p>}
        <div>{children}</div>
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  </div>
);

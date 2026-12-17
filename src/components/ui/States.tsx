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
            className="h-10 animate-pulse rounded-lg bg-slate-100"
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
      <Loader2 className="h-7 w-7 animate-spin text-[#4338CA]" aria-hidden />
      <p className="text-xs font-semibold text-slate-500">{label}</p>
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
      'flex flex-col items-center justify-center gap-3 rounded-lg border border-slate-200 bg-slate-50 px-6 py-10 text-center',
      className,
    )}
    role="alert"
  >
    {offline ? (
      <WifiOff className="h-7 w-7 text-slate-500" aria-hidden />
    ) : (
      <AlertTriangle className="h-7 w-7 text-[#E11D48]" aria-hidden />
    )}
    <div>
      <p className="text-sm font-extrabold text-slate-900">{title}</p>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500">{message}</p>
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
      'flex flex-col items-center justify-center gap-3 rounded-lg border border-dashed border-slate-200 bg-slate-50 px-6 py-12 text-center',
      className,
    )}
  >
    <span className="flex h-11 w-11 items-center justify-center rounded-full bg-slate-100 text-slate-500">
      {icon ?? <Inbox className="h-5 w-5" aria-hidden />}
    </span>
    <div>
      <p className="text-sm font-bold text-slate-900">{title}</p>
      {message && <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500">{message}</p>}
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

const NOTICE_TONES: Record<NonNullable<NoticeProps['tone']>, { border: string; bg: string; text: string }> = {
  info: { border: '#BFDBFE', bg: '#EFF6FF', text: '#1E40AF' },
  warning: { border: '#FDE68A', bg: '#FEF3C7', text: '#92400E' },
  success: { border: '#A7F3D0', bg: '#ECFDF5', text: '#065F46' },
  neutral: { border: '#E5E7EB', bg: '#F3F4F6', text: '#374151' },
};

export const Notice: React.FC<NoticeProps> = ({
  tone = 'neutral',
  title,
  children,
  action,
  className,
}) => {
  const colors = NOTICE_TONES[tone];
  return (
    <div className={cx('rounded-lg border p-3.5', className)} style={{ borderColor: colors.border, backgroundColor: colors.bg, color: colors.text }}>
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 text-xs leading-relaxed">
          {title && <p className="mb-0.5 font-extrabold">{title}</p>}
          <div>{children}</div>
        </div>
        {action && <div className="shrink-0">{action}</div>}
      </div>
    </div>
  );
};
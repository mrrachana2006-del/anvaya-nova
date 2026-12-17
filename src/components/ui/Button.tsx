import React from 'react';
import { Loader2 } from 'lucide-react';
import { cx } from '../../lib/format';

export type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'ghost' | 'danger';
export type ButtonSize = 'sm' | 'md' | 'lg';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  /** Rendered before the label. Hidden while `loading` is true. */
  icon?: React.ReactNode;
  /** Rendered after the label. */
  trailingIcon?: React.ReactNode;
  fullWidth?: boolean;
}

const BASE =
  'inline-flex items-center justify-center gap-2 rounded-[8px] font-bold transition-all duration-150 ' +
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4338CA] focus-visible:ring-offset-2 ' +
  'disabled:cursor-not-allowed disabled:opacity-50 disabled:shadow-none';

const VARIANTS: Record<ButtonVariant, string> = {
  primary:
    'bg-[#4338CA] text-white shadow-sm hover:bg-[#3730A3] active:bg-[#312E81]',
  secondary:
    'bg-[#EEF2FF] text-[#3730A3] border border-[#C7D2FE] hover:bg-[#E0E7FF] active:bg-[#C7D2FE]',
  outline:
    'bg-white text-[#3730A3] border border-[#E5E7EB] hover:bg-[#F8FAFC] hover:border-[#CBD5E1] active:bg-[#F1F5F9]',
  ghost: 'bg-transparent text-[#4338CA] hover:bg-[#EEF2FF] active:bg-[#E0E7FF]',
  danger: 'bg-[#E11D48] text-white shadow-sm hover:bg-[#BE123C] active:bg-[#9F1239]',
};

const SIZES: Record<ButtonSize, string> = {
  sm: 'text-xs px-3 py-1.5 min-h-[32px]',
  md: 'text-xs px-4 py-2 min-h-[36px]',
  lg: 'text-sm px-5 py-2.5 min-h-[40px]',
};

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  {
    variant = 'primary',
    size = 'md',
    loading = false,
    icon,
    trailingIcon,
    fullWidth = false,
    className,
    children,
    disabled,
    type = 'button',
    ...rest
  },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cx(BASE, VARIANTS[variant], SIZES[size], fullWidth && 'w-full', className)}
      {...rest}
    >
      {loading ? (
        <Loader2 className="w-4 h-4 animate-spin" aria-hidden />
      ) : (
        icon && <span className="shrink-0" aria-hidden>{icon}</span>
      )}
      {children}
      {trailingIcon && !loading && <span className="shrink-0" aria-hidden>{trailingIcon}</span>}
    </button>
  );
});
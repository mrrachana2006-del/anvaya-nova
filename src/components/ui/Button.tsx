import React from 'react';
import { Loader2 } from 'lucide-react';
import { cx } from '../../lib/format';

export type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'ghost' | 'danger' | 'gold';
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
  'inline-flex items-center justify-center gap-2 rounded-xl font-bold transition-all duration-150 ' +
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-[#10B981] ' +
  'disabled:cursor-not-allowed disabled:opacity-50 disabled:shadow-none';

const VARIANTS: Record<ButtonVariant, string> = {
  primary:
    'bg-[#0D472B] text-white shadow-sm hover:bg-[#07331E] active:bg-[#052516]',
  secondary:
    'bg-[#E7F6ED] text-[#0F6E38] border border-[#C6EAD3] hover:bg-[#D9F0E3] active:bg-[#CDEAD9]',
  outline:
    'bg-white text-[#1E4A34] border border-[#CFE0D5] hover:bg-[#F6FAF7] hover:border-[#A9C7B7]',
  ghost: 'bg-transparent text-[#2D4E3E] hover:bg-[#EAF2ED]',
  danger: 'bg-[#DC2626] text-white shadow-sm hover:bg-[#B91C1C]',
  gold: 'bg-[#F59E0B] text-[#3B2503] shadow-sm hover:bg-[#D97706] hover:text-white',
};

const SIZES: Record<ButtonSize, string> = {
  sm: 'text-xs px-3 py-1.5 min-h-[32px]',
  md: 'text-xs px-4 py-2.5 min-h-[38px]',
  lg: 'text-sm px-5 py-3 min-h-[44px]',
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

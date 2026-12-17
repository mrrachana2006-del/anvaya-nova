import React, { useId } from 'react';
import { AlertCircle, ChevronDown } from 'lucide-react';
import { cx } from '../../lib/format';

const CONTROL_BASE =
  'w-full rounded-[8px] border bg-white px-3 py-2.5 text-sm text-slate-900 transition-colors ' +
  'placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-[#4338CA]/40 ' +
  'disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-400';

function controlBorder(invalid?: boolean): string {
  return invalid
    ? 'border-[#FCA5A5] focus:border-[#E11D48]'
    : 'border-slate-300 hover:border-slate-400 focus:border-[#4338CA]';
}

export interface FieldProps {
  label: React.ReactNode;
  htmlFor?: string;
  hint?: React.ReactNode;
  error?: string | null;
  required?: boolean;
  className?: string;
  children: React.ReactNode;
}

/** Label + hint + error wrapper shared by every control so spacing stays consistent. */
export const Field: React.FC<FieldProps> = ({
  label,
  htmlFor,
  hint,
  error,
  required,
  className,
  children,
}) => (
  <div className={cx('space-y-1.5', className)}>
    <label htmlFor={htmlFor} className="block text-xs font-semibold text-slate-700">
      {label}
      {required && <span className="ml-0.5 text-[#E11D48]" aria-hidden>*</span>}
    </label>
    {children}
    {error ? (
      <p className="flex items-start gap-1 text-[11px] font-semibold text-[#E11D48]" role="alert">
        <AlertCircle className="mt-px h-3 w-3 shrink-0" aria-hidden />
        <span>{error}</span>
      </p>
    ) : (
      hint && <p className="text-[11px] leading-relaxed text-slate-500">{hint}</p>
    )}
  </div>
);

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: React.ReactNode;
  hint?: React.ReactNode;
  error?: string | null;
  leadingIcon?: React.ReactNode;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(function Input(
  { label, hint, error, leadingIcon, className, id, required, ...rest },
  ref,
) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  const control = (
    <div className="relative">
      {leadingIcon && (
        <span
          className="pointer-events-none absolute inset-y-0 left-0 flex w-10 items-center justify-center text-slate-400"
          aria-hidden
        >
          {leadingIcon}
        </span>
      )}
      <input
        ref={ref}
        id={inputId}
        required={required}
        aria-invalid={error ? true : undefined}
        aria-describedby={hint || error ? `${inputId}-help` : undefined}
        className={cx(
          CONTROL_BASE,
          controlBorder(Boolean(error)),
          leadingIcon ? 'pl-10' : false,
          className,
        )}
        {...rest}
      />
    </div>
  );

  if (!label && !hint && !error) return control;

  return (
    <Field label={label} htmlFor={inputId} hint={hint} error={error} required={required}>
      <div id={`${inputId}-help`}>{control}</div>
    </Field>
  );
});

export interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: React.ReactNode;
  hint?: React.ReactNode;
  error?: string | null;
}

export const Textarea = React.forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea(
  { label, hint, error, className, id, required, rows = 4, ...rest },
  ref,
) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  const control = (
    <textarea
      ref={ref}
      id={inputId}
      rows={rows}
      required={required}
      aria-invalid={error ? true : undefined}
      className={cx(CONTROL_BASE, controlBorder(Boolean(error)), 'resize-y', className)}
      {...rest}
    />
  );

  if (!label && !hint && !error) return control;

  return (
    <Field label={label} htmlFor={inputId} hint={hint} error={error} required={required}>
      {control}
    </Field>
  );
});

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: React.ReactNode;
  hint?: React.ReactNode;
  error?: string | null;
  options: SelectOption[];
  placeholder?: string;
}

export const Select = React.forwardRef<HTMLSelectElement, SelectProps>(function Select(
  { label, hint, error, options, placeholder, className, id, required, ...rest },
  ref,
) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  const control = (
    <div className="relative">
      <select
        ref={ref}
        id={inputId}
        required={required}
        aria-invalid={error ? true : undefined}
        className={cx(
          CONTROL_BASE,
          controlBorder(Boolean(error)),
          'appearance-none pr-9',
          className,
        )}
        {...rest}
      >
        {placeholder && (
          <option value="" disabled>
            {placeholder}
          </option>
        )}
        {options.map((option) => (
          <option key={option.value} value={option.value} disabled={option.disabled}>
            {option.label}
          </option>
        ))}
      </select>
      <ChevronDown
        className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
        aria-hidden
      />
    </div>
  );

  if (!label && !hint && !error) return control;

  return (
    <Field label={label} htmlFor={inputId} hint={hint} error={error} required={required}>
      {control}
    </Field>
  );
});

export interface CheckboxProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label: React.ReactNode;
  hint?: React.ReactNode;
  error?: string | null;
}

export const Checkbox = React.forwardRef<HTMLInputElement, CheckboxProps>(function Checkbox(
  { label, hint, error, className, id, ...rest },
  ref,
) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  return (
    <div className={cx('flex items-start gap-2.5', className)}>
      <input
        ref={ref}
        id={inputId}
        type="checkbox"
        aria-invalid={error ? true : undefined}
        className="mt-0.5 h-4 w-4 shrink-0 rounded border-slate-300 text-[#4338CA] accent-[#4338CA] focus:ring-2 focus:ring-[#4338CA]/40"
        {...rest}
      />
      <div className="min-w-0">
        <label htmlFor={inputId} className="text-xs font-semibold text-slate-700">
          {label}
        </label>
        {hint && !error && <p className="mt-0.5 text-[11px] text-slate-500">{hint}</p>}
        {error && (
          <p className="mt-0.5 text-[11px] font-semibold text-[#E11D48]" role="alert">
            {error}
          </p>
        )}
      </div>
    </div>
  );
});
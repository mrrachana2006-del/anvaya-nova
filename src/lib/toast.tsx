/**
 * Toast notifications.
 *
 * A tiny provider kept deliberately dependency-free: one context, a bounded queue, timers that are
 * cleaned up on unmount, and an `aria-live` region so screen readers announce results. Toasts are
 * for *outcomes* ("Settlement slip generated"); persistent conditions belong in an inline banner.
 */
import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';
import { cx } from './format';

export type ToastVariant = 'success' | 'error' | 'warning' | 'info';

export interface ToastOptions {
  /** Milliseconds before auto-dismiss. `0` keeps the toast until dismissed. */
  duration?: number;
  description?: string;
}

interface ToastRecord extends ToastOptions {
  id: number;
  variant: ToastVariant;
  title: string;
}

interface ToastContextValue {
  toast: (variant: ToastVariant, title: string, options?: ToastOptions) => number;
  success: (title: string, options?: ToastOptions) => number;
  error: (title: string, options?: ToastOptions) => number;
  warning: (title: string, options?: ToastOptions) => number;
  info: (title: string, options?: ToastOptions) => number;
  dismiss: (id: number) => void;
}

const ToastContext = createContext<ToastContextValue | undefined>(undefined);

const VARIANT_STYLES: Record<ToastVariant, { icon: React.ReactNode; accent: string; ring: string }> = {
  success: {
    icon: <CheckCircle2 className="w-5 h-5 text-[#0F8A4C]" aria-hidden />,
    accent: 'bg-[#0F8A4C]',
    ring: 'border-[#C6EAD3]',
  },
  error: {
    icon: <XCircle className="w-5 h-5 text-[#DC2626]" aria-hidden />,
    accent: 'bg-[#DC2626]',
    ring: 'border-[#FECACA]',
  },
  warning: {
    icon: <AlertTriangle className="w-5 h-5 text-[#B45309]" aria-hidden />,
    accent: 'bg-[#D97706]',
    ring: 'border-[#FDE68A]',
  },
  info: {
    icon: <Info className="w-5 h-5 text-[#0369A1]" aria-hidden />,
    accent: 'bg-[#0284C7]',
    ring: 'border-[#BAE6FD]',
  },
};

let nextId = 1;

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<ToastRecord[]>([]);
  const timers = useRef(new Map<number, ReturnType<typeof setTimeout>>());

  const dismiss = useCallback((id: number) => {
    const timer = timers.current.get(id);
    if (timer) {
      clearTimeout(timer);
      timers.current.delete(id);
    }
    setToasts((current) => current.filter((item) => item.id !== id));
  }, []);

  const toast = useCallback(
    (variant: ToastVariant, title: string, options: ToastOptions = {}) => {
      const id = nextId++;
      const duration = options.duration ?? (variant === 'error' ? 7000 : 4500);
      setToasts((current) => [...current.slice(-3), { id, variant, title, ...options }]);
      if (duration > 0) {
        timers.current.set(
          id,
          setTimeout(() => dismiss(id), duration),
        );
      }
      return id;
    },
    [dismiss],
  );

  useEffect(
    () => () => {
      timers.current.forEach((timer) => clearTimeout(timer));
      timers.current.clear();
    },
    [],
  );

  const value = useMemo<ToastContextValue>(
    () => ({
      toast,
      success: (title, options) => toast('success', title, options),
      error: (title, options) => toast('error', title, options),
      warning: (title, options) => toast('warning', title, options),
      info: (title, options) => toast('info', title, options),
      dismiss,
    }),
    [toast, dismiss],
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        className="fixed top-4 right-4 z-[100] flex w-[min(22rem,calc(100vw-2rem))] flex-col gap-2 pointer-events-none"
        role="region"
        aria-label="Notifications"
      >
        <div aria-live="polite" aria-atomic="false" className="flex flex-col gap-2">
          {toasts.map((item) => {
            const style = VARIANT_STYLES[item.variant];
            return (
              <div
                key={item.id}
                role="status"
                className={cx(
                  'pointer-events-auto relative overflow-hidden rounded-xl border bg-white shadow-lg shadow-[#0D472B]/10',
                  'animate-[toast-in_180ms_ease-out]',
                  style.ring,
                )}
              >
                <span className={cx('absolute inset-y-0 left-0 w-1', style.accent)} aria-hidden />
                <div className="flex items-start gap-3 pl-4 pr-2 py-3">
                  <span className="mt-0.5 shrink-0">{style.icon}</span>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-bold text-[#0D3B23] leading-snug">{item.title}</p>
                    {item.description && (
                      <p className="mt-0.5 text-xs text-[#4F7360] leading-relaxed">
                        {item.description}
                      </p>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => dismiss(item.id)}
                    className="shrink-0 rounded-lg p-1 text-[#6E907E] transition-colors hover:bg-[#F0F7F2] hover:text-[#0D3B23]"
                    aria-label="Dismiss notification"
                  >
                    <X className="w-4 h-4" aria-hidden />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </ToastContext.Provider>
  );
};

export function useToast(): ToastContextValue {
  const context = useContext(ToastContext);
  if (!context) throw new Error('useToast must be used inside a <ToastProvider>.');
  return context;
}

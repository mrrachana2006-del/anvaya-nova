import React from 'react';
import { Loader2 } from 'lucide-react';

export interface RouteLoadingFallbackProps {
  /** Visible loading message announced to assistive technology. */
  label?: string;
}

/**
 * In-shell fallback for a lazily loaded page.
 *
 * The authenticated sidebar, header and navigation stay mounted around this component, so a route
 * chunk download never replaces the whole application shell with a blank screen.
 */
export const RouteLoadingFallback: React.FC<RouteLoadingFallbackProps> = ({
  label = 'Loading module…',
}) => (
  <div
    className="flex min-h-[45vh] items-center justify-center px-4 py-10"
    role="status"
    aria-live="polite"
    aria-busy="true"
  >
    <div className="flex flex-col items-center gap-3 text-center">
      <Loader2 className="h-7 w-7 animate-spin text-indigo-600" aria-hidden />
      <p className="text-xs font-semibold text-slate-500">{label}</p>
    </div>
  </div>
);

import React from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { Button } from '../ui';

export interface RouteErrorBoundaryProps {
  children: React.ReactNode;
  /**
   * Changes whenever the active route changes. A failed page can therefore be replaced by a
   * successful navigation without reloading the whole application.
   */
  resetKey: string;
}

interface RouteErrorBoundaryState {
  error: Error | null;
}

/**
 * Page-level error boundary for route chunk failures.
 *
 * It deliberately sits inside the application shell, so a failed dynamic import leaves the
 * sidebar and header usable. React.lazy caches a rejected import, so a full page reload is the
 * reliable recovery path after a stale or unavailable chunk.
 */
export class RouteErrorBoundary extends React.Component<
  RouteErrorBoundaryProps,
  RouteErrorBoundaryState
> {
  state: RouteErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): RouteErrorBoundaryState {
    return { error };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo): void {
    // Keep the diagnostic in the console for operators; never render internal details to the user.
    console.error('Route module failed to load', error, info.componentStack);
  }

  componentDidUpdate(previous: RouteErrorBoundaryProps): void {
    if (previous.resetKey !== this.props.resetKey && this.state.error) {
      this.setState({ error: null });
    }
  }

  private handleReload = (): void => {
    window.location.reload();
  };

  render(): React.ReactNode {
    if (!this.state.error) return this.props.children;

    return (
      <div className="mx-auto max-w-xl py-6">
        <div
          className="rounded-2xl border border-[#FECACA] bg-[#FEF2F2] p-6 text-center shadow-soft"
          role="alert"
        >
          <span className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl border border-[#FECACA] bg-white text-[#B91C1C]">
            <AlertTriangle className="h-5 w-5" aria-hidden />
          </span>
          <h1 className="mt-4 text-lg font-extrabold tracking-tight text-[#7F1D1D]">
            This page could not be loaded
          </h1>
          <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-[#9A3412]">
            The page may have been updated while you were using the app, or the connection was
            interrupted. Your session is still active. Reload the page to try again.
          </p>
          <div className="mt-5 flex justify-center">
            <Button
              variant="outline"
              onClick={this.handleReload}
              icon={<RefreshCw className="h-4 w-4" />}
            >
              Reload page
            </Button>
          </div>
        </div>
      </div>
    );
  }
}

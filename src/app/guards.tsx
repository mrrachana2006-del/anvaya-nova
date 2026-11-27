/**
 * Route guards and role landing logic.
 *
 * `RequireAuth` never trusts cached state: `AuthProvider` re-reads `/auth/me` on boot, and a 401
 * clears the token store before the guard runs, so a stale role cannot reach a protected page.
 */
import React from 'react';
import { Navigate, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { ArrowRight, Loader2, ShieldX } from 'lucide-react';
import { useAuth } from '../lib/auth';
import { HOME_BY_ROLE, ROUTES, UserRole } from './paths';
import { Button } from '../components/ui';

const FullPageLoader: React.FC = () => (
  <div className="flex min-h-screen items-center justify-center bg-[#F3F8F4]">
    <div className="flex flex-col items-center gap-3" role="status" aria-live="polite">
      <Loader2 className="h-8 w-8 animate-spin text-[#0F8A4C]" aria-hidden />
      <p className="text-xs font-semibold text-[#4F7360]">Restoring your session…</p>
    </div>
  </div>
);

export interface RequireAuthProps {
  /** When provided, only these roles may continue. */
  roles?: UserRole[];
  /** Rendered instead of the default "access denied" screen. */
  deniedFallback?: React.ReactNode;
}

export const RequireAuth: React.FC<RequireAuthProps> = ({ roles, deniedFallback }) => {
  const { user, loading, error, refreshMe } = useAuth();
  const location = useLocation();

  if (loading) return <FullPageLoader />;

  // A transient API outage must not look like a sign-out: keep the session and offer a retry.
  if (!user && error) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F3F8F4] px-4">
        <div className="w-full max-w-md rounded-2xl border border-[#DFEBE3] bg-white p-6 shadow-soft">
          <div className="flex items-start gap-3">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]">
              <ShieldX className="h-5 w-5" aria-hidden />
            </span>
            <div>
              <h1 className="text-base font-extrabold tracking-tight text-[#0B3D23]">
                Could not restore your session
              </h1>
              <p className="mt-1 text-xs leading-relaxed text-[#4F7360]">{error}</p>
            </div>
          </div>
          <div className="mt-4 flex flex-col gap-2 sm:flex-row">
            <Button onClick={() => void refreshMe()} trailingIcon={<ArrowRight className="h-4 w-4" />}>
              Retry
            </Button>
            <Button variant="outline" onClick={() => window.location.assign(ROUTES.login)}>
              Sign in again
            </Button>
          </div>
        </div>
      </div>
    );
  }

  if (!user) {
    return (
      <Navigate
        to={ROUTES.login}
        replace
        state={{ from: `${location.pathname}${location.search}` }}
      />
    );
  }

  if (roles && !roles.includes(user.role)) {
    return <>{deniedFallback ?? <AccessDenied role={user.role} />}</>;
  }

  return <Outlet />;
};

export const AccessDenied: React.FC<{ role?: UserRole }> = ({ role }) => {
  const navigate = useNavigate();
  return (
    <div className="mx-auto max-w-xl py-6">
      <div className="rounded-2xl border border-[#DFEBE3] bg-white p-6 shadow-soft">
        <div className="mb-4 flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]">
            <ShieldX className="h-5 w-5" aria-hidden />
          </span>
          <div>
            <p className="text-[10.5px] font-extrabold uppercase tracking-[0.14em] text-[#B45309]">
              Restricted area
            </p>
            <h1 className="mt-0.5 text-lg font-extrabold tracking-tight text-[#0B3D23]">
              You do not have access to this page
            </h1>
          </div>
        </div>

        <p className="text-xs leading-relaxed text-[#4F7360]">
          This route is limited to a different account role. You are signed in as{' '}
          <strong className="text-[#0D3B23]">{role ?? 'an unknown role'}</strong>. If you believe this
          is a mistake, ask an administrator to review your account permissions.
        </p>

        <div className="mt-5 flex flex-col gap-2 sm:flex-row">
          <Button
            onClick={() => navigate(role ? HOME_BY_ROLE[role] : ROUTES.dashboard)}
            trailingIcon={<ArrowRight className="h-4 w-4" />}
          >
            Go to my dashboard
          </Button>
          <Button variant="outline" onClick={() => navigate(ROUTES.login)}>
            Switch account
          </Button>
        </div>
      </div>
    </div>
  );
};

/** `/` sends a signed-in user to the dashboard for their role. */
export const HomeRedirect: React.FC = () => {
  const { user, loading } = useAuth();
  if (loading) return <FullPageLoader />;
  if (!user) return <Navigate to={ROUTES.login} replace />;
  return <Navigate to={HOME_BY_ROLE[user.role]} replace />;
};

/** Sends an already-authenticated visitor away from the public auth pages. */
export const RedirectIfAuthenticated: React.FC = () => {
  const { user, loading } = useAuth();
  if (loading) return <FullPageLoader />;
  if (user) return <Navigate to={HOME_BY_ROLE[user.role]} replace />;
  return <Outlet />;
};

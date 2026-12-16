import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { ArrowRight, Eye, EyeOff, LockKeyhole, Mail, ShieldAlert } from 'lucide-react';
import { AuthLayout } from '../../layouts/AuthLayout';
import { Button, Input, Notice } from '../../components/ui';
import { ApiError } from '../../lib/apiClient';
import { useAuth } from '../../lib/auth';
import { useToast } from '../../lib/toast';
import { HOME_BY_ROLE, ROUTES } from '../../app/paths';

interface LocationState {
  from?: string;
  sessionExpired?: boolean;
  reason?: string;
}

export const LoginPage: React.FC = () => {
  const { login, isAuthenticated, user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const toast = useToast();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  const locationState = location.state as LocationState | null;
  const from = locationState?.from;
  const sessionExpired = locationState?.sessionExpired === true;
  const sessionExpiredMessage =
    locationState?.reason === 'refresh_expired'
      ? 'Your session expired. Please sign in again to continue.'
      : 'Your session was ended for security reasons. Please sign in again to continue.';

  // A signed-in visitor who lands on /login goes straight to their home instead of seeing a form.
  useEffect(() => {
    if (isAuthenticated && user) {
      navigate(from ?? HOME_BY_ROLE[user.role], { replace: true });
    }
  }, [isAuthenticated, user, from, navigate]);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setFormError(null);
    setFieldErrors({});
    setSubmitting(true);
    try {
      const account = await login(email.trim(), password);
      toast.success('Signed in', { description: `Welcome back, ${account.full_name}.` });
      navigate(from ?? HOME_BY_ROLE[account.role], { replace: true });
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 0) {
          setFormError(
            'The API is unreachable. Start the backend on port 8000, then try again.',
          );
        } else if (error.code === 'invalid_credentials' || error.status === 401) {
          setFormError('Email or password is incorrect.');
        } else if (error.status === 403) {
          setFormError(error.message);
        } else {
          setFormError(error.message);
        }
        setFieldErrors(error.fieldErrors);
      } else {
        setFormError(error instanceof Error ? error.message : 'Sign-in failed. Please try again.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      eyebrow="Sign in"
      title="Welcome back"
      subtitle="Use the email address you registered with. Sessions renew automatically while the refresh token remains valid."
      footer={
        <>
          New to ANVAYA NOVA?{' '}
          <Link to={ROUTES.register} className="font-bold text-[#0F6E38] hover:underline">
            Create a farmer account
          </Link>
          {' · '}
          <Link to={ROUTES.registerBuyer} className="font-bold text-[#0F6E38] hover:underline">
            Register as a buyer
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        {sessionExpired && (
          <div role="status" aria-live="polite">
            <Notice tone="warning" title="Session expired">
              {sessionExpiredMessage}
            </Notice>
          </div>
        )}

        {formError && (
          <div role="alert">
            <Notice tone="warning" title="Could not sign in">
              {formError}
            </Notice>
          </div>
        )}

        <Input
          label="Email address"
          type="email"
          autoComplete="email"
          inputMode="email"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          placeholder="you@example.com"
          leadingIcon={<Mail className="h-4 w-4" />}
          error={fieldErrors.email}
        />

        <div className="relative">
          <Input
            label="Password"
            type={showPassword ? 'text' : 'password'}
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="Your password"
            leadingIcon={<LockKeyhole className="h-4 w-4" />}
            error={fieldErrors.password}
            className="pr-11"
          />
          <button
            type="button"
            onClick={() => setShowPassword((value) => !value)}
            className="absolute right-2 top-[30px] rounded-lg p-1.5 text-[#64806F] transition-colors hover:bg-[#F0F7F2] hover:text-[#0D472B]"
            aria-label={showPassword ? 'Hide password' : 'Show password'}
          >
            {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
          </button>
        </div>

        <div className="flex items-center justify-between gap-3 text-[11px]">
          <p className="text-[#64806F]">
            Contact a platform administrator if you cannot access your account.
          </p>
        </div>

        <Button
          type="submit"
          size="lg"
          fullWidth
          loading={submitting}
          trailingIcon={<ArrowRight className="h-4 w-4" />}
        >
          Sign in
        </Button>

        <div className="flex items-start gap-2 rounded-xl border border-[#DDE8E1] bg-[#F7FAF8] p-3">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#64806F]" aria-hidden />
          <p className="text-[11px] leading-relaxed text-[#4F7360]">
            Buyer accounts can sign in before approval, but procurement, offers and settlements stay
            disabled until an administrator verifies the organization.
          </p>
        </div>
      </form>
    </AuthLayout>
  );
};

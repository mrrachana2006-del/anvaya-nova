import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  BellRing,
  CheckCircle2,
  Eye,
  EyeOff,
  Globe2,
  Languages,
  LockKeyhole,
  LogOut,
  ShieldCheck,
} from 'lucide-react';
import {
  Button,
  Input,
  Notice,
  PageHeader,
  SectionCard,
  Select,
} from '../components/ui';
import { ApiError, api } from '../lib/apiClient';
import { useAuth } from '../lib/auth';
import { useToast } from '../lib/toast';
import { ROUTES } from '../app/paths';
import { humanize } from '../lib/format';

const PREF_KEY = 'anvaya.preferences';

interface Preferences {
  locale: string;
  priceDropAlerts: boolean;
  offerAlerts: boolean;
  settlementAlerts: boolean;
  weeklyDigest: boolean;
}

const DEFAULT_PREFS: Preferences = {
  locale: 'en',
  priceDropAlerts: true,
  offerAlerts: true,
  settlementAlerts: true,
  weeklyDigest: false,
};

const LOCALES = [
  { value: 'en', label: 'English (interface is English today)' },
  { value: 'hi', label: 'हिन्दी — Hindi' },
  { value: 'kn', label: 'ಕನ್ನಡ — Kannada' },
  { value: 'te', label: 'తెలుగు — Telugu' },
];

function readPrefs(): Preferences {
  try {
    const raw = window.localStorage.getItem(PREF_KEY);
    if (!raw) return DEFAULT_PREFS;
    return { ...DEFAULT_PREFS, ...(JSON.parse(raw) as Partial<Preferences>) };
  } catch {
    return DEFAULT_PREFS;
  }
}

export const SettingsPage: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();

  const [prefs, setPrefs] = useState<Preferences>(DEFAULT_PREFS);
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPasswords, setShowPasswords] = useState(false);
  const [changing, setChanging] = useState(false);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    setPrefs(readPrefs());
  }, []);

  const updatePrefs = (patch: Partial<Preferences>) => {
    const next = { ...prefs, ...patch };
    setPrefs(next);
    try {
      window.localStorage.setItem(PREF_KEY, JSON.stringify(next));
    } catch {
      /* storage may be unavailable */
    }
  };

  const handlePasswordSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setPasswordError(null);
    setFieldErrors({});

    if (newPassword.length < 8 || !/[A-Za-z]/.test(newPassword) || !/\d/.test(newPassword)) {
      return setPasswordError('The new password needs 8+ characters, at least one letter and one digit.');
    }
    if (newPassword !== confirmPassword) {
      return setPasswordError('The new password and confirmation do not match.');
    }

    setChanging(true);
    try {
      await api.patch('/auth/me/password', {
        current_password: currentPassword,
        new_password: newPassword,
      });
      toast.success('Password updated', {
        description: 'All sessions are invalidated. Please sign in again.',
      });
      await logout();
      navigate(ROUTES.login, { replace: true });
    } catch (error) {
      if (error instanceof ApiError) {
        setFieldErrors(error.fieldErrors);
        setPasswordError(
          error.code === 'invalid_current_password'
            ? 'Your current password is incorrect.'
            : error.message,
        );
      } else {
        setPasswordError('Password change failed. Please try again.');
      }
    } finally {
      setChanging(false);
    }
  };

  const handleSignOut = async () => {
    await logout();
    navigate(ROUTES.login, { replace: true });
  };

  const toggles: Array<{ key: keyof Preferences; label: string; hint: string }> = [
    {
      key: 'priceDropAlerts',
      label: 'Price movement alerts',
      hint: 'When a tracked mandi price moves beyond your threshold.',
    },
    {
      key: 'offerAlerts',
      label: 'Buyer offer alerts',
      hint: 'When an offer arrives on one of your procurement requests.',
    },
    {
      key: 'settlementAlerts',
      label: 'Settlement status',
      hint: 'When a settlement becomes payable, processing or paid.',
    },
    {
      key: 'weeklyDigest',
      label: 'Weekly summary',
      hint: 'A Monday digest of your lots, grades and market spread.',
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Account"
        title="Settings & Language"
        subtitle="Security, notification preferences and regional settings for this device."
        icon={<ShieldCheck className="h-6 w-6" />}
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard
          title="Change password"
          subtitle="Changing your password signs out every device."
          icon={<LockKeyhole className="h-5 w-5" />}
        >
          <form onSubmit={handlePasswordSubmit} className="space-y-4" noValidate>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">
                Signed in as
              </p>
              <p className="mt-0.5 text-xs font-bold text-slate-900">{user?.email}</p>
              <p className="text-[11px] text-slate-500">{humanize(user?.role)} account</p>
            </div>

            {passwordError && (
              <Notice tone="warning" title="Could not change password">
                {passwordError}
              </Notice>
            )}

            <div className="relative">
              <Input
                label="Current password"
                type={showPasswords ? 'text' : 'password'}
                autoComplete="current-password"
                required
                value={currentPassword}
                onChange={(event) => setCurrentPassword(event.target.value)}
                error={fieldErrors.current_password}
                leadingIcon={<LockKeyhole className="h-4 w-4" />}
                className="pr-11"
              />
              <button
                type="button"
                onClick={() => setShowPasswords((value) => !value)}
                className="absolute right-2 top-[30px] rounded-lg p-1.5 text-slate-500 transition-colors hover:bg-slate-100 hover:text-indigo-700"
                aria-label={showPasswords ? 'Hide passwords' : 'Show passwords'}
              >
                {showPasswords ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>

            <Input
              label="New password"
              type={showPasswords ? 'text' : 'password'}
              autoComplete="new-password"
              required
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              hint="8+ characters, at least one letter and one digit."
              error={fieldErrors.new_password}
            />
            <Input
              label="Confirm new password"
              type={showPasswords ? 'text' : 'password'}
              autoComplete="new-password"
              required
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              error={fieldErrors.confirm_password}
            />

            <Button type="submit" loading={changing} icon={<CheckCircle2 className="h-4 w-4" />}>
              Update password
            </Button>
          </form>
        </SectionCard>

        <div className="space-y-6">
          <SectionCard
            title="Language & region"
            subtitle="Interface language preference for this browser"
            icon={<Languages className="h-5 w-5" />}
          >
            <Select
              label="Interface language"
              value={prefs.locale}
              onChange={(event) => updatePrefs({ locale: event.target.value })}
              options={LOCALES}
            />
            <Notice tone="neutral" className="mt-3">
              Only English strings are shipped in this build. Your choice is stored on this device and
              will apply when translated strings are added; it does not change data formats or prices.
            </Notice>
          </SectionCard>

          <SectionCard
            title="Notification preferences"
            subtitle="Stored per browser until server-side alerts are enabled"
            icon={<BellRing className="h-5 w-5" />}
          >
            <div className="space-y-1">
              {toggles.map((toggle) => (
                <label
                  key={toggle.key}
                  className="flex cursor-pointer items-start gap-3 rounded-lg px-1 py-2.5 hover:bg-slate-50"
                >
                  <input
                    type="checkbox"
                    checked={Boolean(prefs[toggle.key])}
                    onChange={(event) => updatePrefs({ [toggle.key]: event.target.checked } as Partial<Preferences>)}
                    className="mt-0.5 h-4 w-4 shrink-0 rounded border-slate-300 text-indigo-600 focus:ring-2 focus:ring-indigo-500"
                  />
                  <span>
                    <span className="block text-xs font-bold text-slate-900">{toggle.label}</span>
                    <span className="mt-0.5 block text-[11px] text-slate-500">{toggle.hint}</span>
                  </span>
                </label>
              ))}
            </div>
            <p className="mt-2 border-t border-slate-100 pt-2 text-[10.5px] leading-relaxed text-slate-500">
              These switches are saved locally. Delivery by the notifications service is scheduled for
              Phase 3; no email or SMS is sent today.
            </p>
          </SectionCard>
        </div>
      </div>

      <SectionCard
        title="Session"
        subtitle="Sign out of this browser"
        icon={<Globe2 className="h-5 w-5" />}
      >
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-xs leading-relaxed text-slate-500">
            Signing out revokes the refresh token stored in this browser. Server-side session history
            remains in the audit log.
          </p>
          <Button variant="danger" onClick={handleSignOut} icon={<LogOut className="h-4 w-4" />}>
            Sign out
          </Button>
        </div>
      </SectionCard>
    </div>
  );
};
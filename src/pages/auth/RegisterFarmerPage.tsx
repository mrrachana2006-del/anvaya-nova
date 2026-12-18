import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  IndianRupee,
  LockKeyhole,
  Mail,
  MapPin,
  Phone,
  Sprout,
  User,
} from 'lucide-react';
import { AuthLayout } from '../../layouts/AuthLayout';
import { Button, Input, Notice, Select } from '../../components/ui';
import { ApiError, api } from '../../lib/apiClient';
import { useAuth } from '../../lib/auth';
import { useToast } from '../../lib/toast';
import { ROUTES } from '../../app/paths';

/** Indian states and union territories. Static geography, not agronomic data. */
const STATES = [
  'Andhra Pradesh', 'Arunachal Pradesh', 'Assam', 'Bihar', 'Chhattisgarh', 'Goa', 'Gujarat',
  'Haryana', 'Himachal Pradesh', 'Jharkhand', 'Karnataka', 'Kerala', 'Madhya Pradesh',
  'Maharashtra', 'Manipur', 'Meghalaya', 'Mizoram', 'Nagaland', 'Odisha', 'Punjab',
  'Rajasthan', 'Sikkim', 'Tamil Nadu', 'Telangana', 'Tripura', 'Uttar Pradesh', 'Uttarakhand',
  'West Bengal', 'Andaman and Nicobar Islands', 'Chandigarh',
  'Dadra and Nagar Haveli and Daman and Diu', 'Delhi', 'Jammu and Kashmir', 'Ladakh',
  'Lakshadweep', 'Puducherry',
];

interface CropSummary {
  crop_id: string;
  common_name: string;
}

interface CropListResponse {
  total_crops: number;
  crops: CropSummary[];
}

interface FormState {
  full_name: string;
  email: string;
  phone: string;
  password: string;
  confirm_password: string;
  state: string;
  district: string;
  taluk: string;
  village: string;
  pin_code: string;
  land_area_acres: string;
}

const EMPTY_FORM: FormState = {
  full_name: '',
  email: '',
  phone: '',
  password: '',
  confirm_password: '',
  state: '',
  district: '',
  taluk: '',
  village: '',
  pin_code: '',
  land_area_acres: '',
};

function passwordChecks(password: string) {
  return [
    { label: 'At least 8 characters', ok: password.length >= 8 },
    { label: 'Contains a letter', ok: /[A-Za-z]/.test(password) },
    { label: 'Contains a digit', ok: /\d/.test(password) },
  ];
}

export const RegisterFarmerPage: React.FC = () => {
  const { registerFarmer } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();

  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [selectedCrops, setSelectedCrops] = useState<string[]>([]);
  const [crops, setCrops] = useState<CropSummary[]>([]);
  const [cropsError, setCropsError] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [confirmed, setConfirmed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .get<CropListResponse>('/crops')
      .then((data) => {
        if (!cancelled) setCrops(data.crops ?? []);
      })
      .catch(() => {
        if (!cancelled) setCropsError(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const checks = useMemo(() => passwordChecks(form.password), [form.password]);
  const passwordValid = checks.every((item) => item.ok);

  const set = (key: keyof FormState) => (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm((current) => ({ ...current, [key]: event.target.value }));

  const toggleCrop = (cropId: string) => {
    setSelectedCrops((current) =>
      current.includes(cropId) ? current.filter((id) => id !== cropId) : [...current, cropId],
    );
  };

  const validationError = (): string | null => {
    if (!passwordValid) return 'Choose a password that meets all three requirements.';
    if (form.password !== form.confirm_password) return 'The two passwords do not match.';
    if (!confirmed) return 'Please confirm that the details you entered are accurate.';
    return null;
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setFormError(null);
    setFieldErrors({});

    const localError = validationError();
    if (localError) {
      setFormError(localError);
      return;
    }

    setSubmitting(true);
    try {
      const payload: Record<string, unknown> = {
        email: form.email.trim(),
        password: form.password,
        full_name: form.full_name.trim(),
      };
      if (form.phone.trim()) payload.phone = form.phone.trim();
      if (form.state) payload.state = form.state;
      if (form.district.trim()) payload.district = form.district.trim();
      if (form.taluk.trim()) payload.taluk = form.taluk.trim();
      if (form.village.trim()) payload.village = form.village.trim();
      if (form.pin_code.trim()) payload.pin_code = form.pin_code.trim();
      if (form.land_area_acres.trim() && Number.isFinite(Number(form.land_area_acres))) {
        payload.land_area_acres = Number(form.land_area_acres);
      }
      payload.crop_ids = selectedCrops;

      const account = await registerFarmer(payload);
      toast.success('Farmer account created', {
        description: 'Your farmer code and profile have been provisioned.',
      });
      navigate(ROUTES.dashboard, { replace: true, state: { newAccount: account.id } });
    } catch (error) {
      if (error instanceof ApiError) {
        setFieldErrors(error.fieldErrors);
        if (error.status === 0) {
          setFormError('The API is unreachable. Start the backend on port 8000 and try again.');
        } else if (error.status === 409) {
          setFormError('An account with this email or phone number already exists. Try signing in.');
        } else {
          setFormError(error.message);
        }
      } else {
        setFormError('Registration failed. Please try again.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      wide
      eyebrow="Farmer registration"
      title="Create your farmer account"
      subtitle="Location and land details are used to filter relevant mandis, crops and post-harvest guidance. Everything except your name, email and password is optional."
      footer={
        <>
          Already registered?{' '}
          <Link to={ROUTES.login} className="font-bold text-indigo-600 hover:underline">
            Sign in
          </Link>
          {' · '}
          <Link to={ROUTES.registerBuyer} className="font-bold text-indigo-600 hover:underline">
            Register as a buyer
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        {formError && (
          <Notice tone="warning" title="Check your details">
            {formError}
          </Notice>
        )}

        <fieldset className="space-y-4">
          <legend className="mb-2 flex items-center gap-2 text-[11px] font-extrabold uppercase tracking-wider text-slate-600">
            <User className="h-3.5 w-3.5" aria-hidden />
            Identity
          </legend>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input
              label="Full name"
              required
              autoComplete="name"
              value={form.full_name}
              onChange={set('full_name')}
              placeholder="e.g. Ramesh Gowda"
              error={fieldErrors.full_name}
              leadingIcon={<User className="h-4 w-4" />}
            />
            <Input
              label="Mobile number"
              type="tel"
              inputMode="numeric"
              autoComplete="tel-national"
              value={form.phone}
              onChange={set('phone')}
              placeholder="10-digit number"
              hint="Optional. Used only for account notices."
              error={fieldErrors.phone}
              leadingIcon={<Phone className="h-4 w-4" />}
            />
          </div>

          <Input
            label="Email address"
            type="email"
            required
            inputMode="email"
            autoComplete="email"
            value={form.email}
            onChange={set('email')}
            placeholder="you@example.com"
            error={fieldErrors.email}
            leadingIcon={<Mail className="h-4 w-4" />}
          />

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="relative">
              <Input
                label="Password"
                type={showPassword ? 'text' : 'password'}
                required
                autoComplete="new-password"
                value={form.password}
                onChange={set('password')}
                placeholder="Create a password"
                error={fieldErrors.password}
                leadingIcon={<LockKeyhole className="h-4 w-4" />}
                className="pr-11"
              />
              <button
                type="button"
                onClick={() => setShowPassword((value) => !value)}
                className="absolute right-2 top-[30px] rounded-lg p-1.5 text-slate-500 transition-colors hover:bg-slate-50 hover:text-slate-900"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            <Input
              label="Confirm password"
              type={showPassword ? 'text' : 'password'}
              required
              autoComplete="new-password"
              value={form.confirm_password}
              onChange={set('confirm_password')}
              placeholder="Repeat the password"
              error={fieldErrors.confirm_password}
              leadingIcon={<LockKeyhole className="h-4 w-4" />}
            />
          </div>

          <ul className="flex flex-wrap gap-x-4 gap-y-1.5">
            {checks.map((check) => (
              <li
                key={check.label}
                className={`flex items-center gap-1.5 text-[11px] font-semibold ${
                  check.ok ? 'text-emerald-600' : 'text-slate-400'
                }`}
              >
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden />
                {check.label}
              </li>
            ))}
          </ul>
        </fieldset>

        <fieldset className="space-y-4 border-t border-slate-200 pt-5">
          <legend className="mb-2 flex items-center gap-2 text-[11px] font-extrabold uppercase tracking-wider text-slate-600">
            <MapPin className="h-3.5 w-3.5" aria-hidden />
            Farm location
          </legend>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Select
              label="State"
              placeholder="Select a state"
              value={form.state}
              onChange={set('state')}
              options={STATES.map((state) => ({ value: state, label: state }))}
              error={fieldErrors.state}
            />
            <Input
              label="District"
              value={form.district}
              onChange={set('district')}
              placeholder="e.g. Mandya"
              error={fieldErrors.district}
            />
            <Input
              label="Taluk / block"
              value={form.taluk}
              onChange={set('taluk')}
              placeholder="e.g. Maddur"
              error={fieldErrors.taluk}
            />
            <Input
              label="Village"
              value={form.village}
              onChange={set('village')}
              placeholder="e.g. Kestur"
              error={fieldErrors.village}
            />
            <Input
              label="PIN code"
              inputMode="numeric"
              maxLength={6}
              value={form.pin_code}
              onChange={set('pin_code')}
              placeholder="6 digits"
              error={fieldErrors.pin_code}
            />
            <Input
              label="Land area (acres)"
              type="number"
              min={0}
              step="0.01"
              value={form.land_area_acres}
              onChange={set('land_area_acres')}
              placeholder="e.g. 4.5"
              error={fieldErrors.land_area_acres}
              leadingIcon={<IndianRupee className="h-4 w-4" />}
            />
          </div>
        </fieldset>

        <fieldset className="border-t border-slate-200 pt-5">
          <legend className="mb-2 flex items-center gap-2 text-[11px] font-extrabold uppercase tracking-wider text-slate-600">
            <Sprout className="h-3.5 w-3.5" aria-hidden />
            Crops you grow
          </legend>
          <p className="mb-3 text-[11px] text-slate-500">Optional. You can change this later.</p>

          {cropsError ? (
            <Notice tone="neutral">
              Crop list could not be loaded. You can still finish registration and add crops from
              your profile.
            </Notice>
          ) : crops.length === 0 ? (
            <p className="text-[11px] text-slate-400">Loading crop registry…</p>
          ) : (
            <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
              {crops.map((crop) => {
                const active = selectedCrops.includes(crop.crop_id);
                return (
                  <label
                    key={crop.crop_id}
                    className={`flex cursor-pointer items-center gap-2 rounded-lg border px-2.5 py-2 text-[11px] font-semibold transition-colors ${
                      active
                        ? 'border-emerald-500 bg-emerald-50 text-emerald-700'
                        : 'border-slate-200 bg-slate-50 text-slate-600 hover:border-slate-300'
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={active}
                      onChange={() => toggleCrop(crop.crop_id)}
                      className="h-3.5 w-3.5 rounded border-slate-300 accent-indigo-600"
                    />
                    <span className="truncate">{crop.common_name}</span>
                  </label>
                );
              })}
            </div>
          )}
        </fieldset>

        <label className="flex items-start gap-2.5 border-t border-slate-200 pt-4">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(event) => setConfirmed(event.target.checked)}
            className="mt-0.5 h-4 w-4 shrink-0 rounded border-slate-300 accent-indigo-600"
          />
          <span className="text-[11px] leading-relaxed text-slate-600">
            I confirm the details above are accurate and I understand that AI quality grades are
            experimental decision support, not an official AGMARK certificate.
          </span>
        </label>

        <Button
          type="submit"
          size="lg"
          fullWidth
          loading={submitting}
          trailingIcon={<ArrowRight className="h-4 w-4" />}
        >
          Create farmer account
        </Button>
      </form>
    </AuthLayout>
  );
};

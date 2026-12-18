import React, { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Briefcase,
  Building2,
  CheckCircle2,
  Eye,
  EyeOff,
  Hash,
  LockKeyhole,
  Mail,
  MapPin,
  Phone,
  User,
} from 'lucide-react';
import { AuthLayout } from '../../layouts/AuthLayout';
import { Button, Input, Notice, Select } from '../../components/ui';
import { ApiError } from '../../lib/apiClient';
import { useAuth } from '../../lib/auth';
import { useToast } from '../../lib/toast';
import { ROUTES } from '../../app/paths';

const STATES = [
  'Andhra Pradesh', 'Arunachal Pradesh', 'Assam', 'Bihar', 'Chhattisgarh', 'Goa', 'Gujarat',
  'Haryana', 'Himachal Pradesh', 'Jharkhand', 'Karnataka', 'Kerala', 'Madhya Pradesh',
  'Maharashtra', 'Manipur', 'Meghalaya', 'Mizoram', 'Nagaland', 'Odisha', 'Punjab',
  'Rajasthan', 'Sikkim', 'Tamil Nadu', 'Telangana', 'Tripura', 'Uttar Pradesh', 'Uttarakhand',
  'West Bengal', 'Andaman and Nicobar Islands', 'Chandigarh',
  'Dadra and Nagar Haveli and Daman and Diu', 'Delhi', 'Jammu and Kashmir', 'Ladakh',
  'Lakshadweep', 'Puducherry',
];

const ORGANIZATION_TYPES = [
  { value: 'private_limited', label: 'Private limited company' },
  { value: 'public_limited', label: 'Public limited company' },
  { value: 'partnership', label: 'Partnership firm' },
  { value: 'proprietorship', label: 'Proprietorship' },
  { value: 'cooperative', label: 'Co-operative society' },
  { value: 'fpo', label: 'Farmer producer organization' },
  { value: 'government', label: 'Government agency' },
];

const CATEGORIES = [
  { value: 'food_processing', label: 'Food processing unit' },
  { value: 'flour_mill', label: 'Flour mill' },
  { value: 'rice_mill', label: 'Rice mill' },
  { value: 'oil_processing', label: 'Oil processing unit' },
  { value: 'fruit_processing', label: 'Fruit processing unit' },
  { value: 'vegetable_processing', label: 'Vegetable processing unit' },
  { value: 'dehydration', label: 'Dehydration unit' },
  { value: 'pulp_and_puree', label: 'Pulp & purée unit' },
  { value: 'wholesale_buyer', label: 'Wholesale buyer' },
  { value: 'retail_buyer', label: 'Retail buyer' },
];

interface FormState {
  full_name: string;
  email: string;
  phone: string;
  password: string;
  confirm_password: string;
  organization_name: string;
  organization_type: string;
  gstin: string;
  industry_name: string;
  category: string;
  address_line: string;
  state: string;
  district: string;
  pin_code: string;
  annual_capacity_mt: string;
  business_registration_number: string;
  business_registration_type: string;
  supported_commodities: string;
  processing_capacity_note: string;
}

const EMPTY_FORM: FormState = {
  full_name: '',
  email: '',
  phone: '',
  password: '',
  confirm_password: '',
  organization_name: '',
  organization_type: '',
  gstin: '',
  industry_name: '',
  category: '',
  address_line: '',
  state: '',
  district: '',
  pin_code: '',
  annual_capacity_mt: '',
  business_registration_number: '',
  business_registration_type: '',
  supported_commodities: '',
  processing_capacity_note: '',
};

function passwordChecks(password: string) {
  return [
    { label: 'At least 8 characters', ok: password.length >= 8 },
    { label: 'Contains a letter', ok: /[A-Za-z]/.test(password) },
    { label: 'Contains a digit', ok: /\d/.test(password) },
  ];
}

export const RegisterBuyerPage: React.FC = () => {
  const { registerBuyer } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();

  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [confirmed, setConfirmed] = useState(false);

  const checks = useMemo(() => passwordChecks(form.password), [form.password]);
  const passwordValid = checks.every((item) => item.ok);

  const set = (key: keyof FormState) => (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm((current) => ({ ...current, [key]: event.target.value }));

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setFormError(null);
    setFieldErrors({});

    if (!passwordValid) return setFormError('Choose a password that meets all three requirements.');
    if (form.password !== form.confirm_password) return setFormError('The two passwords do not match.');
    if (!form.category) return setFormError('Select the category that best describes your organization.');
    if (!confirmed) return setFormError('Please confirm that the organization details are accurate.');

    setSubmitting(true);
    try {
      const payload: Record<string, unknown> = {
        email: form.email.trim(),
        password: form.password,
        full_name: form.full_name.trim(),
        organization_name: form.organization_name.trim(),
        industry_name: form.industry_name.trim(),
        category: form.category,
      };
      if (form.phone.trim()) payload.phone = form.phone.trim();
      if (form.organization_type) payload.organization_type = form.organization_type;
      if (form.gstin.trim()) payload.gstin = form.gstin.trim().toUpperCase();
      if (form.address_line.trim()) payload.address_line = form.address_line.trim();
      if (form.state) payload.state = form.state;
      if (form.district.trim()) payload.district = form.district.trim();
      if (form.pin_code.trim()) payload.pin_code = form.pin_code.trim();
      if (form.annual_capacity_mt.trim() && Number.isFinite(Number(form.annual_capacity_mt))) {
        payload.annual_capacity_mt = Number(form.annual_capacity_mt);
      }
      if (form.business_registration_number.trim()) {
        payload.business_registration_number = form.business_registration_number.trim();
      }
      if (form.business_registration_type.trim()) {
        payload.business_registration_type = form.business_registration_type.trim();
      }
      if (form.processing_capacity_note.trim()) {
        payload.processing_capacity_note = form.processing_capacity_note.trim();
      }
      const commodities = form.supported_commodities
        .split(',')
        .map((item) => item.trim())
        .filter(Boolean);
      if (commodities.length) payload.supported_commodities = commodities;

      await registerBuyer(payload);
      toast.success('Buyer account created', {
        description: 'An administrator will review your organization before procurement is enabled.',
      });
      navigate(ROUTES.buyerDashboard, { replace: true });
    } catch (error) {
      if (error instanceof ApiError) {
        setFieldErrors(error.fieldErrors);
        if (error.status === 0) {
          setFormError('The API is unreachable. Start the backend on port 8000 and try again.');
        } else if (error.status === 409) {
          setFormError('An account with this email, phone number or GSTIN already exists.');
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
      eyebrow="Buyer registration"
      title="Register your organization"
      subtitle="Buyer accounts are reviewed by an administrator. You can sign in immediately, but offers, contracts and settlements unlock only after approval."
      footer={
        <>
          Already registered?{' '}
          <Link to={ROUTES.login} className="font-bold text-indigo-600 hover:underline">
            Sign in
          </Link>
          {' · '}
          <Link to={ROUTES.register} className="font-bold text-indigo-600 hover:underline">
            Register as a farmer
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
            <Building2 className="h-3.5 w-3.5" aria-hidden />
            Organization
          </legend>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input
              label="Registered organization name"
              required
              autoComplete="organization"
              value={form.organization_name}
              onChange={set('organization_name')}
              placeholder="Legal entity name"
              error={fieldErrors.organization_name}
              leadingIcon={<Building2 className="h-4 w-4" />}
            />
            <Select
              label="Organization type"
              placeholder="Select a type"
              value={form.organization_type}
              onChange={set('organization_type')}
              options={ORGANIZATION_TYPES}
              error={fieldErrors.organization_type}
            />
            <Input
              label="Procurement / industry name"
              required
              value={form.industry_name}
              onChange={set('industry_name')}
              placeholder="Name used in the buyer directory"
              error={fieldErrors.industry_name}
              leadingIcon={<Briefcase className="h-4 w-4" />}
            />
            <Select
              label="Category"
              required
              placeholder="Select a category"
              value={form.category}
              onChange={set('category')}
              options={CATEGORIES}
              error={fieldErrors.category}
            />
            <Input
              label="GSTIN"
              value={form.gstin}
              onChange={set('gstin')}
              placeholder="15-character GSTIN"
              maxLength={15}
              hint="Optional here; required before contracts are issued."
              error={fieldErrors.gstin}
              leadingIcon={<Hash className="h-4 w-4" />}
            />
            <Input
              label="Annual capacity (MT)"
              type="number"
              min={0}
              step="0.1"
              value={form.annual_capacity_mt}
              onChange={set('annual_capacity_mt')}
              placeholder="Optional"
              error={fieldErrors.annual_capacity_mt}
            />
            <Input
              label="Business registration number"
              value={form.business_registration_number}
              onChange={set('business_registration_number')}
              placeholder="CIN / Udyam / partnership registration"
              hint="Stored for administrator verification. Never shown publicly."
              error={fieldErrors.business_registration_number}
            />
            <Input
              label="Registration type"
              value={form.business_registration_type}
              onChange={set('business_registration_type')}
              placeholder="e.g. private_limited, partnership"
              error={fieldErrors.business_registration_type}
            />
            <Input
              label="Supported commodities"
              value={form.supported_commodities}
              onChange={set('supported_commodities')}
              placeholder="Comma separated crop ids, e.g. crop_tomato, crop_onion"
              hint="Use the platform crop ids your facility actually procures."
              error={fieldErrors.supported_commodities}
            />
            <Input
              label="Processing capacity detail"
              value={form.processing_capacity_note}
              onChange={set('processing_capacity_note')}
              placeholder="e.g. 40 tonnes of fresh produce per day"
              error={fieldErrors.processing_capacity_note}
            />
          </div>
        </fieldset>

        <fieldset className="space-y-4 border-t border-slate-200 pt-5">
          <legend className="mb-2 flex items-center gap-2 text-[11px] font-extrabold uppercase tracking-wider text-slate-600">
            <MapPin className="h-3.5 w-3.5" aria-hidden />
            Registered address
          </legend>

          <Input
            label="Address line"
            autoComplete="street-address"
            value={form.address_line}
            onChange={set('address_line')}
            placeholder="Street, building, area"
            error={fieldErrors.address_line}
          />

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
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
              placeholder="District"
              error={fieldErrors.district}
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
          </div>
        </fieldset>

        <fieldset className="space-y-4 border-t border-slate-200 pt-5">
          <legend className="mb-2 flex items-center gap-2 text-[11px] font-extrabold uppercase tracking-wider text-slate-600">
            <User className="h-3.5 w-3.5" aria-hidden />
            Primary contact & security
          </legend>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input
              label="Contact person"
              required
              autoComplete="name"
              value={form.full_name}
              onChange={set('full_name')}
              placeholder="Full name"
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
              error={fieldErrors.phone}
              leadingIcon={<Phone className="h-4 w-4" />}
            />
          </div>

          <Input
            label="Work email"
            type="email"
            required
            inputMode="email"
            autoComplete="email"
            value={form.email}
            onChange={set('email')}
            placeholder="you@company.com"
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

        <label className="flex items-start gap-2.5 border-t border-slate-200 pt-4">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(event) => setConfirmed(event.target.checked)}
            className="mt-0.5 h-4 w-4 shrink-0 rounded border-slate-300 accent-indigo-600"
          />
          <span className="text-[11px] leading-relaxed text-slate-600">
            I confirm I am authorised to register this organization and that the details provided are
            accurate. Approval is at the platform administrator's discretion.
          </span>
        </label>

        <Button
          type="submit"
          size="lg"
          fullWidth
          loading={submitting}
          trailingIcon={<ArrowRight className="h-4 w-4" />}
        >
          Submit for approval
        </Button>
      </form>
    </AuthLayout>
  );
};

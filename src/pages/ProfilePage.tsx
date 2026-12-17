import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  BadgeCheck,
  Building2,
  CalendarDays,
  KeyRound,
  Mail,
  MapPin,
  Phone,
  ShieldCheck,
  Sprout,
  UserRound,
} from 'lucide-react';
import {
  Button,
  Notice,
  PageHeader,
  ProvenanceBadge,
  SectionCard,
  StatusBadge,
} from '../components/ui';
import { useAuth } from '../lib/auth';
import { dateLabel, humanize, initials } from '../lib/format';
import { ROUTES } from '../app/paths';

const DetailRow: React.FC<{ label: string; value: React.ReactNode }> = ({ label, value }) => (
  <div className="flex items-start justify-between gap-4 py-2">
    <dt className="shrink-0 text-[11px] font-semibold text-slate-500">{label}</dt>
    <dd className="min-w-0 text-right text-xs font-semibold text-slate-900">{value}</dd>
  </div>
);

/**
 * Account profile.
 *
 * Reads the identity that `/auth/me` returns — the same row the API uses for authorisation — so what
 * is shown here cannot drift from the database. Editing endpoints arrive with the farmer/buyer
 * modules; until then the page states that plainly instead of showing inert form fields.
 */
export const ProfilePage: React.FC = () => {
  const { user, farmerProfile, buyerProfile, permissions } = useAuth();
  const navigate = useNavigate();

  if (!user) return null;

  const isBuyer = user.role === 'buyer';

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={isBuyer ? 'Buyer workspace' : 'Account'}
        title="My Profile"
        subtitle="Identity and organization details as stored by the platform."
        icon={<UserRound className="h-6 w-6" />}
        actions={
          <Button variant="outline" onClick={() => navigate(ROUTES.settings)} icon={<KeyRound className="h-4 w-4" />}>
            Security settings
          </Button>
        }
        meta={
          <>
            <ProvenanceBadge provenance="VERIFIED" size="sm" label={`Role: ${humanize(user.role)}`} />
            {user.is_verified ? (
              <ProvenanceBadge provenance="VERIFIED" size="sm" label="Email verified" />
            ) : (
              <ProvenanceBadge provenance="PENDING_VERIFICATION" size="sm" label="Email not verified" />
            )}
            <span className="text-[10.5px] text-slate-500">
              Member since {dateLabel(user.created_at)}
            </span>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <SectionCard
          className="lg:col-span-1"
          title="Account"
          subtitle="Name, contact and access"
          icon={<UserRound className="h-5 w-5" />}
        >
          <div className="mb-4 flex items-center gap-3">
            <span className="flex h-14 w-14 items-center justify-center rounded-lg bg-indigo-600 text-lg font-extrabold text-white">
              {initials(user.full_name)}
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-extrabold text-slate-900">{user.full_name}</p>
              <p className="truncate text-[11px] text-slate-500">{humanize(user.role)} account</p>
            </div>
          </div>

          <dl className="divide-y divide-slate-100">
            <DetailRow
              label="Email"
              value={
                <span className="inline-flex items-center gap-1.5">
                  <Mail className="h-3 w-3 text-slate-500" aria-hidden />
                  {user.email}
                </span>
              }
            />
            <DetailRow
              label="Phone"
              value={
                user.phone ? (
                  <span className="inline-flex items-center gap-1.5">
                    <Phone className="h-3 w-3 text-slate-500" aria-hidden />
                    {user.phone}
                  </span>
                ) : (
                  'Not provided'
                )
              }
            />
            <DetailRow
              label="Status"
              value={<StatusBadge tone={user.is_active ? 'success' : 'neutral'} size="xs">{user.is_active ? 'Active' : 'Deactivated'}</StatusBadge>}
            />
            <DetailRow
              label="Last sign-in"
              value={
                <span className="inline-flex items-center gap-1.5">
                  <CalendarDays className="h-3 w-3 text-slate-500" aria-hidden />
                  {user.created_at ? dateLabel(user.created_at) : '—'}
                </span>
              }
            />
          </dl>

          {permissions.length > 0 && (
            <div className="mt-4 border-t border-slate-100 pt-3">
              <p className="mb-1.5 text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">
                Permissions
              </p>
              <div className="flex flex-wrap gap-1.5">
                {permissions.map((permission) => (
                  <span
                    key={permission}
                    className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[10px] text-slate-600"
                  >
                    {permission}
                  </span>
                ))}
              </div>
            </div>
          )}
        </SectionCard>

        <div className="space-y-6 lg:col-span-2">
          {farmerProfile && (
            <SectionCard
              title="Farmer profile"
              subtitle="Location and land details used to target guidance"
              icon={<Sprout className="h-5 w-5" />}
            >
              <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3">
                <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-emerald-700">
                  Farmer code
                </p>
                <p className="mt-0.5 font-mono text-sm font-bold text-slate-900">
                  {farmerProfile.farmer_code}
                </p>
              </div>
              <dl className="grid grid-cols-1 gap-x-8 divide-y divide-slate-100 sm:grid-cols-2 sm:divide-y-0">
                <div className="divide-y divide-slate-100">
                  <DetailRow label="State" value={farmerProfile.state ?? 'Not provided'} />
                  <DetailRow label="District" value={farmerProfile.district ?? 'Not provided'} />
                  <DetailRow label="Taluk" value={farmerProfile.taluk ?? 'Not provided'} />
                  <DetailRow label="Village" value={farmerProfile.village ?? 'Not provided'} />
                </div>
                <div className="divide-y divide-slate-100">
                  <DetailRow label="PIN code" value={farmerProfile.pin_code ?? 'Not provided'} />
                  <DetailRow
                    label="Land area"
                    value={
                      farmerProfile.land_area_acres != null
                        ? `${farmerProfile.land_area_acres} acres`
                        : 'Not provided'
                    }
                  />
                  <DetailRow
                    label="Farming type"
                    value={farmerProfile.farming_type ? humanize(farmerProfile.farming_type) : 'Not provided'}
                  />
                </div>
              </dl>
            </SectionCard>
          )}

          {buyerProfile && (
            <SectionCard
              title="Organization"
              subtitle="Buyer registration and approval state"
              icon={<Building2 className="h-5 w-5" />}
              actions={
                buyerProfile.is_approved ? (
                  <ProvenanceBadge provenance="VERIFIED" size="sm" label="Approved" />
                ) : (
                  <ProvenanceBadge provenance="PENDING_VERIFICATION" size="sm" label="Pending approval" />
                )
              }
            >
              <dl className="divide-y divide-slate-100">
                <DetailRow label="Buyer code" value={<span className="font-mono">{buyerProfile.buyer_code}</span>} />
                <DetailRow label="Legal name" value={buyerProfile.organization_name} />
                <DetailRow
                  label="Organization type"
                  value={
                    buyerProfile.organization_type
                      ? humanize(buyerProfile.organization_type)
                      : 'Not provided'
                  }
                />
                <DetailRow label="GSTIN" value={buyerProfile.gstin ?? 'Not provided'} />
                <DetailRow label="Contact person" value={buyerProfile.contact_person ?? user.full_name} />
                <DetailRow label="Contact phone" value={buyerProfile.contact_phone ?? user.phone ?? 'Not provided'} />
                <DetailRow label="Contact email" value={buyerProfile.contact_email ?? user.email} />
                <DetailRow label="Verification state" value={humanize(buyerProfile.verification)} />
              </dl>

              {!buyerProfile.is_approved && (
                <Notice tone="warning" title="Procurement tools are locked" className="mt-4">
                  {buyerProfile.rejection_reason
                    ? `An administrator requested changes: ${buyerProfile.rejection_reason}`
                    : 'An administrator must approve this organization before requirements, offers and contracts can be created.'}
                </Notice>
              )}
            </SectionCard>
          )}

          {!farmerProfile && !buyerProfile && (
            <SectionCard
              title="No role-specific profile"
              subtitle="Administrator accounts are not tied to a farmer or buyer profile"
              icon={<ShieldCheck className="h-5 w-5" />}
            >
              <p className="text-xs leading-relaxed text-slate-500">
                Administrator identities are used for platform governance only. Farmer and buyer
                workflows require a role-specific account.
              </p>
            </SectionCard>
          )}

          <Notice tone="neutral" title="Profile editing is not open yet">
            Update endpoints for farmer and buyer profiles are part of the Phase 3 delivery. Your
            details are stored exactly as entered at registration; nothing on this page is editable
            until those endpoints are verified.
          </Notice>
        </div>
      </div>

      <p className="text-center text-[11px] text-slate-500">
        Need to change your password?{' '}
        <Link to="/settings" className="font-bold text-indigo-700 hover:underline">
          Open security settings
        </Link>
      </p>
    </div>
  );
};

export const BuyerProfilePage: React.FC = () => <ProfilePage />;
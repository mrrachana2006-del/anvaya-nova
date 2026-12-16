/**
 * Stage 6.7 — administrator platform overview.
 *
 * Counts and queues come from `/admin/dashboard`, which aggregates persisted
 * rows only. Demonstration industries are counted separately and never enter
 * real industry or commercial totals.
 */
import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  BadgeCheck,
  Building2,
  FileCheck2,
  Handshake,
  ListChecks,
  RefreshCw,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { fetchAdminDashboard, type AdminDashboardSummary } from '../services/dashboard';
import { dateLabel, humanize, inr, relativeTime } from '../lib/format';

function statusChip(status: string): string {
  switch (status) {
    case 'accepted':
    case 'confirmed':
    case 'agreed':
    case 'verified':
      return 'border-[#BBF7D0] bg-[#F0FDF4] text-[#166534]';
    case 'rejected':
    case 'cancelled':
    case 'expired':
    case 'suspended':
      return 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]';
    case 'submitted':
    case 'under_review':
    case 'pending':
    case 'proposal_submitted':
    case 'counter_proposed':
      return 'border-[#FDE68A] bg-[#FFFBEB] text-[#92400E]';
    default:
      return 'border-[#DCEBE0] bg-[#F7FAF8] text-[#355845]';
  }
}

const MetricCard: React.FC<{
  label: string;
  value: React.ReactNode;
  hint?: string;
  icon: React.ReactNode;
}> = ({ label, value, hint, icon }) => (
  <div className="rounded-2xl border border-[#DFEBE3] bg-white p-4 shadow-soft">
    <div className="flex items-center justify-between">
      <span className="text-[10.5px] font-bold uppercase tracking-wide text-[#577B68]">{label}</span>
      <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#E7F6ED] text-[#10703B]">
        {icon}
      </span>
    </div>
    <div className="mt-2 text-2xl font-extrabold leading-none text-[#0A3820]">{value}</div>
    {hint && <p className="mt-1 text-[11px] text-[#64806F]">{hint}</p>}
  </div>
);

export const AdminOverviewPage: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<AdminDashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    fetchAdminDashboard()
      .then((body) => {
        setData(body);
        setError(null);
      })
      .catch((err) => {
        setError(
          err && typeof err === 'object' && 'message' in err
            ? String((err as { message?: unknown }).message ?? 'Dashboard could not be loaded.')
            : 'Dashboard could not be loaded.',
        );
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const counts = data?.counts;

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 rounded-2xl border border-[#DFEBE3] bg-white p-5 shadow-soft sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-[9.5px] font-bold uppercase tracking-[0.18em] text-[#4F8B68]">
            Administration
          </p>
          <h1 className="mt-1 text-xl font-extrabold text-[#0B3D23]">Platform overview</h1>
          <p className="mt-1 text-xs text-[#527663]">
            Accounts, verification queue, procurement requirements and recorded agreements across
            the platform.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="rounded-md border border-[#C2ECCF] bg-[#DCFCE7] px-2 py-0.5 text-[10px] font-bold text-[#15803D]">
            REAL DATA
          </span>
          <button
            onClick={load}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#CFE4D7] bg-[#F0F7F2] px-3 py-2 text-xs font-bold text-[#134D2E] transition-colors hover:bg-[#E3EFE7]"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-[#FDE68A] bg-[#FFFBEB] px-3 py-2 text-[11.5px] text-[#92400E]">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
          <span>{error}</span>
        </div>
      )}

      {loading && !data ? (
        <div className="rounded-2xl border border-[#DFEBE3] bg-white p-6 text-center text-xs text-[#64806F]">
          Loading platform records…
        </div>
      ) : !data ? (
        <div className="rounded-2xl border border-[#DFEBE3] bg-white p-6 text-center text-xs text-[#64806F]">
          No dashboard data is available.
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-6">
            <MetricCard
              label="Accounts"
              value={counts?.users ?? 0}
              hint={`${counts?.farmers ?? 0} farmers · ${counts?.buyers ?? 0} buyers · ${counts?.admins ?? 0} admins`}
              icon={<Users className="h-4 w-4" aria-hidden />}
            />
            <MetricCard
              label="Pending buyers"
              value={counts?.pending_buyer_approvals ?? 0}
              hint="Awaiting administrator approval"
              icon={<ShieldCheck className="h-4 w-4" aria-hidden />}
            />
            <MetricCard
              label="Industries pending review"
              value={counts?.industries_pending_review ?? 0}
              hint={`${counts?.industries_verified ?? 0} verified · ${counts?.industries_rejected ?? 0} rejected`}
              icon={<Building2 className="h-4 w-4" aria-hidden />}
            />
            <MetricCard
              label="Requirements"
              value={counts?.requirements ?? 0}
              hint={`${counts?.enquiries ?? 0} enquiries · ${counts?.negotiations ?? 0} negotiations`}
              icon={<ListChecks className="h-4 w-4" aria-hidden />}
            />
            <MetricCard
              label="Agreements"
              value={counts?.agreements ?? 0}
              hint={`${counts?.agreements_by_status?.confirmed ?? 0} confirmed · ${counts?.agreements_by_status?.in_progress ?? 0} in progress`}
              icon={<Handshake className="h-4 w-4" aria-hidden />}
            />
            <MetricCard
              label="Active agreement value"
              value={inr(counts?.active_agreement_value_inr ?? 0)}
              hint="Confirmed and in-progress only"
              icon={<FileCheck2 className="h-4 w-4" aria-hidden />}
            />
          </div>

          {data.demonstration_notice && (
            <p className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] px-3 py-2 text-[11.5px] text-[#92400E]">
              {data.demonstration_notice} Currently labelled:{' '}
              <strong>{counts?.demonstration_industries ?? 0}</strong>.
            </p>
          )}

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <section className="rounded-2xl border border-[#DFEBE3] bg-white p-5 shadow-soft">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-extrabold text-[#0C3B24]">
                  Industries awaiting review
                </h2>
                <button
                  onClick={() => navigate('/admin/buyers')}
                  className="inline-flex items-center gap-1 text-[11px] font-bold text-[#0D6F39] hover:underline"
                >
                  Open approvals <ArrowRight className="h-3 w-3" aria-hidden />
                </button>
              </div>
              {data.pending_industries.length === 0 ? (
                <p className="mt-3 text-xs text-[#64806F]">
                  No real industry is waiting for verification.
                </p>
              ) : (
                <ul className="mt-3 space-y-2">
                  {data.pending_industries.map((item) => (
                    <li
                      key={item.id}
                      className="rounded-xl border border-[#E7F0EA] bg-[#FAFCFB] p-3 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-[#0D3A24]">{item.industry_name}</span>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[9.5px] font-bold uppercase ${statusChip(item.verification)}`}
                        >
                          {humanize(item.verification)}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-[#527663]">
                        Submitted {relativeTime(item.created_at)}
                        {item.review_started_at
                          ? ` · review started ${relativeTime(item.review_started_at)}`
                          : ''}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="rounded-2xl border border-[#DFEBE3] bg-white p-5 shadow-soft">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-extrabold text-[#0C3B24]">Recent platform activity</h2>
                <BadgeCheck className="h-4 w-4 text-[#4F8B68]" aria-hidden />
              </div>
              {data.recent_activity.length === 0 ? (
                <p className="mt-3 text-xs text-[#64806F]">
                  No enquiry, negotiation or agreement has been recorded yet.
                </p>
              ) : (
                <ul className="mt-3 space-y-2">
                  {data.recent_activity.map((item) => (
                    <li
                      key={`${item.type}-${item.code}`}
                      className="rounded-xl border border-[#E7F0EA] bg-[#FAFCFB] p-3 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <button
                          onClick={() => navigate(item.link)}
                          className="truncate text-left font-bold text-[#0D3A24] hover:underline"
                        >
                          {item.code}
                        </button>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[9.5px] font-bold uppercase ${statusChip(item.status)}`}
                        >
                          {humanize(item.status)}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-[#527663]">
                        {item.summary} · {relativeTime(item.created_at)}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>

          <section className="rounded-2xl border border-[#DFEBE3] bg-white p-5 shadow-soft">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-extrabold text-[#0C3B24]">Upcoming recorded dates</h2>
              <button
                onClick={() => navigate('/negotiations?tab=agreements')}
                className="inline-flex items-center gap-1 text-[11px] font-bold text-[#0D6F39] hover:underline"
              >
                Open agreements <ArrowRight className="h-3 w-3" aria-hidden />
              </button>
            </div>
            {data.recent_agreements.length === 0 ? (
              <p className="mt-3 text-xs text-[#64806F]">No agreements have been recorded yet.</p>
            ) : (
              <ul className="mt-3 grid grid-cols-1 gap-2 md:grid-cols-2">
                {data.recent_agreements.map((item) => (
                  <li
                    key={item.id}
                    className="rounded-xl border border-[#E7F0EA] bg-[#FAFCFB] p-3 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-[#0D3A24]">{item.agreement_code}</span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[9.5px] font-bold uppercase ${statusChip(item.status)}`}
                      >
                        {humanize(item.status)}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-[#527663]">
                      {item.farmer_name ?? 'Farmer'} →{' '}
                      {item.industry_name ?? item.buyer_organization ?? 'Industry'} ·{' '}
                      {inr(item.total_value)}
                    </p>
                    <p className="mt-1 text-[11px] font-bold text-[#0D6F39]">
                      {item.collection_or_delivery_date
                        ? dateLabel(item.collection_or_delivery_date)
                        : 'No collection or delivery date recorded'}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </div>
  );
};

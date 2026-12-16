/**
 * Stage 6.7 — industry (buyer organisation) dashboard.
 *
 * Every figure is an aggregate over persisted records returned by
 * `/buyers/me/dashboard`. No sample demand, offers or counterparties are shown.
 */
import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  FileCheck2,
  Factory,
  Handshake,
  ListChecks,
  MessagesSquare,
  RefreshCw,
  Store,
} from 'lucide-react';
import { useAuth } from '../lib/auth';
import {
  fetchIndustryDashboard,
  type IndustryDashboardSummary,
} from '../services/dashboard';
import { dateLabel, humanize, inr, relativeTime, weight } from '../lib/format';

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
      return 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]';
    case 'information_requested':
    case 'under_review':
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

export const BuyerDashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [data, setData] = useState<IndustryDashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    fetchIndustryDashboard()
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
            Buyer workspace
          </p>
          <h1 className="mt-1 text-xl font-extrabold text-[#0B3D23]">
            {user?.full_name ? `${user.full_name}'s industry dashboard` : 'Industry dashboard'}
          </h1>
          <p className="mt-1 text-xs text-[#527663]">
            Verification, requirements, enquiries, negotiations and recorded agreements from your
            organisation&apos;s stored records.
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
          Loading your organisation&apos;s records…
        </div>
      ) : !data || !data.has_profile ? (
        <div className="rounded-2xl border border-[#DFEBE3] bg-white p-8 text-center">
          <Store className="mx-auto h-8 w-8 text-[#9AB3A4]" aria-hidden />
          <p className="mt-3 text-sm font-bold text-[#204836]">No organisation profile yet</p>
          <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-[#64806F]">
            Register a buyer organisation to see verification, requirements and procurement
            activity here.
          </p>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-6">
            <MetricCard
              label="Industries"
              value={counts?.industries ?? 0}
              hint={`${counts?.verified_industries ?? 0} verified · ${counts?.pending_industries ?? 0} pending`}
              icon={<Factory className="h-4 w-4" aria-hidden />}
            />
            <MetricCard
              label="Requirements"
              value={counts?.requirements ?? 0}
              hint={`${counts?.published_requirements ?? 0} published`}
              icon={<ListChecks className="h-4 w-4" aria-hidden />}
            />
            <MetricCard
              label="Enquiries received"
              value={counts?.enquiries_received ?? 0}
              hint={`${counts?.enquiries_awaiting_response ?? 0} awaiting your response`}
              icon={<MessagesSquare className="h-4 w-4" aria-hidden />}
            />
            <MetricCard
              label="Negotiations"
              value={counts?.negotiations ?? 0}
              hint={`${counts?.active_negotiations ?? 0} active`}
              icon={<Handshake className="h-4 w-4" aria-hidden />}
            />
            <MetricCard
              label="Agreements"
              value={counts?.agreements ?? 0}
              hint={`${counts?.active_agreements ?? 0} confirmed or in progress`}
              icon={<FileCheck2 className="h-4 w-4" aria-hidden />}
            />
            <MetricCard
              label="Active agreement value"
              value={inr(counts?.active_agreement_value_inr ?? 0)}
              hint={`${counts?.upcoming_dates ?? 0} date${(counts?.upcoming_dates ?? 0) === 1 ? '' : 's'} approaching`}
              icon={<Store className="h-4 w-4" aria-hidden />}
            />
          </div>

          {(counts?.demonstration_industries ?? 0) > 0 && (
            <p className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] px-3 py-2 text-[11.5px] text-[#92400E]">
              {counts?.demonstration_industries} demonstration facilit
              {(counts?.demonstration_industries ?? 0) === 1 ? 'y is' : 'ies are'} labelled and
              excluded from real commercial totals. Demonstration records cannot be verified or
              transact.
            </p>
          )}

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <section className="rounded-2xl border border-[#DFEBE3] bg-white p-5 shadow-soft">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-extrabold text-[#0C3B24]">Recent enquiries</h2>
                <button
                  onClick={() => navigate('/industry-connect?tab=enquiries')}
                  className="inline-flex items-center gap-1 text-[11px] font-bold text-[#0D6F39] hover:underline"
                >
                  Open enquiries <ArrowRight className="h-3 w-3" aria-hidden />
                </button>
              </div>
              {data.recent_enquiries.length === 0 ? (
                <p className="mt-3 text-xs text-[#64806F]">No farmer enquiries yet.</p>
              ) : (
                <ul className="mt-3 space-y-2">
                  {data.recent_enquiries.map((item) => (
                    <li
                      key={item.id}
                      className="rounded-xl border border-[#E7F0EA] bg-[#FAFCFB] p-3 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-[#0D3A24]">{item.enquiry_code}</span>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[9.5px] font-bold uppercase ${statusChip(item.status)}`}
                        >
                          {humanize(item.status)}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-[#527663]">
                        {item.farmer_name ?? 'Farmer'} · {humanize(item.crop_id)} ·{' '}
                        {relativeTime(item.created_at)}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="rounded-2xl border border-[#DFEBE3] bg-white p-5 shadow-soft">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-extrabold text-[#0C3B24]">Recent negotiations</h2>
                <button
                  onClick={() => navigate('/negotiations')}
                  className="inline-flex items-center gap-1 text-[11px] font-bold text-[#0D6F39] hover:underline"
                >
                  Open negotiations <ArrowRight className="h-3 w-3" aria-hidden />
                </button>
              </div>
              {data.recent_negotiations.length === 0 ? (
                <p className="mt-3 text-xs text-[#64806F]">No negotiations yet.</p>
              ) : (
                <ul className="mt-3 space-y-2">
                  {data.recent_negotiations.map((item) => (
                    <li
                      key={item.id}
                      className="rounded-xl border border-[#E7F0EA] bg-[#FAFCFB] p-3 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-[#0D3A24]">
                          {item.negotiation_code}
                        </span>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[9.5px] font-bold uppercase ${statusChip(item.status)}`}
                        >
                          {humanize(item.status)}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-[#527663]">
                        {humanize(item.crop_id)} · updated {relativeTime(item.updated_at)}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>

          <section className="rounded-2xl border border-[#DFEBE3] bg-white p-5 shadow-soft">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-extrabold text-[#0C3B24]">Upcoming agreement dates</h2>
              <button
                onClick={() => navigate('/negotiations?tab=agreements')}
                className="inline-flex items-center gap-1 text-[11px] font-bold text-[#0D6F39] hover:underline"
              >
                Open agreements <ArrowRight className="h-3 w-3" aria-hidden />
              </button>
            </div>
            {data.upcoming_agreements.length === 0 ? (
              <p className="mt-3 text-xs text-[#64806F]">
                No confirmed or in-progress agreement has a collection or delivery date in the next
                two weeks.
              </p>
            ) : (
              <div className="mt-3 grid grid-cols-1 gap-2 md:grid-cols-2">
                {data.upcoming_agreements.map((item) => (
                  <div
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
                      {item.farmer_name ?? 'Farmer'} · {weight(item.quantity_kg)} ·{' '}
                      {inr(item.total_value)}
                    </p>
                    <p className="mt-1 text-[11px] font-bold text-[#0D6F39]">
                      {dateLabel(item.collection_or_delivery_date)}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
};

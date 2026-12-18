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
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  Notice,
  PageHeader,
  ProvenanceBadge,
  SectionCard,
  StatusBadge,
} from '../components/ui';

function statusTone(status: string): 'success' | 'warning' | 'danger' | 'info' | 'neutral' {
  switch (status) {
    case 'accepted':
    case 'confirmed':
    case 'agreed':
    case 'verified':
      return 'success';
    case 'rejected':
    case 'cancelled':
    case 'expired':
      return 'danger';
    case 'information_requested':
    case 'under_review':
    case 'proposal_submitted':
    case 'counter_proposed':
      return 'warning';
    default:
      return 'neutral';
  }
}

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
    <div className="space-y-6">
      <PageHeader
        title={user?.full_name ? `${user.full_name}'s industry dashboard` : 'Industry dashboard'}
        subtitle="Verification, requirements, enquiries, negotiations and recorded agreements from your organisation's stored records."
        eyebrow="Buyer workspace"
        icon={<Store className="h-6 w-6" />}
        actions={
          <Button
            variant="outline"
            onClick={load}
            icon={<RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />}
            disabled={loading}
          >
            Refresh
          </Button>
        }
        meta={
          <ProvenanceBadge provenance="REAL_DATA" size="xs" />
        }
      />

      {error ? (
        <ErrorState title="Dashboard could not be loaded" message={error} onRetry={load} />
      ) : loading && !data ? (
        <LoadingState label="Loading your organisation's records…" />
      ) : !data || !data.has_profile ? (
        <EmptyState
          title="No organisation profile yet"
          message="Register a buyer organisation to see verification, requirements and procurement activity here."
          icon={<Store className="h-6 w-6" />}
        />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-6">
            <Card className="p-4">
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] font-bold uppercase tracking-wide text-slate-500">Industries</span>
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                  <Factory className="h-4 w-4" aria-hidden />
                </span>
              </div>
              <div className="mt-2 text-2xl font-extrabold leading-none text-slate-900">{counts?.industries ?? 0}</div>
              <p className="mt-1 text-[11px] text-slate-500">{counts?.verified_industries ?? 0} verified · {counts?.pending_industries ?? 0} pending</p>
            </Card>
            <Card className="p-4">
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] font-bold uppercase tracking-wide text-slate-500">Requirements</span>
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                  <ListChecks className="h-4 w-4" aria-hidden />
                </span>
              </div>
              <div className="mt-2 text-2xl font-extrabold leading-none text-slate-900">{counts?.requirements ?? 0}</div>
              <p className="mt-1 text-[11px] text-slate-500">{counts?.published_requirements ?? 0} published</p>
            </Card>
            <Card className="p-4">
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] font-bold uppercase tracking-wide text-slate-500">Enquiries received</span>
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                  <MessagesSquare className="h-4 w-4" aria-hidden />
                </span>
              </div>
              <div className="mt-2 text-2xl font-extrabold leading-none text-slate-900">{counts?.enquiries_received ?? 0}</div>
              <p className="mt-1 text-[11px] text-slate-500">{counts?.enquiries_awaiting_response ?? 0} awaiting your response</p>
            </Card>
            <Card className="p-4">
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] font-bold uppercase tracking-wide text-slate-500">Negotiations</span>
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                  <Handshake className="h-4 w-4" aria-hidden />
                </span>
              </div>
              <div className="mt-2 text-2xl font-extrabold leading-none text-slate-900">{counts?.negotiations ?? 0}</div>
              <p className="mt-1 text-[11px] text-slate-500">{counts?.active_negotiations ?? 0} active</p>
            </Card>
            <Card className="p-4">
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] font-bold uppercase tracking-wide text-slate-500">Agreements</span>
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                  <FileCheck2 className="h-4 w-4" aria-hidden />
                </span>
              </div>
              <div className="mt-2 text-2xl font-extrabold leading-none text-slate-900">{counts?.agreements ?? 0}</div>
              <p className="mt-1 text-[11px] text-slate-500">{counts?.active_agreements ?? 0} confirmed or in progress</p>
            </Card>
            <Card className="p-4">
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] font-bold uppercase tracking-wide text-slate-500">Active agreement value</span>
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                  <Store className="h-4 w-4" aria-hidden />
                </span>
              </div>
              <div className="mt-2 text-2xl font-extrabold leading-none text-slate-900">{inr(counts?.active_agreement_value_inr ?? 0)}</div>
              <p className="mt-1 text-[11px] text-slate-500">{counts?.upcoming_dates ?? 0} date{(counts?.upcoming_dates ?? 0) === 1 ? '' : 's'} approaching</p>
            </Card>
          </div>

          {(counts?.demonstration_industries ?? 0) > 0 && (
            <Notice tone="warning">
              {counts?.demonstration_industries} demonstration facilit
              {(counts?.demonstration_industries ?? 0) === 1 ? 'y is' : 'ies are'} labelled and
              excluded from real commercial totals. Demonstration records cannot be verified or
              transact.
            </Notice>
          )}

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <SectionCard
              title="Recent enquiries"
              subtitle={data.recent_enquiries.length === 0 ? 'No farmer enquiries yet.' : undefined}
              icon={<MessagesSquare className="h-5 w-5" />}
              actions={
                <Button variant="ghost" size="sm" onClick={() => navigate('/industry-connect?tab=enquiries')} icon={<ArrowRight className="w-3.5 h-3.5" />}>
                  Open enquiries
                </Button>
              }
            >
              {data.recent_enquiries.length === 0 ? null : (
                <ul className="mt-3 space-y-2">
                  {data.recent_enquiries.map((item) => (
                    <li
                      key={item.id}
                      className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-slate-900">{item.enquiry_code}</span>
                        <StatusBadge tone={statusTone(item.status)} size="xs">
                          {humanize(item.status)}
                        </StatusBadge>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-500">
                        {item.farmer_name ?? 'Farmer'} · {humanize(item.crop_id)} ·{' '}
                        {relativeTime(item.created_at)}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </SectionCard>

            <SectionCard
              title="Recent negotiations"
              subtitle={data.recent_negotiations.length === 0 ? 'No negotiations yet.' : undefined}
              icon={<Handshake className="h-5 w-5" />}
              actions={
                <Button variant="ghost" size="sm" onClick={() => navigate('/negotiations')} icon={<ArrowRight className="w-3.5 h-3.5" />}>
                  Open negotiations
                </Button>
              }
            >
              {data.recent_negotiations.length === 0 ? null : (
                <ul className="mt-3 space-y-2">
                  {data.recent_negotiations.map((item) => (
                    <li
                      key={item.id}
                      className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-slate-900">
                          {item.negotiation_code}
                        </span>
                        <StatusBadge tone={statusTone(item.status)} size="xs">
                          {humanize(item.status)}
                        </StatusBadge>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-500">
                        {humanize(item.crop_id)} · updated {relativeTime(item.updated_at)}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </SectionCard>
          </div>

          <SectionCard
            title="Upcoming agreement dates"
            subtitle={data.upcoming_agreements.length === 0 ? 'No confirmed or in-progress agreement has a collection or delivery date in the next two weeks.' : undefined}
            icon={<FileCheck2 className="h-5 w-5" />}
            actions={
              <Button variant="ghost" size="sm" onClick={() => navigate('/negotiations?tab=agreements')} icon={<ArrowRight className="w-3.5 h-3.5" />}>
                Open agreements
              </Button>
            }
          >
            {data.upcoming_agreements.length === 0 ? null : (
              <div className="mt-3 grid grid-cols-1 gap-2 md:grid-cols-2">
                {data.upcoming_agreements.map((item) => (
                  <div
                    key={item.id}
                    className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-slate-900">{item.agreement_code}</span>
                      <StatusBadge tone={statusTone(item.status)} size="xs">
                        {humanize(item.status)}
                      </StatusBadge>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-500">
                      {item.farmer_name ?? 'Farmer'} · {weight(item.quantity_kg)} ·{' '}
                      {inr(item.total_value)}
                    </p>
                    <p className="mt-1 text-[11px] font-bold text-emerald-700">
                      {dateLabel(item.collection_or_delivery_date)}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </SectionCard>
        </>
      )}
    </div>
  );
};

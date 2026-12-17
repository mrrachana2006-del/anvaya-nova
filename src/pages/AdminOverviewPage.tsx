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
    case 'suspended':
      return 'danger';
    case 'submitted':
    case 'under_review':
    case 'pending':
    case 'proposal_submitted':
    case 'counter_proposed':
      return 'warning';
    default:
      return 'neutral';
  }
}

const MetricCard: React.FC<{
  label: string;
  value: React.ReactNode;
  hint?: string;
  icon: React.ReactNode;
}> = ({ label, value, hint, icon }) => (
  <Card className="p-4">
    <div className="flex items-center justify-between">
      <span className="text-[10.5px] font-bold uppercase tracking-wide text-slate-500">{label}</span>
      <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
        {icon}
      </span>
    </div>
    <div className="mt-2 text-2xl font-extrabold leading-none text-slate-900">{value}</div>
    {hint && <p className="mt-1 text-[11px] text-slate-500">{hint}</p>}
  </Card>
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
    <div className="space-y-6">
      <PageHeader
        title="Platform overview"
        subtitle="Accounts, verification queue, procurement requirements and recorded agreements across the platform."
        eyebrow="Administration"
        icon={<ShieldCheck className="h-6 w-6" />}
        actions={
          <>
            <ProvenanceBadge provenance="REAL_DATA" size="xs" />
            <Button variant="outline" onClick={load} icon={<RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />} disabled={loading}>
              Refresh
            </Button>
          </>
        }
      />

      {error ? (
        <ErrorState title="Dashboard could not be loaded" message={error} onRetry={load} />
      ) : loading && !data ? (
        <LoadingState label="Loading platform records…" />
      ) : !data ? (
        <EmptyState title="No dashboard data" message="No dashboard data is available." />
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
            <Notice tone="warning">
              {data.demonstration_notice} Currently labelled:{' '}
              <strong>{counts?.demonstration_industries ?? 0}</strong>.
            </Notice>
          )}

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <SectionCard
              title="Industries awaiting review"
              subtitle={data.pending_industries.length === 0 ? 'No real industry is waiting for verification.' : undefined}
              icon={<Building2 className="h-5 w-5" />}
              actions={
                <Button variant="ghost" size="sm" onClick={() => navigate('/admin/buyers')} icon={<ArrowRight className="w-3.5 h-3.5" />}>
                  Open approvals
                </Button>
              }
            >
              {data.pending_industries.length === 0 ? null : (
                <ul className="mt-3 space-y-2">
                  {data.pending_industries.map((item) => (
                    <li key={item.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-slate-900">{item.industry_name}</span>
                        <StatusBadge tone={statusTone(item.verification)} size="xs">
                          {humanize(item.verification)}
                        </StatusBadge>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-500">
                        Submitted {relativeTime(item.created_at)}
                        {item.review_started_at
                          ? ` · review started ${relativeTime(item.review_started_at)}`
                          : ''}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </SectionCard>

            <SectionCard
              title="Recent platform activity"
              subtitle={data.recent_activity.length === 0 ? 'No enquiry, negotiation or agreement has been recorded yet.' : undefined}
              icon={<BadgeCheck className="h-5 w-5" />}
            >
              {data.recent_activity.length === 0 ? null : (
                <ul className="mt-3 space-y-2">
                  {data.recent_activity.map((item) => (
                    <li key={`${item.type}-${item.code}`} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <Button variant="ghost" className="p-0 h-auto truncate text-left font-bold text-slate-900 hover:underline" onClick={() => navigate(item.link)}>
                          {item.code}
                        </Button>
                        <StatusBadge tone={statusTone(item.status)} size="xs">
                          {humanize(item.status)}
                        </StatusBadge>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-500">
                        {item.summary} · {relativeTime(item.created_at)}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </SectionCard>
          </div>

          <SectionCard
            title="Upcoming recorded dates"
            subtitle={data.recent_agreements.length === 0 ? 'No agreements have been recorded yet.' : undefined}
            icon={<FileCheck2 className="h-5 w-5" />}
            actions={
              <Button variant="ghost" size="sm" onClick={() => navigate('/negotiations?tab=agreements')} icon={<ArrowRight className="w-3.5 h-3.5" />}>
                Open agreements
              </Button>
            }
          >
            {data.recent_agreements.length === 0 ? null : (
              <ul className="mt-3 grid grid-cols-1 gap-2 md:grid-cols-2">
                {data.recent_agreements.map((item) => (
                  <li key={item.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-slate-900">{item.agreement_code}</span>
                      <StatusBadge tone={statusTone(item.status)} size="xs">
                        {humanize(item.status)}
                      </StatusBadge>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-500">
                      {item.farmer_name ?? 'Farmer'} →{' '}
                      {item.industry_name ?? item.buyer_organization ?? 'Industry'} ·{' '}
                      {inr(item.total_value)}
                    </p>
                    <p className="mt-1 text-[11px] font-bold text-emerald-700">
                      {item.collection_or_delivery_date
                        ? dateLabel(item.collection_or_delivery_date)
                        : 'No collection or delivery date recorded'}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </SectionCard>
        </>
      )}
    </div>
  );
};

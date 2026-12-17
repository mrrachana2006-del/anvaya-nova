import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Sparkles,
  ArrowRight,
  TrendingUp,
  Truck,
  FileCheck,
  Factory,
  RefreshCw,
  ExternalLink,
  ShieldCheck,
  Thermometer,
  Droplets,
  AlertTriangle,
  RotateCw,
  MapPin,
  Calendar,
  Layers,
  Info,
  ChevronRight,
  ArrowUpRight,
  Sprout,
} from 'lucide-react';
import { CircularFreshnessScore } from '../components/charts/CircularFreshnessScore';
import { APMCPriceTrajectoryChart } from '../components/charts/APMCPriceTrajectoryChart';
import { DisclaimerBanner } from '../components/common/DisclaimerBanner';
import { Modal } from '../components/common/Modal';
import { LotInfo, PageId } from '../data/types';
import telemetryImg from '../assets/images/telemetry_box.png';
import { getHealth, getCropDetails, getIncomingContracts, CropDetailResponse, HealthResponse } from '../services/api';
import { canConfirmContract } from '../lib/contracts';
import type { ContractRecord } from '../data/types';
import { api } from '../lib/apiClient';
import { useAuth } from '../lib/auth';
import {
  Card,
  SectionCard,
  HeroMetricCard,
  PageHeader,
  Button,
  ProvenanceBadge,
  StatusBadge,
  StatCard,
} from '../components/ui';

interface FarmerDashboardProps {
  currentLot: LotInfo;
  onNavigate: (page: PageId) => void;
  onOpenLotModal: () => void;
}

export const FarmerDashboardPage: React.FC<FarmerDashboardProps> = ({
  currentLot,
  onNavigate,
  onOpenLotModal,
}) => {
  const [activeLogModal, setActiveLogModal] = useState(false);
  const [bookingModal, setBookingModal] = useState<string | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [crop, setCrop] = useState<CropDetailResponse | null>(null);
  const [isRefreshingClusters, setIsRefreshingClusters] = useState(false);
  const [reeferReserved, setReeferReserved] = useState(false);
  const [showReeferConfirmModal, setShowReeferConfirmModal] = useState(false);
  const { user, farmerProfile } = useAuth();
  const navigate = useNavigate();
  const [realDashboard, setRealDashboard] = useState<any | null>(null);
  const [contracts, setContracts] = useState<ContractRecord[]>([]);

  useEffect(() => {
    let mounted = true;
    getIncomingContracts()
      .then((res) => {
        if (mounted) setContracts(res.items ?? []);
      })
      .catch(() => {});
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    let mounted = true;
    api.get<any>('/farmers/me/dashboard').then((d) => { if (mounted) setRealDashboard(d); }).catch(() => {});
    return () => { mounted = false; };
  }, []);

  // The name the farmer registered with. Falls back to a neutral greeting only while /auth/me loads.
  const displayName = user?.full_name?.trim() || 'Farmer';
  const farmPlace =
    [farmerProfile?.village, farmerProfile?.district].filter(Boolean).join(', ') ||
    currentLot.location;

  const handleRefreshClusters = () => {
    setIsRefreshingClusters(true);
    setTimeout(() => {
      setIsRefreshingClusters(false);
    }, 800);
  };

  useEffect(() => {
    let mounted = true;
    Promise.all([
      getHealth().catch(() => null),
      getCropDetails('crop_tomato').catch(() => null),
    ]).then(([healthRes, cropRes]) => {
      if (mounted) {
        if (healthRes) setHealth(healthRes);
        if (cropRes) setCrop(cropRes);
      }
    });
    return () => {
      mounted = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <PageHeader
        title="Dashboard"
        subtitle="Your farm overview, market intelligence, and recommended actions"
        eyebrow="Farmer"
        icon={<Sprout className="h-6 w-6" />}
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={onOpenLotModal}
            icon={<RotateCw className="w-3.5 h-3.5" />}
          >
            Switch Lot
          </Button>
        }
      />

      {/* Greeting + Status Banner */}
      <Card className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-5">
        <div className="flex-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2.5 mb-1.5">
            <h2 className="text-lg md:text-xl font-extrabold text-slate-900 tracking-tight">
              Namaste, {displayName}
            </h2>
            <StatusBadge
              tone={health ? 'success' : 'neutral'}
              dot
              size="sm"
            >
              {health ? 'Service online' : 'Service not connected'}
            </StatusBadge>
            <ProvenanceBadge provenance="DEMONSTRATION" size="xs" />
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <span className="font-semibold text-slate-700">
              {crop ? `${currentLot.name} • ${crop.common_name}` : currentLot.name}
            </span>
            <span>•</span>
            <span>{currentLot.weightKg.toLocaleString()} kg in this lot</span>
            <span>•</span>
            <span className="flex items-center gap-1 text-slate-600">
              <MapPin className="w-3.5 h-3.5 text-emerald-600" />
              {farmPlace}
            </span>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-2.5 shrink-0">
          <Button
            variant="secondary"
            size="sm"
            onClick={onOpenLotModal}
            icon={<RotateCw className="w-3.5 h-3.5" />}
          >
            Switch Lot
          </Button>
          <Button
            size="sm"
            onClick={() => onNavigate('quality-analyzer')}
            icon={<Sparkles className="w-3.5 h-3.5" />}
          >
            Check tomato quality
          </Button>
        </div>
      </Card>

      {/* Real, database-backed summary */}
      {realDashboard && (
        <SectionCard
          title="Your real data (from your account)"
          subtitle="Live figures from your farmer profile and listings"
          icon={<ShieldCheck className="h-5 w-5" />}
          actions={
            <ProvenanceBadge provenance="REAL_DATA" size="xs" />
          }
        >
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div>
              <span className="text-slate-500 block">Farmer code</span>
              <strong className="text-slate-900">{realDashboard.profile?.farmer_code ?? '—'}</strong>
            </div>
            <div>
              <span className="text-slate-500 block">Registered crops</span>
              <strong className="text-slate-900">{realDashboard.crops?.length ?? 0}</strong>
            </div>
            <div>
              <span className="text-slate-500 block">Quality scans saved</span>
              <strong className="text-slate-900">{realDashboard.quality_analyses_count ?? 0}</strong>
            </div>
            <div>
              <span className="text-slate-500 block">Produce listings</span>
              <strong className="text-slate-900">
                {realDashboard.listings_count ?? realDashboard.listings?.length ?? 0}
              </strong>
            </div>
          </div>
          {(realDashboard.listings_count ?? realDashboard.listings?.length ?? 0) > 0 && (
            <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
              <span className="font-bold text-slate-700">Your listing statuses:</span>
              {(['active', 'partially_available', 'inactive', 'sold', 'draft', 'withdrawn', 'expired'] as const).map((status) => (
                <span
                  key={status}
                  className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 font-semibold capitalize"
                >
                  {status.replace(/_/g, ' ')}: {realDashboard.listing_status_counts?.[status] ?? 0}
                </span>
              ))}
              <span className="font-bold text-slate-700">Available in stock:</span>
              <strong className="text-slate-900">
                {Number(realDashboard.available_stock_kg ?? 0).toLocaleString()}{' '}
                kg
              </strong>
            </div>
          )}
          <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
            <span className="font-bold text-slate-700">Contracts:</span>
            <StatusBadge tone="neutral" size="xs">total {contracts.length}</StatusBadge>
            <StatusBadge
              tone="warning"
              size="xs"
            >
              awaiting you {contracts.filter((c) => canConfirmContract(c, 'farmer')).length}
            </StatusBadge>
            <StatusBadge tone="success" size="xs">
              confirmed {contracts.filter((c) => c.status === 'confirmed').length}
            </StatusBadge>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => onNavigate('contracts')}
            >
              Open contracts
            </Button>
          </div>
          {realDashboard.latest_analysis && (
            <p className="text-xs text-slate-500 mt-3">
              Latest scan: {realDashboard.latest_analysis.analysis_code} — {realDashboard.latest_analysis.detected_count} tomatoes detected
              ({realDashboard.latest_analysis.grade_a_count}A / {realDashboard.latest_analysis.grade_b_count}B / {realDashboard.latest_analysis.grade_c_count}C / {realDashboard.latest_analysis.reject_count} reject) on {new Date(realDashboard.latest_analysis.created_at).toLocaleString()}.
            </p>
          )}
          {realDashboard.notifications?.length > 0 && (
            <div className="mt-3 space-y-1">
              {realDashboard.notifications.slice(0, 5).map((n: any) => (
                <div key={n.id} className="text-[11px] text-slate-600 flex items-center gap-2">
                  <span className={`w-1.5 h-1.5 rounded-full ${n.severity === 'critical' ? 'bg-rose-600' : 'bg-emerald-600'}`} />
                  <strong>{n.title}</strong> — {n.body}
                </div>
              ))}
            </div>
          )}
        </SectionCard>
      )}

      {/* Stage 6.7 — enquiries, negotiations and agreements from persisted records */}
      {realDashboard?.summary && (
        <SectionCard
          title="Enquiries, negotiations &amp; agreements"
          subtitle="Live counts from your Industry Connect inbox"
          icon={<Layers className="h-5 w-5" />}
          actions={
            <ProvenanceBadge provenance="REAL_DATA" size="xs" />
          }
        >
          {!realDashboard.summary.has_profile ? (
            <p className="text-xs text-slate-500">
              No farmer profile is linked to this account yet.
            </p>
          ) : (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
                {[
                  {
                    label: 'Enquiries',
                    value: realDashboard.summary.counts.enquiries,
                    hint: `${realDashboard.summary.counts.enquiries_awaiting_information} awaiting info`,
                  },
                  {
                    label: 'Negotiations',
                    value: realDashboard.summary.counts.negotiations,
                    hint: `${realDashboard.summary.counts.active_negotiations} active`,
                  },
                  {
                    label: 'Agreements',
                    value: realDashboard.summary.counts.agreements,
                    hint: `${realDashboard.summary.counts.active_agreements} confirmed/in progress`,
                  },
                  {
                    label: 'Upcoming dates',
                    value: realDashboard.summary.counts.upcoming_dates,
                    hint: 'Next 14 days',
                  },
                  {
                    label: 'Available stock',
                    value: `${Number(realDashboard.summary.counts.available_stock_kg ?? 0).toLocaleString()} kg`,
                    hint: 'Open listings',
                  },
                  {
                    label: 'Unread alerts',
                    value: realDashboard.summary.counts.unread_notifications,
                    hint: 'In-app inbox',
                  },
                ].map((metric) => (
                  <Card key={metric.label} className="p-3" padded>
                    <span className="block text-[10px] font-extrabold uppercase tracking-wider text-slate-500">
                      {metric.label}
                    </span>
                    <strong className="mt-1 block text-lg font-extrabold text-slate-900 tabular-nums">
                      {metric.value}
                    </strong>
                    <span className="mt-0.5 block text-[10.5px] text-slate-500">{metric.hint}</span>
                  </Card>
                ))}
              </div>

              <div className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-3">
                <Card className="p-3" padded>
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-extrabold text-slate-900">Recent enquiries</span>
                    <Button variant="ghost" size="sm" onClick={() => navigate('/industry-connect?tab=enquiries')}>
                      Open enquiries
                    </Button>
                  </div>
                  {realDashboard.summary.recent_enquiries?.length ? (
                    <ul className="mt-2 space-y-1.5">
                      {realDashboard.summary.recent_enquiries.slice(0, 3).map((item: any) => (
                        <li key={item.id} className="text-[11px] text-slate-500">
                          <Button
                            variant="ghost"
                            size="sm"
                            className="p-0 h-auto font-bold text-slate-900"
                            onClick={() => navigate(item.link || '/industry-connect?tab=enquiries')}
                          >
                            {item.enquiry_code}
                          </Button>{' '}
                          · {item.industry_name ?? 'Industry'} ·{' '}
                          <span className="capitalize">{String(item.status).replace(/_/g, ' ')}</span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-[11px] text-slate-500">No enquiries yet.</p>
                  )}
                </Card>

                <Card className="p-3" padded>
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-extrabold text-slate-900">Upcoming agreement dates</span>
                    <Button variant="ghost" size="sm" onClick={() => navigate('/negotiations?tab=agreements')}>
                      Open agreements
                    </Button>
                  </div>
                  {realDashboard.summary.upcoming_agreements?.length ? (
                    <ul className="mt-2 space-y-1.5">
                      {realDashboard.summary.upcoming_agreements.slice(0, 3).map((item: any) => (
                        <li key={item.id} className="text-[11px] text-slate-500">
                          <Button
                            variant="ghost"
                            size="sm"
                            className="p-0 h-auto font-bold text-slate-900"
                            onClick={() => navigate(item.link || '/negotiations?tab=agreements')}
                          >
                            {item.agreement_code}
                          </Button>{' '}
                          · {item.collection_or_delivery_date}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-[11px] text-slate-500">
                      No confirmed agreement has a date in the next two weeks.
                    </p>
                  )}
                </Card>
              </div>
            </>
          )}
        </SectionCard>
      )}

      {/* Demonstration data notice */}
      <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-[11.5px] text-amber-800 flex items-start gap-2">
        <Info className="w-4 h-4 shrink-0 mt-0.5" />
        <span>
          The cards below are <strong>DEMONSTRATION / SAMPLE DATA</strong> for layout illustration. They are not your real farm data. Real figures appear in the panels above.
        </span>
      </div>

      {/* 4 Metric KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* 1. Freshness Index */}
        <Card className="flex flex-col justify-between" padded>
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-1.5">
              <span className="text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">
                Freshness
              </span>
              <ProvenanceBadge provenance="SIMULATED_DATA" size="xs" />
            </div>
            <div className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
              <ShieldCheck className="w-3.5 h-3.5" />
            </div>
          </div>
          <div className="flex items-center gap-4 my-1">
            <CircularFreshnessScore score={currentLot.freshnessScore} gradeBadge="A+" size={84} />
            <div>
              <div className="text-2xl font-extrabold text-slate-900 leading-none tabular-nums">
                {currentLot.freshnessScore}%
              </div>
              <span className="text-xs font-semibold text-emerald-700 block mt-1">
                High Commercial Grade
              </span>
            </div>
          </div>
          <div className="flex items-center justify-between pt-3 border-t border-slate-100 text-xs mt-3">
            <span className="text-slate-700 font-bold">128 Marketable Fresh</span>
            <span className="text-rose-600 font-semibold">14 Minor Defects</span>
          </div>
        </Card>

        {/* 2. Lot Quality Breakdown */}
        <Card className="flex flex-col justify-between" padded>
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-1.5">
              <span className="text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">
                Quality by grade
              </span>
              <ProvenanceBadge provenance="SIMULATED_DATA" size="xs" />
            </div>
            <span className="text-[11px] font-mono font-bold text-slate-700 tabular-nums">
              {currentLot.weightKg.toLocaleString()} kg Total
            </span>
          </div>

          {/* Stacked bar */}
          <div className="w-full h-3 rounded-full overflow-hidden flex bg-slate-100 my-2">
            <div style={{ width: '48%' }} className="bg-emerald-700" title="Gr A 48%" />
            <div style={{ width: '32%' }} className="bg-amber-500" title="Gr B 32%" />
            <div style={{ width: '14%' }} className="bg-amber-700" title="Gr C 14%" />
            <div style={{ width: '6%' }} className="bg-rose-600" title="Culls 6%" />
          </div>

          {/* Breakdown Items */}
          <div className="grid grid-cols-2 gap-2 text-xs pt-1">
            <div className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-emerald-700" />
              <span className="text-slate-700">
                Gr A: <strong className="tabular-nums">1,200 kg</strong> (48%)
              </span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-amber-500" />
              <span className="text-slate-700">
                Gr B: <strong className="tabular-nums">800 kg</strong> (32%)
              </span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-amber-700" />
              <span className="text-slate-700">
                Gr C: <strong className="tabular-nums">350 kg</strong> (14%)
              </span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-rose-600" />
              <span className="text-slate-700">
                Culls: <strong className="tabular-nums">150 kg</strong> (6%)
              </span>
            </div>
          </div>
        </Card>

        {/* 3. Kolar APMC Benchmark */}
        <Card className="flex flex-col justify-between" padded>
          <div className="flex items-center justify-between mb-1">
            <div className="flex items-center gap-1.5">
              <span className="text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">
                Today's market price
              </span>
              <ProvenanceBadge provenance="SIMULATED_DATA" size="xs" />
            </div>
            <span className="text-xs font-bold text-emerald-700 flex items-center gap-0.5">
              <TrendingUp className="w-3.5 h-3.5" />
              +₹180 vs y'day
            </span>
          </div>

          <div className="my-1">
            <div className="flex items-baseline gap-1">
              <span className="text-2xl font-extrabold text-slate-900 tabular-nums">₹2,450</span>
              <span className="text-xs text-slate-500">/ Qtl (Modal)</span>
            </div>
            <div className="text-xs text-slate-500 mt-0.5">
              7-Day Moving Avg: <strong className="tabular-nums">₹2,380</strong> / Qtl
            </div>
          </div>

          <div className="flex items-center justify-between pt-3 border-t border-slate-100 text-xs">
            <span className="text-slate-500">Arrival Volume</span>
            <span className="font-bold text-slate-900 tabular-nums">1,420 Quintals</span>
          </div>
        </Card>

        {/* 4. Gross Arbitrage Yield — Hero Indigo Gradient Card */}
        <HeroMetricCard
          label="More money by sorting"
          value="₹66,450"
          delta="↑ +₹13,950 (+26.5%) vs Unsorted Sale"
          provenance={<ProvenanceBadge provenance="SIMULATED_DATA" size="xs" />}
          icon={<TrendingUp className="h-5 w-5" />}
          hint="Unsorted Distress Baseline: ₹52,500"
        />
      </div>

      {/* Main 2-Column Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Main Column (8 cols) */}
        <div className="lg:col-span-8 space-y-6">
          {/* Section 1: Vision AI Telemetry */}
          <SectionCard
            title="What the camera scan found"
            subtitle="Sample photo scan. Upload your own photo in Check quality for a real grade."
            icon={<Sparkles className="h-5 w-5" />}
            actions={
              <>
                <span className="flex items-center gap-1.5 text-xs text-slate-500">
                  Confidence: <strong className="text-slate-900">98.4%</strong>
                </span>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleRefreshClusters}
                  icon={<RefreshCw className={`w-3.5 h-3.5 ${isRefreshingClusters ? 'animate-spin text-emerald-600' : ''}`} />}
                  aria-label="Rescan sample"
                />
              </>
            }
          >
            <div className="grid grid-cols-1 sm:grid-cols-12 gap-5 items-center">
              {/* Tomato scan photo */}
              <div className="sm:col-span-5 relative rounded-lg overflow-hidden border border-slate-200 bg-black">
                <img
                  src={telemetryImg}
                  alt="Vision AI Sample"
                  className="w-full h-48 object-cover"
                />
              </div>

              {/* 3 Metrics */}
              <div className="sm:col-span-7 space-y-3">
                <div className="grid grid-cols-3 gap-2.5">
                  <Card className="p-3" padded>
                    <div className="text-[10.5px] text-slate-500 font-medium leading-none">Skin Firmness</div>
                    <div className="text-lg font-black text-slate-900 mt-1.5 leading-none tabular-nums">4.2</div>
                    <div className="text-[10px] text-slate-500">kg/cm²</div>
                    <div className="text-[10px] font-bold text-emerald-700 mt-1">Optimal Crispness</div>
                  </Card>

                  <Card className="p-3" padded>
                    <div className="text-[10.5px] text-slate-500 font-medium leading-none">Color Uniformity</div>
                    <div className="text-lg font-black text-slate-900 mt-1.5 leading-none tabular-nums">94.6%</div>
                    <div className="text-[10px] font-bold text-emerald-700 mt-2.5">Deep Red / Ripened</div>
                  </Card>

                  <Card className="p-3" padded>
                    <div className="text-[10.5px] text-slate-500 font-medium leading-none">Est. Shelf Life</div>
                    <div className="text-lg font-black text-slate-900 mt-1.5 leading-none tabular-nums">7.5 Days</div>
                    <div className="text-[10px] text-slate-500">Ambient (24°C)</div>
                  </Card>
                </div>

                {/* Downstream Commercial Channel Mapping */}
                <Card className="p-3.5" padded>
                  <div className="flex items-center justify-between text-xs mb-2">
                    <div>
                      <span className="font-bold text-slate-900">Target Commercial Outlets</span>
                      <span className="text-[10px] text-slate-500 ml-1.5">(Grade Mapping)</span>
                    </div>
                    <StatusBadge tone="success" size="xs">94% Marketable Recovery</StatusBadge>
                  </div>
                  <div className="w-full h-2.5 rounded-full overflow-hidden flex bg-slate-100">
                    <div style={{ width: '48%' }} className="bg-emerald-700" title="Tier 1 Retail 48%" />
                    <div style={{ width: '32%' }} className="bg-emerald-500" title="Tier 2 Mandi 32%" />
                    <div style={{ width: '14%' }} className="bg-amber-500" title="Tier 3 Paste 14%" />
                    <div style={{ width: '6%' }} className="bg-rose-600" title="Bio-compost 6%" />
                  </div>
                  <div className="flex items-center justify-between text-[10px] text-slate-500 mt-2">
                    <span>Tier 1 Retail (Fresh)</span>
                    <span>Tier 2 Mandi / HoReCa</span>
                    <span>Tier 3 Paste Processing</span>
                    <span>Bio-compost (Reject)</span>
                  </div>
                </Card>

                {/* Footnote */}
                <div className="flex items-center justify-between text-xs pt-1">
                  <span className="text-slate-600 flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full border border-emerald-600 flex items-center justify-center">
                      <span className="w-1 h-1 rounded-full bg-emerald-600" />
                    </span>
                    Zero synthetic fungicide residue detected on skin surface
                  </span>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => onNavigate('quality-analyzer')}
                    trailingIcon={<ArrowRight className="w-3.5 h-3.5" />}
                  >
                    Full Diagnostic Log
                  </Button>
                </div>
              </div>
            </div>
          </SectionCard>

          {/* Section 2: APMC Price Trends & Dynamic Arbitrage Engine */}
          <SectionCard
            title="Price trends: where to sell"
            subtitle="Compare mandi prices after transport cost"
            icon={<TrendingUp className="h-5 w-5" />}
            actions={
              <>
                <ProvenanceBadge provenance="SIMULATED_DATA" size="xs" />
                <span className="rounded-lg border border-slate-200 bg-slate-50 text-slate-700 text-xs font-bold px-2.5 py-1">
                  7-Day Trajectory
                </span>
              </>
            }
          >
            <div className="space-y-4">
              {/* Trajectory Chart */}
              <APMCPriceTrajectoryChart />

              {/* Comparison Table */}
              <div className="overflow-x-auto rounded-lg border border-slate-200">
                <table className="w-full border-collapse text-xs">
                  <thead className="border-y border-slate-200 bg-slate-50">
                    <tr>
                      <th className="whitespace-nowrap px-4 py-2.5 text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">Mandi Market</th>
                      <th className="whitespace-nowrap px-4 py-2.5 text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">Modal Price (Qtl)</th>
                      <th className="whitespace-nowrap px-4 py-2.5 text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">Net Spread</th>
                      <th className="whitespace-nowrap px-4 py-2.5 text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">Freight &amp; Tolls</th>
                      <th className="whitespace-nowrap px-4 py-2.5 text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">Net Realization</th>
                      <th className="whitespace-nowrap px-4 py-2.5 text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">Optimal Route</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-slate-700">
                    <tr className="hover:bg-slate-50/50 bg-slate-50/50">
                      <td className="py-3 px-3 font-bold flex items-center gap-1.5">
                        <span className="w-2 h-2 rounded-full bg-emerald-600" />
                        Bangalore Yeshwanthpur
                      </td>
                      <td className="py-3 px-3 font-semibold tabular-nums">₹2,600</td>
                      <td className="py-3 px-3 text-emerald-700 font-bold tabular-nums">+₹150 / Qtl</td>
                      <td className="py-3 px-3 text-slate-500 tabular-nums">₹45 / Qtl (68 km)</td>
                      <td className="py-3 px-3 font-black text-slate-900 tabular-nums">₹2,555 / Qtl</td>
                      <td className="py-3 px-3">
                        <StatusBadge tone="success" size="xs">Best Arbitrage</StatusBadge>
                      </td>
                    </tr>
                    <tr className="hover:bg-slate-50/50">
                      <td className="py-3 px-3 font-medium flex items-center gap-1.5">
                        <span className="w-2 h-2 rounded-full bg-slate-900" />
                        Kolar APMC (Local Mandi)
                      </td>
                      <td className="py-3 px-3 font-semibold tabular-nums">₹2,450</td>
                      <td className="py-3 px-3 text-slate-500 tabular-nums">Benchmark</td>
                      <td className="py-3 px-3 text-slate-500 tabular-nums">₹15 / Qtl (12 km)</td>
                      <td className="py-3 px-3 font-bold text-slate-700 tabular-nums">₹2,435 / Qtl</td>
                      <td className="py-3 px-3">
                        <StatusBadge tone="neutral" size="xs">Local Baseline</StatusBadge>
                      </td>
                    </tr>
                    <tr className="hover:bg-slate-50/50">
                      <td className="py-3 px-3 font-medium flex items-center gap-1.5">
                        <span className="w-2 h-2 rounded-full bg-slate-400" />
                        Chintamani APMC
                      </td>
                      <td className="py-3 px-3 font-semibold tabular-nums">₹2,400</td>
                      <td className="py-3 px-3 text-rose-600 font-semibold tabular-nums">-₹50 / Qtl</td>
                      <td className="py-3 px-3 text-slate-500 tabular-nums">₹30 / Qtl (38 km)</td>
                      <td className="py-3 px-3 font-bold text-slate-700 tabular-nums">₹2,370 / Qtl</td>
                      <td className="py-3 px-3">
                        <span className="text-[10.5px] text-slate-500 font-medium">Sub-optimal</span>
                      </td>
                    </tr>
                    <tr className="hover:bg-slate-50/50">
                      <td className="py-3 px-3 font-medium flex items-center gap-1.5">
                        <span className="w-2 h-2 rounded-full bg-slate-400" />
                        Madanapalle APMC (AP)
                      </td>
                      <td className="py-3 px-3 font-semibold tabular-nums">₹2,350</td>
                      <td className="py-3 px-3 text-rose-600 font-semibold tabular-nums">-₹100 / Qtl</td>
                      <td className="py-3 px-3 text-slate-500 tabular-nums">₹60 / Qtl (92 km)</td>
                      <td className="py-3 px-3 font-bold text-slate-700 tabular-nums">₹2,290 / Qtl</td>
                      <td className="py-3 px-3">
                        <span className="text-[10.5px] text-rose-600 font-medium">Avoid (Surplus)</span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </SectionCard>

          {/* Section 3: AI Decision Support — 3 High-Impact Actions */}
          <SectionCard
            title="What you can do next"
            subtitle="Suggestions based on your grade and sample prices"
            icon={<ArrowUpRight className="h-5 w-5" />}
            actions={
              <StatusBadge tone="neutral" size="xs">Sample</StatusBadge>
            }
          >
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-1">
              {/* Action 1 */}
              <Card className="flex flex-col justify-between p-4" padded={false}>
                <div className="p-4">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                      <Truck className="w-4 h-4" />
                    </div>
                    <StatusBadge tone="success" size="xs">+₹7,200 Net</StatusBadge>
                  </div>
                  <h4 className="font-bold text-sm text-slate-900">Haul Grade A to Yeshwanthpur</h4>
                  <p className="text-[11.5px] text-slate-500 mt-1.5 leading-relaxed">
                    Dispatch 1,200 kg high-firmness tomatoes to capture the Bengaluru premium demand cycle before 4 PM.
                  </p>
                </div>
                <Button
                  className="mt-4 w-full"
                  onClick={() => onNavigate('mandi-analysis')}
                  trailingIcon={<ArrowRight className="w-3.5 h-3.5" />}
                >
                  Book Logistics
                </Button>
              </Card>

              {/* Action 2 */}
              <Card className="flex flex-col justify-between p-4 border-amber-100 bg-amber-50" padded={false}>
                <div className="p-4">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-100 text-amber-700">
                      <FileCheck className="w-4 h-4" />
                    </div>
                    <StatusBadge tone="warning" size="xs">DEMONSTRATION</StatusBadge>
                  </div>
                  <h4 className="font-bold text-sm text-slate-900">Lock Kissan Agro Contract</h4>
                  <p className="text-[11.5px] text-slate-500 mt-1.5 leading-relaxed">
                    Illustrative sample scenario — no real contract, payment or escrow is created.
                  </p>
                </div>
                <Button
                  variant="secondary"
                  className="mt-4 w-full"
                  onClick={() => onNavigate('settlement-slip')}
                >
                  Accept Offer
                </Button>
              </Card>

              {/* Action 3 */}
              <Card className="flex flex-col justify-between p-4" padded={false}>
                <div className="p-4">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                      <Factory className="w-4 h-4" />
                    </div>
                    <StatusBadge tone="success" size="xs">+45% Margin</StatusBadge>
                  </div>
                  <h4 className="font-bold text-sm text-slate-900">Grade C Value Addition</h4>
                  <p className="text-[11.5px] text-slate-500 mt-1.5 leading-relaxed">
                    Divert 350 kg Grade C to Kolar FPO aseptic pulping line instead of distress mandi dump at ₹8/kg.
                  </p>
                </div>
                <Button
                  variant="secondary"
                  className="mt-4 w-full"
                  onClick={() => onNavigate('decision-support')}
                  trailingIcon={<ArrowRight className="w-3.5 h-3.5" />}
                >
                  Send to FPO Plant
                </Button>
              </Card>
            </div>
          </SectionCard>
        </div>

        {/* Right Sidebar Column (4 cols) */}
        <div className="lg:col-span-4 space-y-6">
          {/* Institutional Buyers */}
          <SectionCard
            title="Buyers for your produce"
            subtitle="Sample buyers. Real buyers appear here after they register."
            icon={<Factory className="h-5 w-5" />}
            actions={
              <StatusBadge tone="neutral" size="xs">Sample buyers</StatusBadge>
            }
          >
            <div className="space-y-3 pt-1">
              {/* Buyer 1: Kissan Agro Foods */}
              <Card className="p-3.5 space-y-2" padded>
                <div className="flex items-center justify-between">
                  <h4 className="font-bold text-xs text-slate-900 flex items-center gap-1">
                    Kissan Agro Foods Ltd
                    <span className="flex h-3.5 w-3.5 items-center justify-center rounded-full bg-emerald-600 text-white text-[8px]">✓</span>
                  </h4>
                </div>
                <div className="text-[10.5px] text-slate-500">Hosakote Processing Hub (32 km)</div>
                <div className="flex items-center justify-between text-xs pt-1">
                  <div>
                    <span className="text-[10px] text-slate-500 block">Demand Spec</span>
                    <span className="font-bold text-slate-900 tabular-nums">15 MT • Grade B/C</span>
                  </div>
                  <div className="text-right">
                    <span className="text-[10px] text-slate-500 block">Procurement Rate</span>
                    <span className="font-extrabold text-slate-900 tabular-nums">₹24.00 / kg</span>
                  </div>
                </div>
                <div className="flex items-center gap-2 pt-1.5">
                  <Button
                    className="flex-1"
                    onClick={() => onNavigate('settlement-slip')}
                  >
                    Lock Offer
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => onNavigate('procurement')}>
                    Connect
                  </Button>
                </div>
              </Card>

              {/* Buyer 2: TastyBite Foods */}
              <Card className="p-3.5 space-y-2" padded>
                <div className="flex items-center justify-between">
                  <h4 className="font-bold text-xs text-slate-900 flex items-center gap-1">
                    TastyBite Foods Ltd
                    <span className="flex h-3.5 w-3.5 items-center justify-center rounded-full bg-emerald-600 text-white text-[8px]">✓</span>
                  </h4>
                </div>
                <div className="text-[10.5px] text-slate-500">Dobbspet Plant (74 km)</div>
                <div className="flex items-center justify-between text-xs pt-1">
                  <div>
                    <span className="text-[10px] text-slate-500 block">Demand Spec</span>
                    <span className="font-bold text-slate-900 tabular-nums">8 MT • Grade C Paste</span>
                  </div>
                  <div className="text-right">
                    <span className="text-[10px] text-slate-500 block">Procurement Rate</span>
                    <span className="font-extrabold text-slate-900 tabular-nums">₹21.50 / kg</span>
                  </div>
                </div>
                <div className="flex items-center gap-2 pt-1.5">
                  <Button
                    className="flex-1"
                    onClick={() => onNavigate('procurement')}
                  >
                    Lock Offer
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => onNavigate('procurement')}>
                    Connect
                  </Button>
                </div>
              </Card>

              {/* Buyer 3: Deccan Pure */}
              <Card className="p-3.5 space-y-2" padded>
                <div className="flex items-center justify-between">
                  <h4 className="font-bold text-xs text-slate-900 flex items-center gap-1">
                    Deccan Pure Agri-Tech
                    <span className="flex h-3.5 w-3.5 items-center justify-center rounded-full bg-emerald-600 text-white text-[8px]">✓</span>
                  </h4>
                </div>
                <div className="text-[10.5px] text-slate-500">Malur Cold Terminal (22 km)</div>
                <div className="flex items-center justify-between text-xs pt-1">
                  <div>
                    <span className="text-[10px] text-slate-500 block">Demand Spec</span>
                    <span className="font-bold text-slate-900 tabular-nums">5 MT • Grade A Premium</span>
                  </div>
                  <div className="text-right">
                    <span className="text-[10px] text-slate-500 block">Procurement Rate</span>
                    <span className="font-extrabold text-slate-900 tabular-nums">₹27.80 / kg</span>
                  </div>
                </div>
                <div className="flex items-center gap-2 pt-1.5">
                  <Button
                    className="flex-1"
                    onClick={() => onNavigate('procurement')}
                  >
                    Lock Offer
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => onNavigate('procurement')}>
                    Connect
                  </Button>
                </div>
              </Card>
            </div>
          </SectionCard>

          {/* Storage & Cold Chain Card */}
          <SectionCard
            title="Storage advice"
            subtitle="Sample reading"
            icon={<Thermometer className="h-5 w-5" />}
            actions={
              <span className="text-[10.5px] font-mono text-slate-500">Sample reading</span>
            }
          >
            <div className="grid grid-cols-2 gap-3">
              <Card className="p-3 text-center" padded>
                <span className="text-[10px] text-slate-500 uppercase font-bold block">Target Temp</span>
                <span className="text-lg font-black text-slate-900 block mt-1 tabular-nums">12° – 15°C</span>
              </Card>
              <Card className="p-3 text-center" padded>
                <span className="text-[10px] text-slate-500 uppercase font-bold block">Humidity (RH)</span>
                <span className="text-lg font-black text-slate-900 block mt-1 tabular-nums">85 – 90%</span>
              </Card>
            </div>

            <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 flex items-start gap-2 text-xs text-rose-800">
              <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
              <p className="leading-snug text-[11px]">
                <strong>Critical:</strong> Prevent chilling injury — Do NOT drop below 10°C for firm-ripe red lot.
              </p>
            </div>

            <Card className="p-3 flex items-center justify-between" padded>
              <div>
                <h5 className="font-bold text-xs text-slate-900">Kolar Reefer Hub</h5>
                <p className="text-[10.5px] text-slate-500">14 km away • 48 crates open</p>
              </div>
              <Button
                variant={reeferReserved ? 'outline' : 'primary'}
                size="sm"
                onClick={() => {
                  setReeferReserved(true);
                  setShowReeferConfirmModal(true);
                }}
              >
                {reeferReserved ? '✓ 48 Crates Held' : 'Reserve Space'}
              </Button>
            </Card>
          </SectionCard>

          {/* Live Activity Log */}
          <SectionCard
            title="Recent activity"
            subtitle="Sample"
            icon={<Calendar className="h-5 w-5" />}
            actions={
              <StatusBadge tone="neutral" size="xs">Sample</StatusBadge>
            }
          >
            <div className="space-y-3.5 relative before:absolute before:left-2 before:top-2 before:bottom-2 before:w-0.5 before:bg-slate-100">
              <div className="relative pl-6">
                <span className="absolute left-1 top-1 w-2.5 h-2.5 rounded-full bg-emerald-600 ring-4 ring-white" />
                <h5 className="font-bold text-xs text-slate-900">NABARD Escrow Deposit Confirmed</h5>
                <p className="text-[11px] text-slate-500 mt-0.5 leading-snug">
                  ₹18,500 advance credited for Lot #398 delivery
                </p>
                <span className="text-[10px] text-slate-400 font-mono block mt-1 tabular-nums">
                  14m ago • Ref #TXN-88219
                </span>
              </div>

              <div className="relative pl-6">
                <span className="absolute left-1 top-1 w-2.5 h-2.5 rounded-full bg-amber-500 ring-4 ring-white" />
                <h5 className="font-bold text-xs text-slate-900">Mandi Price Spike Alert</h5>
                <p className="text-[11px] text-slate-500 mt-0.5 leading-snug">
                  Yeshwanthpur arrivals dropped 18%; prices rallied to ₹2,600
                </p>
                <span className="text-[10px] text-slate-400 font-mono block mt-1 tabular-nums">
                  42m ago • Market Feed
                </span>
              </div>

              <div className="relative pl-6">
                <span className="absolute left-1 top-1 w-2.5 h-2.5 rounded-full bg-slate-900 ring-4 ring-white" />
                <h5 className="font-bold text-xs text-slate-900">Vision Camera Sweep #402 Logged</h5>
                <p className="text-[11px] text-slate-500 mt-0.5 leading-snug">
                  2,500 kg classified with 90.1% index score
                </p>
                <span className="text-[10px] text-slate-400 font-mono block mt-1 tabular-nums">
                  1h 10m ago • AI Core
                </span>
              </div>
            </div>
          </SectionCard>
        </div>
      </div>

      {/* Footer Disclaimer */}
      <DisclaimerBanner />

      {/* Reefer Reservation Confirmation Modal */}
      <Modal
        isOpen={showReeferConfirmModal}
        onClose={() => setShowReeferConfirmModal(false)}
        title="Cold Chain Reefer Reservation"
        subtitle="Kolar Reefer Terminal • Temperature &amp; RH Managed Storage"
      >
        <div className="space-y-4 text-xs">
          <Card className="p-4 border-emerald-200 bg-emerald-50" padded>
            <div className="flex justify-between font-bold text-sm text-slate-900">
              <span>Hold Reference: #KLR-COLD-48C</span>
              <span>Capacity: 48 Plastic Crates</span>
            </div>
            <p className="mt-1 text-slate-700">Target Storage Window: <strong>12°C – 15°C (85–90% RH)</strong></p>
            <p className="mt-1 text-[11px] text-slate-500">
              Controlled environment held for Lot #402. Prevents chilling injury while preserving firm skin texture before mandi transit.
            </p>
          </Card>
          <Button
            className="w-full"
            onClick={() => setShowReeferConfirmModal(false)}
          >
            Acknowledge Crate Reservation
          </Button>
        </div>
      </Modal>
    </div>
  );
};
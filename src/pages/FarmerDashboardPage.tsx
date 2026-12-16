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
      {/* Top Banner / Greeting */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft">
        <div>
          <div className="flex flex-wrap items-center gap-2.5 mb-1.5">
            <h1 className="text-xl md:text-2xl font-extrabold text-[#0B3D23] tracking-tight">
              Namaste, {displayName}
            </h1>
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
                health
                  ? 'bg-[#E5F7EC] text-[#0D6B37] border-[#C5EBD2]'
                  : 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]'
              }`}
            >
              <span
                className={`w-2 h-2 rounded-full ${health ? 'bg-[#16A34A]' : 'bg-[#9CA3AF]'}`}
              />
              {health ? 'Service online' : 'Service not connected'}
            </span>
            <span className="px-2 py-0.5 rounded-md bg-[#FEF3C7] text-[#92400E] font-mono font-bold text-[10px] border border-[#FDE68A]">
              SAMPLE DATA
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs text-[#456A56]">
            <span className="font-semibold text-[#0E492B]">
              {crop ? `${currentLot.name} • ${crop.common_name}` : currentLot.name}
            </span>
            <span>•</span>
            <span>{currentLot.weightKg.toLocaleString()} kg in this lot</span>
            <span>•</span>
            <span className="flex items-center gap-1 text-[#2B543F]">
              <MapPin className="w-3.5 h-3.5 text-[#10B981]" />
              {farmPlace}
            </span>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-2.5 shrink-0">
          <button
            onClick={onOpenLotModal}
            className="px-3.5 py-2 rounded-xl bg-[#F0F7F2] border border-[#CFE4D7] text-[#134D2E] text-xs font-bold hover:bg-[#E3EFE7] transition-all flex items-center gap-1.5"
          >
            <RotateCw className="w-3.5 h-3.5" />
            <span>Switch Lot</span>
          </button>
          <button
            onClick={() => onNavigate('quality-analyzer')}
            className="px-4 py-2 rounded-xl bg-[#0D472B] hover:bg-[#07331E] text-white text-xs font-bold shadow-sm transition-all flex items-center gap-1.5"
          >
            <span>Check tomato quality</span>
            <Sparkles className="w-3.5 h-3.5 text-[#86EFAC]" />
          </button>
        </div>
      </div>

      {/* Real, database-backed summary */}
      {realDashboard && (
        <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-extrabold text-sm text-[#0C3B24]">Your real data (from your account)</h3>
            <span className="px-2 py-0.5 rounded-md bg-[#DCFCE7] text-[#15803D] text-[10px] font-bold border border-[#C2ECCF]">REAL DATA</span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div><span className="text-[#557866] block">Farmer code</span><strong className="text-[#0B3A22]">{realDashboard.profile?.farmer_code ?? '—'}</strong></div>
            <div><span className="text-[#557866] block">Registered crops</span><strong className="text-[#0B3A22]">{realDashboard.crops?.length ?? 0}</strong></div>
            <div><span className="text-[#557866] block">Quality scans saved</span><strong className="text-[#0B3A22]">{realDashboard.quality_analyses_count ?? 0}</strong></div>
            <div><span className="text-[#557866] block">Produce listings</span><strong className="text-[#0B3A22]">{realDashboard.listings_count ?? realDashboard.listings?.length ?? 0}</strong></div>
          </div>
          {(realDashboard.listings_count ?? realDashboard.listings?.length ?? 0) > 0 && (
            <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-[#527663]">
              <span className="font-bold text-[#0C3B24]">Your listing statuses:</span>
              {(['active', 'partially_available', 'inactive', 'sold', 'draft', 'withdrawn', 'expired'] as const).map((status) => (
                <span
                  key={status}
                  className="rounded-full border border-[#DCEBE0] bg-[#F7FAF8] px-2 py-0.5 font-semibold capitalize"
                >
                  {status.replace(/_/g, ' ')}: {realDashboard.listing_status_counts?.[status] ?? 0}
                </span>
              ))}
              <span className="font-bold text-[#0C3B24]">Available in stock:</span>
              <strong className="text-[#0D3B23]">
                {Number(realDashboard.available_stock_kg ?? 0).toLocaleString()}{' '}
                kg
              </strong>
            </div>
          )}
          <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-[#527663]">
            <span className="font-bold text-[#0C3B24]">Contracts:</span>
            <span className="rounded-full border border-[#DCEBE0] bg-[#F7FAF8] px-2 py-0.5 font-semibold">
              total {contracts.length}
            </span>
            <span className="rounded-full border border-[#FDE68A] bg-[#FFFBEB] px-2 py-0.5 font-semibold text-[#92400E]">
              awaiting you {contracts.filter((c) => canConfirmContract(c, 'farmer')).length}
            </span>
            <span className="rounded-full border border-[#C2ECCF] bg-[#F0FBF4] px-2 py-0.5 font-semibold text-[#0B4F2C]">
              confirmed {contracts.filter((c) => c.status === 'confirmed').length}
            </span>
            <button
              type="button"
              onClick={() => onNavigate('contracts')}
              className="font-bold text-[#0D6F39] underline-offset-2 hover:underline"
            >
              Open contracts
            </button>
          </div>
          {realDashboard.latest_analysis && (
            <p className="text-xs text-[#527663] mt-3">
              Latest scan: {realDashboard.latest_analysis.analysis_code} — {realDashboard.latest_analysis.detected_count} tomatoes detected
              ({realDashboard.latest_analysis.grade_a_count}A / {realDashboard.latest_analysis.grade_b_count}B / {realDashboard.latest_analysis.grade_c_count}C / {realDashboard.latest_analysis.reject_count} reject) on {new Date(realDashboard.latest_analysis.created_at).toLocaleString()}.
            </p>
          )}
          {realDashboard.notifications?.length > 0 && (
            <div className="mt-3 space-y-1">
              {realDashboard.notifications.slice(0, 5).map((n: any) => (
                <div key={n.id} className="text-[11px] text-[#204836] flex items-center gap-2">
                  <span className={`w-1.5 h-1.5 rounded-full ${n.severity === 'critical' ? 'bg-[#DC2626]' : 'bg-[#10B981]'}`} />
                  <strong>{n.title}</strong> — {n.body}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Stage 6.7 — enquiries, negotiations and agreements from persisted records */}
      {realDashboard?.summary && (
        <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h3 className="font-extrabold text-sm text-[#0C3B24]">
              Enquiries, negotiations &amp; agreements
            </h3>
            <span className="px-2 py-0.5 rounded-md bg-[#DCFCE7] text-[#15803D] text-[10px] font-bold border border-[#C2ECCF]">
              REAL DATA
            </span>
          </div>
          {!realDashboard.summary.has_profile ? (
            <p className="text-xs text-[#64806F]">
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
                  <div
                    key={metric.label}
                    className="rounded-xl border border-[#E7F0EA] bg-[#FAFCFB] p-3"
                  >
                    <span className="block text-[10px] font-bold uppercase tracking-wide text-[#577B68]">
                      {metric.label}
                    </span>
                    <strong className="mt-1 block text-lg font-extrabold text-[#0A3820]">
                      {metric.value}
                    </strong>
                    <span className="mt-0.5 block text-[10.5px] text-[#64806F]">{metric.hint}</span>
                  </div>
                ))}
              </div>

              <div className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="rounded-xl border border-[#E7F0EA] p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-extrabold text-[#0C3B24]">
                      Recent enquiries
                    </span>
                    <button
                      type="button"
                      onClick={() => navigate('/industry-connect?tab=enquiries')}
                      className="text-[10.5px] font-bold text-[#0D6F39] hover:underline"
                    >
                      Open enquiries
                    </button>
                  </div>
                  {realDashboard.summary.recent_enquiries?.length ? (
                    <ul className="mt-2 space-y-1.5">
                      {realDashboard.summary.recent_enquiries.slice(0, 3).map((item: any) => (
                        <li key={item.id} className="text-[11px] text-[#527663]">
                          <button
                            type="button"
                            onClick={() => navigate(item.link || '/industry-connect?tab=enquiries')}
                            className="font-bold text-[#0D3A24] hover:underline"
                          >
                            {item.enquiry_code}
                          </button>{' '}
                          · {item.industry_name ?? 'Industry'} ·{' '}
                          <span className="capitalize">{String(item.status).replace(/_/g, ' ')}</span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-[11px] text-[#64806F]">No enquiries yet.</p>
                  )}
                </div>

                <div className="rounded-xl border border-[#E7F0EA] p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-extrabold text-[#0C3B24]">
                      Upcoming agreement dates
                    </span>
                    <button
                      type="button"
                      onClick={() => navigate('/negotiations?tab=agreements')}
                      className="text-[10.5px] font-bold text-[#0D6F39] hover:underline"
                    >
                      Open agreements
                    </button>
                  </div>
                  {realDashboard.summary.upcoming_agreements?.length ? (
                    <ul className="mt-2 space-y-1.5">
                      {realDashboard.summary.upcoming_agreements.slice(0, 3).map((item: any) => (
                        <li key={item.id} className="text-[11px] text-[#527663]">
                          <button
                            type="button"
                            onClick={() => navigate(item.link || '/negotiations?tab=agreements')}
                            className="font-bold text-[#0D3A24] hover:underline"
                          >
                            {item.agreement_code}
                          </button>{' '}
                          · {item.collection_or_delivery_date}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-[11px] text-[#64806F]">
                      No confirmed agreement has a date in the next two weeks.
                    </p>
                  )}
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* Demonstration data notice */}
      <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] px-3 py-2 text-[11.5px] text-[#92400E] flex items-start gap-2">
        <Info className="w-4 h-4 shrink-0 mt-0.5" />
        <span>The cards below are <strong>DEMONSTRATION / SAMPLE DATA</strong> for layout illustration. They are not your real farm data. Real figures appear in the panel above.</span>
      </div>

      {/* 4 Metric KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* 1. Freshness Index */}
        <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft flex flex-col justify-between">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] font-bold tracking-wider text-[#577B68] uppercase">
                Freshness
              </span>
              <span className="px-1.5 py-0.2 rounded bg-[#FEF3C7] text-[#92400E] font-mono font-bold text-[9px] border border-[#FDE68A]">
                SIMULATED_DATA
              </span>
            </div>
            <div className="w-6 h-6 rounded-full bg-[#E7F6ED] flex items-center justify-center text-[#12773F]">
              <ShieldCheck className="w-3.5 h-3.5" />
            </div>
          </div>
          <div className="flex items-center gap-4 my-1">
            <CircularFreshnessScore score={currentLot.freshnessScore} gradeBadge="A+" size={84} />
            <div>
              <div className="text-2xl font-extrabold text-[#0A3820] leading-none">
                {currentLot.freshnessScore}%
              </div>
              <span className="text-xs font-semibold text-[#147942] block mt-1">
                High Commercial Grade
              </span>
            </div>
          </div>
          <div className="flex items-center justify-between pt-3 border-t border-[#EEF5F0] text-xs mt-3">
            <span className="text-[#0D472B] font-bold">128 Marketable Fresh</span>
            <span className="text-[#DC2626] font-semibold">14 Minor Defects</span>
          </div>
        </div>

        {/* 2. Lot Quality Breakdown */}
        <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft flex flex-col justify-between">
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] font-bold tracking-wider text-[#577B68] uppercase">
                Quality by grade
              </span>
              <span className="px-1.5 py-0.2 rounded bg-[#FEF3C7] text-[#92400E] font-mono font-bold text-[9px] border border-[#FDE68A]">
                SIMULATED_DATA
              </span>
            </div>
            <span className="text-[11px] font-mono font-bold text-[#0D472B]">
              {currentLot.weightKg.toLocaleString()} kg Total
            </span>
          </div>

          {/* Stacked bar */}
          <div className="w-full h-3 rounded-full overflow-hidden flex bg-[#EAEFEA] my-2">
            <div style={{ width: '48%' }} className="bg-[#107A44]" title="Gr A 48%" />
            <div style={{ width: '32%' }} className="bg-[#EAB308]" title="Gr B 32%" />
            <div style={{ width: '14%' }} className="bg-[#B45309]" title="Gr C 14%" />
            <div style={{ width: '6%' }} className="bg-[#DC2626]" title="Culls 6%" />
          </div>

          {/* Breakdown Items */}
          <div className="grid grid-cols-2 gap-2 text-xs pt-1">
            <div className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#107A44]" />
              <span className="text-[#2F5441]">
                Gr A: <strong>1,200 kg</strong> (48%)
              </span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#EAB308]" />
              <span className="text-[#2F5441]">
                Gr B: <strong>800 kg</strong> (32%)
              </span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#B45309]" />
              <span className="text-[#2F5441]">
                Gr C: <strong>350 kg</strong> (14%)
              </span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#DC2626]" />
              <span className="text-[#2F5441]">
                Culls: <strong>150 kg</strong> (6%)
              </span>
            </div>
          </div>
        </div>

        {/* 3. Kolar APMC Benchmark */}
        <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft flex flex-col justify-between">
          <div className="flex items-center justify-between mb-1">
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] font-bold tracking-wider text-[#577B68] uppercase">
                Today's market price
              </span>
              <span className="px-1.5 py-0.2 rounded bg-[#FEF3C7] text-[#92400E] font-mono font-bold text-[9px] border border-[#FDE68A]">
                SIMULATED_DATA
              </span>
            </div>
            <span className="text-xs font-bold text-[#0D6F39] flex items-center gap-0.5">
              <TrendingUp className="w-3.5 h-3.5" />
              +₹180 vs y'day
            </span>
          </div>

          <div className="my-1">
            <div className="flex items-baseline gap-1">
              <span className="text-2xl font-extrabold text-[#0B3B22]">₹2,450</span>
              <span className="text-xs text-[#608070]">/ Qtl (Modal)</span>
            </div>
            <div className="text-xs text-[#527763] mt-0.5">
              7-Day Moving Avg: <strong>₹2,380</strong> / Qtl
            </div>
          </div>

          <div className="flex items-center justify-between pt-3 border-t border-[#EEF5F0] text-xs">
            <span className="text-[#557866]">Arrival Volume</span>
            <span className="font-bold text-[#0D4428]">1,420 Quintals</span>
          </div>
        </div>

        {/* 4. Gross Arbitrage Yield (Dark Green Hero Card) */}
        <div className="bg-[#0B3A23] p-5 rounded-2xl border border-[#082D1B] text-white shadow-md flex flex-col justify-between">
          <div className="flex items-center justify-between mb-1">
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] font-bold tracking-wider text-[#98D8B2] uppercase">
                More money by sorting
              </span>
              <span className="px-1.5 py-0.2 rounded bg-[#185536] text-[#86EFAC] font-mono font-bold text-[9px] border border-[#27784E]">
                SIMULATED_DATA
              </span>
            </div>
            <span className="px-2 py-0.5 rounded-full bg-[#185536] text-[#86EFAC] text-[10px] font-bold uppercase tracking-wider">
              Optimized
            </span>
          </div>

          <div className="my-1">
            <div className="text-3xl font-extrabold tracking-tight text-white">₹66,450</div>
            <div className="text-xs text-[#8CE3AF] font-semibold flex items-center gap-1 mt-1">
              <span>↑ +₹13,950 (+26.5%) vs Unsorted Sale</span>
            </div>
          </div>

          <div className="flex items-center justify-between pt-3 border-t border-white/10 text-xs text-[#99C5AC]">
            <span>Unsorted Distress Baseline</span>
            <span className="font-mono font-bold text-white">₹52,500</span>
          </div>
        </div>
      </div>

      {/* Main 2-Column Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Main Column (8 cols) */}
        <div className="lg:col-span-8 space-y-6">
          {/* Section 1: Vision AI Telemetry */}
          <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="font-extrabold text-base text-[#0C3B24]">
                    What the camera scan found
                  </h3>
                  <span className="px-1.5 py-0.5 rounded bg-[#FEF3C7] text-[#92400E] font-mono font-bold text-[10px] border border-[#FDE68A]">
                    SIMULATED_DATA (Sample)
                  </span>
                  <span className="px-2 py-0.5 rounded-md bg-[#DCFCE7] text-[#15803D] text-[10.5px] font-bold">
                    High Precision
                  </span>
                </div>
                <p className="text-xs text-[#537764] mt-0.5">
                  Sample photo scan. Upload your own photo in Check quality for a real grade.
                </p>
              </div>
              <div className="flex items-center gap-3">
                <span className="text-xs text-[#527764]">
                  Confidence Interval: <strong className="text-[#0D472B]">98.4%</strong>
                </span>
                <button
                  onClick={handleRefreshClusters}
                  className="p-1.5 text-[#527764] hover:text-[#0D472B] hover:bg-[#EEF6F1] rounded-lg transition-colors"
                  title="Rescan sample"
                >
                  <RefreshCw className={`w-4 h-4 ${isRefreshingClusters ? 'animate-spin text-[#10B981]' : ''}`} />
                </button>
              </div>
            </div>

            {/* Telemetry body: image + metrics */}
            <div className="grid grid-cols-1 sm:grid-cols-12 gap-5 items-center">
              {/* Tomato scan photo */}
              <div className="sm:col-span-5 relative rounded-xl overflow-hidden border border-[#D5E5DA] shadow-xs bg-black">
                <img
                  src={telemetryImg}
                  alt="Vision AI Sample"
                  className="w-full h-48 object-cover"
                />
              </div>

              {/* 3 Metrics */}
              <div className="sm:col-span-7 space-y-3">
                <div className="grid grid-cols-3 gap-2.5">
                  <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#E0EFE5]">
                    <div className="text-[10.5px] text-[#557866] font-medium leading-none">
                      Skin Firmness
                    </div>
                    <div className="text-lg font-black text-[#0B3921] mt-1.5 leading-none">
                      4.2
                    </div>
                    <div className="text-[10px] text-[#698D7B]">kg/cm²</div>
                    <div className="text-[10px] text-[#0E703B] font-bold mt-1">Optimal Crispness</div>
                  </div>

                  <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#E0EFE5]">
                    <div className="text-[10.5px] text-[#557866] font-medium leading-none">
                      Color Uniformity
                    </div>
                    <div className="text-lg font-black text-[#0B3921] mt-1.5 leading-none">
                      94.6%
                    </div>
                    <div className="text-[10px] text-[#0E703B] font-bold mt-2.5">Deep Red / Ripened</div>
                  </div>

                  <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#E0EFE5]">
                    <div className="text-[10.5px] text-[#557866] font-medium leading-none">
                      Est. Shelf Life
                    </div>
                    <div className="text-lg font-black text-[#0B3921] mt-1.5 leading-none">
                      7.5 Days
                    </div>
                    <div className="text-[10px] text-[#698D7B]">Ambient (24°C)</div>
                  </div>
                </div>

                {/* Downstream Commercial Channel Mapping */}
                <div className="p-3.5 bg-[#F6FAF7] rounded-xl border border-[#DFEDE3]">
                  <div className="flex items-center justify-between text-xs mb-2">
                    <div>
                      <span className="font-bold text-[#0D3B23]">Target Commercial Outlets</span>
                      <span className="text-[10px] text-[#557866] ml-1.5">(Grade Mapping)</span>
                    </div>
                    <span className="px-2 py-0.5 rounded-full bg-[#E5F7EC] text-[#0F6D39] text-[10px] font-bold border border-[#C6EAD3]">
                      94% Marketable Recovery
                    </span>
                  </div>
                  <div className="w-full h-2.5 rounded-full overflow-hidden flex bg-gray-200">
                    <div style={{ width: '48%' }} className="bg-[#107A44]" title="Tier 1 Retail 48%" />
                    <div style={{ width: '32%' }} className="bg-[#22C55E]" title="Tier 2 Mandi 32%" />
                    <div style={{ width: '14%' }} className="bg-[#F59E0B]" title="Tier 3 Paste 14%" />
                    <div style={{ width: '6%' }} className="bg-[#EF4444]" title="Bio-compost 6%" />
                  </div>
                  <div className="flex items-center justify-between text-[10px] text-[#527763] mt-2">
                    <span>Tier 1 Retail (Fresh)</span>
                    <span>Tier 2 Mandi / HoReCa</span>
                    <span>Tier 3 Paste Processing</span>
                    <span>Bio-compost (Reject)</span>
                  </div>
                </div>

                {/* Footnote */}
                <div className="flex items-center justify-between text-xs pt-1">
                  <span className="text-[#34624A] flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full border border-[#16A34A] flex items-center justify-center">
                      <span className="w-1 h-1 rounded-full bg-[#16A34A]" />
                    </span>
                    Zero synthetic fungicide residue detected on skin surface
                  </span>
                  <button
                    onClick={() => onNavigate('quality-analyzer')}
                    className="font-bold text-[#0D472B] hover:underline flex items-center gap-1 text-xs"
                  >
                    <span>Full Diagnostic Log</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* Section 2: APMC Price Trends & Dynamic Arbitrage Engine */}
          <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EAF2EC] pb-3">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="font-extrabold text-base text-[#0C3B24]">
                    Price trends: where to sell
                  </h3>
                  <span className="px-1.5 py-0.5 rounded bg-[#FEF3C7] text-[#92400E] font-mono font-bold text-[10px] border border-[#FDE68A]">
                    SIMULATED_DATA
                  </span>
                </div>
                <p className="text-xs text-[#537764] mt-0.5">
                  Compare mandi prices after transport cost
                </p>
              </div>
              <span className="px-2.5 py-1 rounded-lg bg-[#EAF5EE] text-[#0E5C32] text-xs font-bold border border-[#CEE5D7]">
                7-Day Trajectory
              </span>
            </div>

            {/* Trajectory Chart */}
            <APMCPriceTrajectoryChart />

            {/* Comparison Table */}
            <div className="overflow-x-auto rounded-xl border border-[#DFECE3]">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F3F8F5] text-[#476B58] font-bold border-b border-[#DFECE3]">
                  <tr>
                    <th className="py-2.5 px-3">Mandi Market</th>
                    <th className="py-2.5 px-3">Modal Price (Qtl)</th>
                    <th className="py-2.5 px-3">Net Spread</th>
                    <th className="py-2.5 px-3">Freight & Tolls</th>
                    <th className="py-2.5 px-3">Net Realization</th>
                    <th className="py-2.5 px-3">Optimal Route</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EAF2EC] text-[#1E3F2E]">
                  <tr className="hover:bg-[#F8FCFA] bg-[#F3FAF5]/50">
                    <td className="py-3 px-3 font-bold flex items-center gap-1.5">
                      <span className="w-2 h-2 rounded-full bg-[#10B981]" />
                      Bangalore Yeshwanthpur
                    </td>
                    <td className="py-3 px-3 font-semibold">₹2,600</td>
                    <td className="py-3 px-3 text-[#0F753C] font-bold">+₹150 / Qtl</td>
                    <td className="py-3 px-3 text-[#527764]">₹45 / Qtl (68 km)</td>
                    <td className="py-3 px-3 font-black text-[#0B3A22]">₹2,555 / Qtl</td>
                    <td className="py-3 px-3">
                      <span className="px-2 py-0.5 rounded-md bg-[#DCFCE7] text-[#15803D] font-bold text-[10.5px]">
                        Best Arbitrage
                      </span>
                    </td>
                  </tr>
                  <tr className="hover:bg-[#F8FCFA]">
                    <td className="py-3 px-3 font-medium flex items-center gap-1.5">
                      <span className="w-2 h-2 rounded-full bg-[#0D472B]" />
                      Kolar APMC (Local Mandi)
                    </td>
                    <td className="py-3 px-3 font-semibold">₹2,450</td>
                    <td className="py-3 px-3 text-[#557866]">Benchmark</td>
                    <td className="py-3 px-3 text-[#527764]">₹15 / Qtl (12 km)</td>
                    <td className="py-3 px-3 font-bold text-[#204633]">₹2,435 / Qtl</td>
                    <td className="py-3 px-3">
                      <span className="px-2 py-0.5 rounded-md bg-[#E6EFEA] text-[#476957] font-semibold text-[10.5px]">
                        Local Baseline
                      </span>
                    </td>
                  </tr>
                  <tr className="hover:bg-[#F8FCFA]">
                    <td className="py-3 px-3 font-medium flex items-center gap-1.5">
                      <span className="w-2 h-2 rounded-full bg-[#94A3B8]" />
                      Chintamani APMC
                    </td>
                    <td className="py-3 px-3 font-semibold">₹2,400</td>
                    <td className="py-3 px-3 text-[#DC2626] font-semibold">-₹50 / Qtl</td>
                    <td className="py-3 px-3 text-[#527764]">₹30 / Qtl (38 km)</td>
                    <td className="py-3 px-3 font-bold text-[#204633]">₹2,370 / Qtl</td>
                    <td className="py-3 px-3">
                      <span className="text-[10.5px] text-[#6E8F7F]">Sub-optimal</span>
                    </td>
                  </tr>
                  <tr className="hover:bg-[#F8FCFA]">
                    <td className="py-3 px-3 font-medium flex items-center gap-1.5">
                      <span className="w-2 h-2 rounded-full bg-[#94A3B8]" />
                      Madanapalle APMC (AP)
                    </td>
                    <td className="py-3 px-3 font-semibold">₹2,350</td>
                    <td className="py-3 px-3 text-[#DC2626] font-semibold">-₹100 / Qtl</td>
                    <td className="py-3 px-3 text-[#527764]">₹60 / Qtl (92 km)</td>
                    <td className="py-3 px-3 font-bold text-[#204633]">₹2,290 / Qtl</td>
                    <td className="py-3 px-3">
                      <span className="text-[10.5px] text-[#DC2626] font-medium">Avoid (Surplus)</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {/* Section 3: AI Decision Support — 3 High-Impact Actions */}
          <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-extrabold text-base text-[#0C3B24]">
                  What you can do next
                </h3>
                <p className="text-xs text-[#537764]">
                  Suggestions based on your grade and sample prices
                </p>
              </div>
              <span className="px-2 py-0.5 rounded-md bg-[#E8F5EE] text-[#126437] text-[11px] font-semibold">
                Sample
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-1">
              {/* Action 1 */}
              <div className="p-4 rounded-xl bg-[#F4F9F6] border border-[#D7E8DD] flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <div className="w-8 h-8 rounded-lg bg-[#E1F3E7] text-[#0D472B] flex items-center justify-center">
                      <Truck className="w-4 h-4" />
                    </div>
                    <span className="px-2 py-0.5 rounded-full bg-[#D1FAE5] text-[#065F46] text-[10.5px] font-bold">
                      +₹7,200 Net
                    </span>
                  </div>
                  <h4 className="font-bold text-sm text-[#0B3921]">
                    Haul Grade A to Yeshwanthpur
                  </h4>
                  <p className="text-[11.5px] text-[#4E7360] mt-1.5 leading-relaxed">
                    Dispatch 1,200 kg high-firmness tomatoes to capture the Bengaluru premium demand cycle before 4 PM.
                  </p>
                </div>
                <button
                  onClick={() => onNavigate('mandi-analysis')}
                  className="mt-4 w-full py-2 bg-[#0D472B] hover:bg-[#07331E] text-white rounded-lg text-xs font-bold flex items-center justify-center gap-1.5 transition-all shadow-xs"
                >
                  <span>Book Logistics</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>

              {/* Action 2 */}
              <div className="p-4 rounded-xl bg-[#FBF9F3] border border-[#EFE5CD] flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <div className="w-8 h-8 rounded-lg bg-[#FEF3C7] text-[#B45309] flex items-center justify-center">
                      <FileCheck className="w-4 h-4" />
                    </div>
                    <span className="px-2 py-0.5 rounded-full bg-[#FEF3C7] text-[#92400E] text-[10.5px] font-bold">
                      DEMONSTRATION
                    </span>
                  </div>
                  <h4 className="font-bold text-sm text-[#0B3921]">
                    Lock Kissan Agro Contract
                  </h4>
                  <p className="text-[11.5px] text-[#4E7360] mt-1.5 leading-relaxed">
                    Illustrative sample scenario — no real contract, payment or escrow is created.
                  </p>
                </div>
                <button
                  onClick={() => onNavigate('settlement-slip')}
                  className="mt-4 w-full py-2 bg-[#E6F3EA] hover:bg-[#D5EAD9] text-[#0D472B] border border-[#BDE0C8] rounded-lg text-xs font-bold flex items-center justify-center gap-1.5 transition-all"
                >
                  <span>Accept Offer</span>
                  <span>💎</span>
                </button>
              </div>

              {/* Action 3 */}
              <div className="p-4 rounded-xl bg-[#F4F9F6] border border-[#D7E8DD] flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <div className="w-8 h-8 rounded-lg bg-[#E1F3E7] text-[#0D472B] flex items-center justify-center">
                      <Factory className="w-4 h-4" />
                    </div>
                    <span className="px-2 py-0.5 rounded-full bg-[#D1FAE5] text-[#065F46] text-[10.5px] font-bold">
                      +45% Margin
                    </span>
                  </div>
                  <h4 className="font-bold text-sm text-[#0B3921]">
                    Grade C Value Addition
                  </h4>
                  <p className="text-[11.5px] text-[#4E7360] mt-1.5 leading-relaxed">
                    Divert 350 kg Grade C to Kolar FPO aseptic pulping line instead of distress mandi dump at ₹8/kg.
                  </p>
                </div>
                <button
                  onClick={() => onNavigate('decision-support')}
                  className="mt-4 w-full py-2 bg-[#E6F3EA] hover:bg-[#D5EAD9] text-[#0D472B] border border-[#BDE0C8] rounded-lg text-xs font-bold flex items-center justify-center gap-1.5 transition-all"
                >
                  <span>Send to FPO Plant</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Right Sidebar Column (4 cols) */}
        <div className="lg:col-span-4 space-y-6">
          {/* Institutional Buyers */}
          <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-3.5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="w-7 h-7 rounded-lg bg-[#E8F6EE] text-[#0D472B] flex items-center justify-center">
                  <Factory className="w-4 h-4" />
                </div>
                <h3 className="font-extrabold text-sm text-[#0C3B24]">
                  Buyers for your produce
                </h3>
              </div>
              <span className="px-2 py-0.5 rounded-full bg-[#DCFCE7] text-[#15803D] text-[10.5px] font-bold">
                Sample buyers
              </span>
            </div>
            <p className="text-[11px] text-[#557866] leading-tight">
              Sample buyers. Real buyers appear here after they register.
            </p>

            {/* Buyer Cards */}
            <div className="space-y-3 pt-1">
              {/* Buyer 1: Kissan Agro Foods */}
              <div className="p-3.5 rounded-xl bg-[#F6FAF7] border border-[#DFEDE4] space-y-2">
                <div className="flex items-center justify-between">
                  <h4 className="font-bold text-xs text-[#0B3A22] flex items-center gap-1">
                    Kissan Agro Foods Ltd
                    <span className="w-3.5 h-3.5 rounded-full bg-[#10B981] text-white flex items-center justify-center text-[8px]">
                      ✓
                    </span>
                  </h4>
                </div>
                <div className="text-[10.5px] text-[#638775]">
                  Hosakote Processing Hub (32 km)
                </div>
                <div className="flex items-center justify-between text-xs pt-1">
                  <div>
                    <span className="text-[10px] text-[#6B8E7D] block">Demand Spec</span>
                    <span className="font-bold text-[#0D4428]">15 MT • Grade B/C</span>
                  </div>
                  <div className="text-right">
                    <span className="text-[10px] text-[#6B8E7D] block">Procurement Rate</span>
                    <span className="font-extrabold text-[#0D4428]">₹24.00 / kg</span>
                  </div>
                </div>
                <div className="flex items-center gap-2 pt-1.5">
                  <button
                    onClick={() => onNavigate('settlement-slip')}
                    className="flex-1 py-1.5 bg-[#0D472B] hover:bg-[#07331E] text-white text-xs font-bold rounded-lg shadow-xs"
                  >
                    Lock Offer
                  </button>
                  <button
                    onClick={() => onNavigate('procurement')}
                    className="px-3 py-1.5 bg-[#E8F2EC] hover:bg-[#D9E9DF] text-[#1D4A34] text-xs font-semibold rounded-lg"
                  >
                    Connect
                  </button>
                </div>
              </div>

              {/* Buyer 2: TastyBite Foods */}
              <div className="p-3.5 rounded-xl bg-[#F6FAF7] border border-[#DFEDE4] space-y-2">
                <div className="flex items-center justify-between">
                  <h4 className="font-bold text-xs text-[#0B3A22] flex items-center gap-1">
                    TastyBite Foods Ltd
                    <span className="w-3.5 h-3.5 rounded-full bg-[#10B981] text-white flex items-center justify-center text-[8px]">
                      ✓
                    </span>
                  </h4>
                </div>
                <div className="text-[10.5px] text-[#638775]">Dobbspet Plant (74 km)</div>
                <div className="flex items-center justify-between text-xs pt-1">
                  <div>
                    <span className="text-[10px] text-[#6B8E7D] block">Demand Spec</span>
                    <span className="font-bold text-[#0D4428]">8 MT • Grade C Paste</span>
                  </div>
                  <div className="text-right">
                    <span className="text-[10px] text-[#6B8E7D] block">Procurement Rate</span>
                    <span className="font-extrabold text-[#0D4428]">₹21.50 / kg</span>
                  </div>
                </div>
                <div className="flex items-center gap-2 pt-1.5">
                  <button
                    onClick={() => onNavigate('procurement')}
                    className="flex-1 py-1.5 bg-[#0D472B] hover:bg-[#07331E] text-white text-xs font-bold rounded-lg shadow-xs"
                  >
                    Lock Offer
                  </button>
                  <button
                    onClick={() => onNavigate('procurement')}
                    className="px-3 py-1.5 bg-[#E8F2EC] hover:bg-[#D9E9DF] text-[#1D4A34] text-xs font-semibold rounded-lg"
                  >
                    Connect
                  </button>
                </div>
              </div>

              {/* Buyer 3: Deccan Pure */}
              <div className="p-3.5 rounded-xl bg-[#F6FAF7] border border-[#DFEDE4] space-y-2">
                <div className="flex items-center justify-between">
                  <h4 className="font-bold text-xs text-[#0B3A22] flex items-center gap-1">
                    Deccan Pure Agri-Tech
                    <span className="w-3.5 h-3.5 rounded-full bg-[#10B981] text-white flex items-center justify-center text-[8px]">
                      ✓
                    </span>
                  </h4>
                </div>
                <div className="text-[10.5px] text-[#638775]">Malur Cold Terminal (22 km)</div>
                <div className="flex items-center justify-between text-xs pt-1">
                  <div>
                    <span className="text-[10px] text-[#6B8E7D] block">Demand Spec</span>
                    <span className="font-bold text-[#0D4428]">5 MT • Grade A Premium</span>
                  </div>
                  <div className="text-right">
                    <span className="text-[10px] text-[#6B8E7D] block">Procurement Rate</span>
                    <span className="font-extrabold text-[#0D4428]">₹27.80 / kg</span>
                  </div>
                </div>
                <div className="flex items-center gap-2 pt-1.5">
                  <button
                    onClick={() => onNavigate('procurement')}
                    className="flex-1 py-1.5 bg-[#0D472B] hover:bg-[#07331E] text-white text-xs font-bold rounded-lg shadow-xs"
                  >
                    Lock Offer
                  </button>
                  <button
                    onClick={() => onNavigate('procurement')}
                    className="px-3 py-1.5 bg-[#E8F2EC] hover:bg-[#D9E9DF] text-[#1D4A34] text-xs font-semibold rounded-lg"
                  >
                    Connect
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* Storage & Cold Chain Card */}
          <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-3.5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="w-7 h-7 rounded-lg bg-[#E8F6EE] text-[#0D472B] flex items-center justify-center">
                  <Thermometer className="w-4 h-4" />
                </div>
                <h3 className="font-extrabold text-sm text-[#0C3B24]">Storage advice</h3>
              </div>
              <span className="text-[10.5px] font-mono text-[#527764]">Sample reading</span>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="p-3 bg-[#F5FAF7] rounded-xl border border-[#DFECE4] text-center">
                <span className="text-[10px] text-[#557866] uppercase font-bold block">
                  Target Temp
                </span>
                <span className="text-lg font-black text-[#0B3921] block mt-1">12° – 15°C</span>
              </div>
              <div className="p-3 bg-[#F5FAF7] rounded-xl border border-[#DFECE4] text-center">
                <span className="text-[10px] text-[#557866] uppercase font-bold block">
                  Humidity (RH)
                </span>
                <span className="text-lg font-black text-[#0B3921] block mt-1">85 – 90%</span>
              </div>
            </div>

            <div className="p-3 rounded-xl bg-[#FEF2F2] border border-[#FECACA] flex items-start gap-2 text-xs text-[#991B1B]">
              <AlertTriangle className="w-4 h-4 text-[#DC2626] shrink-0 mt-0.5" />
              <p className="leading-snug text-[11px]">
                <strong>Critical:</strong> Prevent chilling injury — Do NOT drop below 10°C for firm-ripe red lot.
              </p>
            </div>

            <div className="p-3 rounded-xl bg-[#F6FAF7] border border-[#DFEDE4] flex items-center justify-between">
              <div>
                <h5 className="font-bold text-xs text-[#0D3F25]">Kolar Reefer Hub</h5>
                <p className="text-[10.5px] text-[#577A68]">14 km away • 48 crates open</p>
              </div>
              <button
                onClick={() => {
                  setReeferReserved(true);
                  setShowReeferConfirmModal(true);
                }}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                  reeferReserved
                    ? 'bg-[#E5F7EC] text-[#0D6B37] border border-[#C5EBD2]'
                    : 'bg-[#0D472B] text-white hover:bg-[#07331E]'
                }`}
              >
                {reeferReserved ? '✓ 48 Crates Held' : 'Reserve Space'}
              </button>
            </div>
          </div>

          {/* Live Activity Log */}
          <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-extrabold text-sm text-[#0C3B24]">Recent activity</h3>
              <span className="text-[11px] text-[#10B981] font-semibold">Sample</span>
            </div>

            <div className="space-y-3.5 relative before:absolute before:left-2 before:top-2 before:bottom-2 before:w-0.5 before:bg-[#E2EDE5]">
              <div className="relative pl-6">
                <span className="absolute left-1 top-1 w-2.5 h-2.5 rounded-full bg-[#10B981] ring-4 ring-white" />
                <h5 className="font-bold text-xs text-[#0B3921]">NABARD Escrow Deposit Confirmed</h5>
                <p className="text-[11px] text-[#486E5A] mt-0.5 leading-snug">
                  ₹18,500 advance credited for Lot #398 delivery
                </p>
                <span className="text-[10px] text-[#719583] font-mono block mt-1">
                  14m ago • Ref #TXN-88219
                </span>
              </div>

              <div className="relative pl-6">
                <span className="absolute left-1 top-1 w-2.5 h-2.5 rounded-full bg-[#F59E0B] ring-4 ring-white" />
                <h5 className="font-bold text-xs text-[#0B3921]">Mandi Price Spike Alert</h5>
                <p className="text-[11px] text-[#486E5A] mt-0.5 leading-snug">
                  Yeshwanthpur arrivals dropped 18%; prices rallied to ₹2,600
                </p>
                <span className="text-[10px] text-[#719583] font-mono block mt-1">
                  42m ago • Market Feed
                </span>
              </div>

              <div className="relative pl-6">
                <span className="absolute left-1 top-1 w-2.5 h-2.5 rounded-full bg-[#0D472B] ring-4 ring-white" />
                <h5 className="font-bold text-xs text-[#0B3921]">Vision Camera Sweep #402 Logged</h5>
                <p className="text-[11px] text-[#486E5A] mt-0.5 leading-snug">
                  2,500 kg classified with 90.1% index score
                </p>
                <span className="text-[10px] text-[#719583] font-mono block mt-1">
                  1h 10m ago • AI Core
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Footer Disclaimer */}
      <DisclaimerBanner />

      {/* Reefer Reservation Confirmation Modal */}
      <Modal
        isOpen={showReeferConfirmModal}
        onClose={() => setShowReeferConfirmModal(false)}
        title="Cold Chain Reefer Reservation"
        subtitle="Kolar Reefer Terminal • Temperature & RH Managed Storage"
      >
        <div className="space-y-4 text-xs">
          <div className="p-4 bg-[#F4F9F6] border border-[#CDE5D7] rounded-xl space-y-2 text-[#244E38]">
            <div className="flex justify-between font-bold text-sm text-[#0D472B]">
              <span>Hold Reference: #KLR-COLD-48C</span>
              <span>Capacity: 48 Plastic Crates</span>
            </div>
            <p>Target Storage Window: <strong>12°C – 15°C (85–90% RH)</strong></p>
            <p className="text-[11px] text-[#557866]">
              Controlled environment held for Lot #402. Prevents chilling injury while preserving firm skin texture before mandi transit.
            </p>
          </div>
          <button
            onClick={() => setShowReeferConfirmModal(false)}
            className="w-full py-2 bg-[#0D472B] text-white font-bold rounded-xl"
          >
            Acknowledge Crate Reservation
          </button>
        </div>
      </Modal>
    </div>
  );
};


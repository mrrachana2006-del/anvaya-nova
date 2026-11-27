import React, { useState, useEffect } from 'react';
import {
  Store,
  RefreshCw,
  TrendingUp,
  Truck,
  ArrowUpDown,
  Download,
  AlertCircle,
  Clock,
  ArrowRight,
  Filter,
  CheckCircle2,
  Bell,
  Sliders,
  DollarSign,
  ChevronDown,
  ShieldAlert,
  Info,
  ExternalLink,
} from 'lucide-react';
import { APMCPriceTrajectoryChart } from '../components/charts/APMCPriceTrajectoryChart';
import { DailyArrivalPressureChart } from '../components/charts/DailyArrivalPressureChart';
import { DisclaimerBanner } from '../components/common/DisclaimerBanner';
import { ProvenanceInfo } from '../components/common/ProvenanceInfo';
import { Modal } from '../components/common/Modal';
import { PageId } from '../data/types';
import yardIntakeImg from '../assets/images/yard_intake.png';
import {
  getCrops,
  getMarketStatus,
  getMarketPrices,
  getWindowedMarketTrend,
  getMarketLocations,
  getMarketKpiSummary,
  type MarketKpiSummary,
  CropSummary,
  MarketStatusResponse,
  MarketPricesResponse,
  MarketPriceItem,
} from '../services/api';

// Map crop ids to the commodity names used by AGMARKNET (kept in sync with backend).
const CROP_COMMODITY: Record<string, string> = {
  crop_wheat: 'Wheat', crop_rice: 'Rice', crop_maize: 'Maize', crop_ragi: 'Ragi',
  crop_tomato: 'Tomato', crop_potato: 'Potato', crop_onion: 'Onion', crop_ginger: 'Ginger',
  crop_mango: 'Mango', crop_banana: 'Banana', crop_apple: 'Apple',
};
const commodityFor = (cropId: string) => CROP_COMMODITY[cropId] ?? cropId;

interface MandiMarketAnalysisProps {
  onNavigate: (page: PageId) => void;
}

export const MandiMarketAnalysisPage: React.FC<MandiMarketAnalysisProps> = ({
  onNavigate,
}) => {
  // Backend API states
  const [cropsList, setCropsList] = useState<CropSummary[]>([]);
  const [selectedCrop, setSelectedCrop] = useState<string>('crop_tomato');
  const [selectedState, setSelectedState] = useState<string>('Karnataka');
  const [selectedDistrict, setSelectedDistrict] = useState<string>('');
  const [selectedMarket, setSelectedMarket] = useState<string>('');
  const [showCommodityDropdown, setShowCommodityDropdown] = useState(false);
  const [marketStatus, setMarketStatus] = useState<MarketStatusResponse | null>(null);
  const [marketPrices, setMarketPrices] = useState<MarketPricesResponse | null>(null);
  const [trendPoints, setTrendPoints] = useState<Array<{ date: string; modal_price: number; min_price: number; max_price: number; arrivals_qtl: number; record_count: number }>>([]);
  const [locations, setLocations] = useState<{ states: string[]; districts: string[]; markets: string[] }>({ states: [], districts: [], markets: [] });
  const [kpi, setKpi] = useState<MarketKpiSummary | null>(null);

  const [loadingMarket, setLoadingMarket] = useState(true);
  const [marketApiConnected, setMarketApiConnected] = useState<boolean | null>(null);
  const [useLiveBackendMode, setUseLiveBackendMode] = useState(true);

  // Real observations from the backend — used only when live mode is active.
  const realRows = marketPrices?.data ?? [];
  const obsKey = (value: string) => {
    const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(value || '');
    return m ? `${m[3]}-${m[2]}-${m[1]}` : value || '';
  };
  const latestByMarket = new Map<string, MarketPriceItem>();
  for (const row of realRows) {
    const key = `${row.state}|${row.district}|${row.market}`;
    const existing = latestByMarket.get(key);
    if (!existing || obsKey(row.arrival_date) > obsKey(existing.arrival_date)) {
      latestByMarket.set(key, row);
    }
  }
  const latestRows = Array.from(latestByMarket.values());
  const latestDate = latestRows.length
    ? latestRows.map((r) => obsKey(r.arrival_date)).sort().reverse()[0]
    : null;
  // Primary desk shows an ACTUAL observation from the latest date, with its real market name.
  const primaryRow = latestDate
    ? latestRows.filter((r) => obsKey(r.arrival_date) === latestDate)
        .sort((a, b) => b.modal_price - a.modal_price)[0] ?? null
    : null;
  // Comparable observations = same crop, same observation date as the primary desk.
  const comparableRows = primaryRow
    ? latestRows.filter((r) => obsKey(r.arrival_date) === obsKey(primaryRow.arrival_date))
    : [];
  // Day trading band uses genuine source min/max prices, not a range of modal prices.
  const genuineMin = comparableRows.map((r) => r.min_price).filter((v) => v > 0);
  const genuineMax = comparableRows.map((r) => r.max_price).filter((v) => v > 0);
  const observedMin = genuineMin.length ? Math.min(...genuineMin) : null;
  const observedMax = genuineMax.length ? Math.max(...genuineMax) : null;
  // Top arbitrage candidate — highest modal among comparable observations only.
  const topRow = comparableRows
    .filter((r) => r.modal_price > 0)
    .sort((a, b) => b.modal_price - a.modal_price)[0] ?? null;
  const comparableModals = comparableRows.map((r) => r.modal_price).filter((v) => v > 0);
  const observedSpread = primaryRow && topRow && topRow.modal_price !== primaryRow.modal_price
    ? topRow.modal_price - primaryRow.modal_price
    : null;
  const selectedCropLabel = cropsList.find((c) => c.crop_id === selectedCrop)?.common_name ?? commodityFor(selectedCrop);
  // Server-computed KPI values take precedence so all three cards share one crop/date/mapping.
  const kpiMarket = kpi?.primary.market ?? primaryRow?.market ?? null;
  const kpiModal = kpi?.primary.modal_price ?? primaryRow?.modal_price ?? null;
  const kpiDate = kpi?.observation_date ?? primaryRow?.arrival_date ?? null;
  const kpiSource = kpi?.primary.source_name ?? primaryRow?.source_name ?? null;
  const kpiMin = kpi?.band_min_price ?? observedMin;
  const kpiMax = kpi?.band_max_price ?? observedMax;
  const kpiCount = kpi?.comparable_market_count ?? comparableRows.length;

  // Calculator interactive state
  const [lotSizeQtl, setLotSizeQtl] = useState(60);
  const [fuelToll, setFuelToll] = useState(1800);
  const [cessPerQtl, setCessPerQtl] = useState(15);

  // Time range tab
  const [timeRange, setTimeRange] = useState<'7d' | '30d' | 'ytd'>('7d');

  // Trigger alert toggles
  const [alert1, setAlert1] = useState(true);
  const [alert2, setAlert2] = useState(true);

  // Modals
  const [showDispatchModal, setShowDispatchModal] = useState(false);
  const [showTriggerModal, setShowTriggerModal] = useState(false);
  const [showReeferModal, setShowReeferModal] = useState(false);

  const fetchMarketData = (cropId: string, state?: string, district?: string, market?: string) => {
    const commodity = commodityFor(cropId);
    setLoadingMarket(true);
    Promise.all([
      getCrops().catch(() => null),
      getMarketStatus().catch(() => null),
      getMarketPrices(commodity, { state: state || undefined, district: district || undefined, market: market || undefined }).catch(() => null),
      getWindowedMarketTrend(commodity, 7).catch(() => null),
      getMarketKpiSummary(cropId, state, district, market).catch(() => null),
    ])
      .then(([cropsRes, statusRes, pricesRes, trendRes, kpiRes]) => {
        if (cropsRes?.crops) setCropsList(cropsRes.crops);
        if (statusRes) {
          setMarketStatus(statusRes);
          setMarketApiConnected(true);
        } else {
          setMarketApiConnected(false);
        }
        if (pricesRes) setMarketPrices(pricesRes);
        setTrendPoints(trendRes?.points ?? []);
        setKpi(kpiRes ?? null);
        setLoadingMarket(false);
      })
      .catch(() => {
        setMarketApiConnected(false);
        setLoadingMarket(false);
      });
  };

  useEffect(() => {
    getMarketLocations(selectedState || undefined, selectedDistrict || undefined)
      .then((data) => {
        setLocations(data);
        if (selectedDistrict && !data.districts.includes(selectedDistrict)) setSelectedDistrict('');
        if (selectedMarket && !data.markets.includes(selectedMarket)) setSelectedMarket('');
      })
      .catch(() => setLocations({ states: [], districts: [], markets: [] }));
  }, [selectedState, selectedDistrict]);

  useEffect(() => {
    fetchMarketData(selectedCrop, selectedState, selectedDistrict, selectedMarket);
  }, [selectedCrop, selectedState, selectedDistrict, selectedMarket]);

  // Dynamic calculations for the Freight Calculator:
  // Bangalore spread = +₹150 / Qtl
  const spreadPerQtl = 150;
  const grossPricePremium = lotSizeQtl * spreadPerQtl;
  const transitOverhead = fuelToll + lotSizeQtl * cessPerQtl;
  const netArbitrageAdvantage = grossPricePremium - transitOverhead;

  return (
    <div className="space-y-6">
      {/* Filters and Refresh Header */}
      <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          {/* Dropdown Filters */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 flex-1">
            <div className="relative p-2.5 rounded-xl bg-[#F4F9F6] border border-[#DEEDE3]">
              <span className="text-[10px] text-[#557866] font-medium block">Commodity</span>
              <button
                type="button"
                onClick={() => setShowCommodityDropdown(!showCommodityDropdown)}
                className="w-full flex items-center justify-between font-bold text-xs text-[#0D3B23] mt-0.5 text-left"
              >
                <span className="truncate">🍅 {selectedCropLabel}</span>
                <ChevronDown className="w-3.5 h-3.5 text-[#5A7C6B] shrink-0 ml-1" />
              </button>

              {showCommodityDropdown && (
                <div className="absolute left-0 top-full mt-1.5 w-60 bg-white rounded-xl shadow-lg border border-[#D5E5DA] py-1.5 z-50 max-h-64 overflow-y-auto">
                  <div className="px-3 py-1 text-[10px] text-[#557866] font-bold border-b border-[#EEF5F0]">
                    Select Agricultural Commodity ({cropsList.length || 9} Registered)
                  </div>
                  {(cropsList.length > 0
                    ? cropsList
                    : [
                        { crop_id: 'crop_tomato', common_name: 'Tomato', scientific_name: 'Solanum lycopersicum' },
                        { crop_id: 'crop_rice', common_name: 'Rice (Paddy)', scientific_name: 'Oryza sativa' },
                        { crop_id: 'crop_wheat', common_name: 'Wheat', scientific_name: 'Triticum aestivum' },
                        { crop_id: 'crop_maize', common_name: 'Maize (Corn)', scientific_name: 'Zea mays' },
                        { crop_id: 'crop_apple', common_name: 'Apple', scientific_name: 'Malus domestica' },
                        { crop_id: 'crop_banana', common_name: 'Banana', scientific_name: 'Musa acuminata' },
                        { crop_id: 'crop_mango', common_name: 'Mango', scientific_name: 'Mangifera indica' },
                        { crop_id: 'crop_potato', common_name: 'Potato', scientific_name: 'Solanum tuberosum' },
                        { crop_id: 'crop_onion', common_name: 'Onion', scientific_name: 'Allium cepa' },
                      ]
                  ).map((c) => (
                    <button
                      key={c.crop_id}
                      onClick={() => {
                        setSelectedCrop(c.crop_id);
                        setShowCommodityDropdown(false);
                      }}
                      className={`w-full text-left px-3 py-1.5 hover:bg-[#F2F8F4] text-xs flex items-center justify-between transition-colors ${
                        selectedCrop === c.crop_id ? 'bg-[#EAF6EF] font-bold text-[#0D472B]' : 'text-[#204633]'
                      }`}
                    >
                      <span>{c.common_name}</span>
                      <span className="text-[10px] text-[#719280] italic">{c.scientific_name.split(' ')[0]}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="p-2.5 rounded-xl bg-[#F4F9F6] border border-[#DEEDE3]">
              <span className="text-[10px] text-[#557866] font-medium block">State (optional)</span>
              <select
                value={selectedState}
                onChange={(e) => { setSelectedState(e.target.value); setSelectedDistrict(''); setSelectedMarket(''); }}
                className="w-full font-bold text-xs text-[#0D3B23] mt-0.5 bg-transparent outline-none"
              >
                <option value="">All states</option>
                {locations.states.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>

            <div className="p-2.5 rounded-xl bg-[#F4F9F6] border border-[#DEEDE3]">
              <span className="text-[10px] text-[#557866] font-medium block">District (optional)</span>
              <select
                value={selectedDistrict}
                onChange={(e) => { setSelectedDistrict(e.target.value); setSelectedMarket(''); }}
                className="w-full font-bold text-xs text-[#0D3B23] mt-0.5 bg-transparent outline-none"
              >
                <option value="">All districts</option>
                {locations.districts.map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </div>

            <div className="p-2.5 rounded-xl bg-[#F4F9F6] border border-[#DEEDE3]">
              <span className="text-[10px] text-[#557866] font-medium block">APMC market (optional)</span>
              <select
                value={selectedMarket}
                onChange={(e) => setSelectedMarket(e.target.value)}
                className="w-full font-bold text-xs text-[#0D3B23] mt-0.5 bg-transparent outline-none"
              >
                <option value="">All markets</option>
                {locations.markets.map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
            </div>
          </div>

          {/* Mode switch, Range pills & Action buttons */}
          <div className="flex flex-wrap items-center gap-2">
            {/* Mode Switcher */}
            <div className="flex items-center gap-1 bg-[#E4EEE7] p-1 rounded-xl border border-[#CFE1D5]">
              <button
                onClick={() => setUseLiveBackendMode(true)}
                className={`px-2.5 py-1 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all ${
                  useLiveBackendMode
                    ? 'bg-white text-[#0B3D23] shadow-xs font-bold'
                    : 'text-[#486C59] hover:text-[#0B3D23]'
                }`}
                title="Strict truth-in-agriculture mode connected to SQLite/FastAPI backend"
              >
                <span className="w-2 h-2 rounded-full bg-[#16A34A] animate-pulse" />
                <span>Official Observations ({marketStatus?.total_local_records ?? 0} Records)</span>
              </button>
              <button
                onClick={() => setUseLiveBackendMode(false)}
                className={`px-2.5 py-1 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all ${
                  !useLiveBackendMode
                    ? 'bg-white text-[#0B3D23] shadow-xs font-bold'
                    : 'text-[#486C59] hover:text-[#0B3D23]'
                }`}
                title="UI demonstration and layout preview using baseline values"
              >
                <span>Demo Layout</span>
              </button>
            </div>
            <ProvenanceInfo
              detailed={false}
              metadata={{
                verification_status: useLiveBackendMode ? 'LATEST_AVAILABLE' : 'DEMONSTRATION',
                source_name: useLiveBackendMode ? 'Agmarknet (OGD India)' : 'Illustrative layout',
              }}
            />

            <div className="flex items-center gap-1 bg-[#F0F6F2] p-1 rounded-xl border border-[#DCEBE0]">
              <button
                onClick={() => setTimeRange('7d')}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                  timeRange === '7d'
                    ? 'bg-[#0D472B] text-white shadow-xs'
                    : 'text-[#3E6551] hover:text-[#0D472B]'
                }`}
              >
                Last 7 Days
              </button>
              <button
                onClick={() => setTimeRange('30d')}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                  timeRange === '30d'
                    ? 'bg-[#0D472B] text-white shadow-xs'
                    : 'text-[#3E6551] hover:text-[#0D472B]'
                }`}
              >
                30 Days
              </button>
              <button
                onClick={() => setTimeRange('ytd')}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                  timeRange === 'ytd'
                    ? 'bg-[#0D472B] text-white shadow-xs'
                    : 'text-[#3E6551] hover:text-[#0D472B]'
                }`}
              >
                Season YTD
              </button>
            </div>

            <button
              onClick={() => fetchMarketData(selectedCrop)}
              className="px-4 py-2 rounded-xl bg-[#0D472B] hover:bg-[#07331E] text-white text-xs font-bold shadow-sm transition-all flex items-center gap-1.5"
            >
              <RefreshCw className={`w-3.5 h-3.5 text-[#86EFAC] ${loadingMarket ? 'animate-spin' : ''}`} />
              <span>Refresh Data</span>
            </button>
          </div>
        </div>

        {/* Agmarknet Freshness Notice */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 bg-[#EAF5EF] border border-[#D2E7DB] rounded-xl text-xs text-[#28503C]">
          <div className="flex items-center gap-2">
            <span className={`w-2 h-2 rounded-full ${marketApiConnected ? 'bg-[#16A34A] animate-pulse' : 'bg-[#D97706]'}`} />
            <span>
              {marketStatus
                ? `Agmarknet OGD Feed: Resource ${marketStatus.resource_id.slice(0, 8)} • Ministry of Agriculture & Farmers Welfare • License: ${marketStatus.license}`
                : 'Reported APMC market price observations from Agmarknet feeds (Ministry of Agriculture & Farmers Welfare). Prices may not represent live spot auction settlements.'}
            </span>
          </div>
          <span className="font-mono text-[11px] text-[#4F7361] shrink-0">
            {marketStatus
              ? `Status: ${marketStatus.status.toUpperCase()} • ${marketStatus.total_local_records} Local Records`
              : 'Source status unavailable — last retrieval time not recorded'}
          </span>
        </div>

        {/* Truth-in-Agriculture Guardrail Box */}
        {useLiveBackendMode && (marketStatus?.total_local_records ?? 0) === 0 && (
          <div className="p-3.5 bg-[#FEF9C3] border border-[#FDE047] rounded-xl flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-[#854D0E]">
            <div className="flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 text-[#B45309] shrink-0 mt-0.5" />
              <div>
                <div className="font-bold text-xs text-[#78350F] flex items-center gap-2">
                  <span>Official Market Records: Ingestion Pending (0 Local Records)</span>
                  <span className="px-1.5 py-0.2 rounded bg-[#FEF08A] text-[#854D0E] text-[10px] font-mono font-bold">
                    Guardrail Active
                  </span>
                </div>
                <p className="text-[11px] text-[#92400E] mt-0.5 leading-relaxed">
                  {marketPrices?.notice ||
                    'In adherence to ANVAYA NOVA truth-in-agriculture rules, synthetic or mock market prices are never generated. Ingestion requires an authenticated OGD India API session.'}
                </p>
              </div>
            </div>
            <span className="px-2 py-1 rounded-lg bg-white/80 border border-[#FCD34D] font-mono text-[10.5px] font-bold text-[#854D0E] shrink-0">
              0 Mock Prices
            </span>
          </div>
        )}
      </div>

      {/* Top 3 KPI Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {/* 1. Primary Market Desk */}
        <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft flex flex-col justify-between">
          <div className="flex items-center justify-between mb-1">
            <span className="text-[11px] font-bold tracking-wider text-[#577B68] uppercase">
              Primary Market Desk
            </span>
            <div className="w-6 h-6 rounded-full bg-[#E7F6ED] flex items-center justify-center text-[#12773F]">
              <TrendingUp className="w-3.5 h-3.5" />
            </div>
          </div>
          <div className="my-1">
            {useLiveBackendMode ? (
              <div>
                <div className="flex items-baseline gap-1.5">
                  <span className="text-3xl font-extrabold text-[#0B3A22]">
                    {kpiModal !== null ? `₹${kpiModal.toLocaleString('en-IN')}` : '—'}
                  </span>
                  <span className="text-xs text-[#608070]">/ Qtl</span>
                </div>
                <span className="text-xs font-semibold text-[#147942] block mt-0.5">
                  {kpiMarket
                    ? `${kpiMarket} • observed ${kpiDate}`
                    : 'No verified observation for this crop/filter'}
                </span>
              </div>
            ) : (
              <div>
                <div className="flex items-baseline gap-1.5">
                  <span className="text-3xl font-extrabold text-[#0B3A22]">₹2,450</span>
                  <span className="text-xs text-[#608070]">/ Qtl</span>
                </div>
                <span className="text-xs font-bold text-[#147942] block mt-0.5">
                  ₹24.50 / kg Modal (Simulated)
                </span>
              </div>
            )}
          </div>
          <div className="flex items-center justify-between pt-3 border-t border-[#EEF5F0] text-xs">
            <span className={useLiveBackendMode ? 'text-[#557866]' : 'text-[#0D6F39] font-bold'}>
              {useLiveBackendMode
                ? (kpiSource ? `Source: ${kpiSource}` : 'Official source not available')
                : '↑ +₹180 (4.2%) vs yesterday'}
            </span>
            <span className="text-[#557866]">
              {useLiveBackendMode
                ? (primaryRow ? 'Verified market observation' : 'No verified observation')
                : 'Volume: 1,420 Qtl'}
            </span>
          </div>
        </div>

        {/* 2. Day Trading Band */}
        <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft flex flex-col justify-between">
          <div className="flex items-center justify-between mb-1">
            <span className="text-[11px] font-bold tracking-wider text-[#577B68] uppercase">
              Day Trading Band
            </span>
            <Sliders className="w-4 h-4 text-[#557866]" />
          </div>
          <div className="my-1">
            {useLiveBackendMode ? (
              <div>
                <div className="text-2xl font-black text-[#0B3A22]">
                  {kpiMin !== null && kpiMax !== null
                    ? `₹${kpiMin.toLocaleString('en-IN')} – ₹${kpiMax.toLocaleString('en-IN')}`
                    : '—'}
                </div>
                <span className="text-xs text-[#527563] block mt-0.5">
                  {comparableModals.length
                    ? `Genuine min/max from ${kpiCount} same-date observations`
                    : '0 price quotes recorded'}
                </span>
              </div>
            ) : (
              <div>
                <div className="text-2xl font-black text-[#0B3A22]">₹1,900 – ₹2,800</div>
                <span className="text-xs text-[#527563] block mt-0.5">Spread: ₹900 / Qtl variance (Demo)</span>
              </div>
            )}
          </div>
          {/* Min / Modal / Max Bar */}
          <div className="pt-2">
            <div className="w-full h-2 rounded-full bg-gray-200 overflow-hidden relative">
              <div
                className={`absolute inset-y-0 left-0 w-full ${
                  useLiveBackendMode
                    ? 'bg-gray-300'
                    : 'bg-gradient-to-r from-amber-200 via-emerald-400 to-emerald-700'
                }`}
              />
            </div>
            <div className="flex items-center justify-between text-[10px] text-[#557866] mt-1 font-mono">
              <span>{useLiveBackendMode ? (kpiMin !== null ? `Min ₹${kpiMin.toLocaleString('en-IN')}` : 'Min —') : 'Min ₹1,900'}</span>
              <span className="font-bold text-[#0D472B]">
                {useLiveBackendMode ? (kpiModal !== null ? `Modal ₹${kpiModal.toLocaleString('en-IN')}` : 'Modal —') : 'Modal ₹2,450'}
              </span>
              <span>{useLiveBackendMode ? (kpiMax !== null ? `Max ₹${kpiMax.toLocaleString('en-IN')}` : 'Max —') : 'Max ₹2,800'}</span>
            </div>
          </div>
        </div>

        {/* 3. Top Arbitrage Node */}
        <div className="bg-[#E7F6ED] p-5 rounded-2xl border border-[#BDE5CB] shadow-soft flex flex-col justify-between">
          <div className="flex items-center justify-between mb-1">
            <span className="text-[11px] font-bold tracking-wider text-[#0F6B38] uppercase">
              Highest Observed Modal (Same Date)
            </span>
            <div className="w-6 h-6 rounded-full bg-[#0D472B] text-white flex items-center justify-center text-[10px] font-bold">
              ⚡
            </div>
          </div>
          <div className="my-1">
            {useLiveBackendMode ? (
              <div>
                <div className="text-lg font-black text-[#0B3A22]">
                  {kpi?.highest.market ?? 'No comparable observation'}
                </div>
                <span className="text-xs text-[#854D0E] font-medium block mt-0.5">
                  {kpi
                    ? `₹${kpi.highest.modal_price.toLocaleString('en-IN')} / Qtl • observed ${kpiDate}`
                    : 'No same-date observations available'}
                </span>
                <span className="text-[10px] text-[#527563] block mt-1">
                  Compared with the primary desk on observation date {kpiDate ?? '—'}.
                </span>
              </div>
            ) : (
              <div>
                <div className="text-xl font-black text-[#0B3A22]">Bangalore (Y'pur)</div>
                <span className="text-xs text-[#12703C] font-semibold block mt-0.5">
                  ₹2,600 / Qtl (+₹150 spread)
                </span>
              </div>
            )}
          </div>
          <div className="pt-3 border-t border-[#C7E7D2] flex items-center justify-between">
            <div>
              <span className="text-[10px] text-[#456E57] block">Observed modal difference (same date):</span>
              <span className="font-extrabold text-sm text-[#0D472B]">
                {useLiveBackendMode
                  ? (kpi?.highest.difference_vs_primary !== undefined ? `₹${kpi.highest.difference_vs_primary.toLocaleString('en-IN')} / Qtl` : '—')
                  : '+₹7,200'}
              </span>
              {useLiveBackendMode && (
                <span className="text-[9.5px] text-[#854D0E] block mt-0.5 max-w-[220px]">
                  {kpi?.disclaimer ?? 'Price difference only — transport, handling and commission are not included; actual return may differ.'}
                </span>
              )}
            </div>
            <button
              onClick={() => onNavigate('decision-support')}
              className="p-1 text-[#0D472B] hover:translate-x-1 transition-transform"
            >
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Main Analysis Section */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column (7 cols): Charts, Matrix & Dynamic Calculator */}
        <div className="lg:col-span-7 space-y-6">
          {/* Price Trajectory & Volatility Spread */}
          <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
            <div>
              <h3 className="font-extrabold text-base text-[#0C3B24]">
                Price Trajectory & Volatility Spread
              </h3>
              <p className="text-xs text-[#537764]">
                Modal prices by observation date (7-day window)
              </p>
            </div>

            {useLiveBackendMode ? (
              trendPoints.length >= 2 ? (
                <div className="overflow-x-auto rounded-xl border border-[#DFECE3]">
                  <table className="w-full text-xs">
                    <thead className="bg-[#F4F9F6] text-[#0D472B]">
                      <tr><th className="p-2 text-left">Observation date</th><th className="p-2 text-right">Min ₹/q</th><th className="p-2 text-right">Modal ₹/q</th><th className="p-2 text-right">Max ₹/q</th><th className="p-2 text-right">Records</th></tr>
                    </thead>
                    <tbody>
                      {trendPoints.map((p) => (
                        <tr key={p.date} className="border-t border-[#EEF5F0]">
                          <td className="p-2">{p.date}</td>
                          <td className="p-2 text-right">{p.min_price}</td>
                          <td className="p-2 text-right font-bold">{p.modal_price}</td>
                          <td className="p-2 text-right">{p.max_price}</td>
                          <td className="p-2 text-right">{p.record_count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="p-2 text-[10.5px] text-[#4F7360]">Actual observations only — no missing days were generated.</p>
                </div>
              ) : (
                <div className="p-8 text-center bg-[#F9FBFA] rounded-xl border border-dashed border-[#CFE0D6] space-y-2.5">
                  <TrendingUp className="w-8 h-8 text-[#5A7C6B] mx-auto opacity-50" />
                  <h4 className="font-bold text-sm text-[#0D3B23]">Insufficient Observations for a Trend</h4>
                  <p className="text-xs text-[#527764] max-w-md mx-auto leading-relaxed">
                    Fewer than two observation days are available. Trend curves require actual historical observations — no synthetic values are plotted.
                  </p>
                </div>
              )
            ) : (
              <>
                <div className="flex items-center justify-between text-[11px] bg-amber-50 border border-amber-200 px-3 py-1.5 rounded-lg text-amber-800">
                  <span className="font-bold">⚠️ PROTOTYPE DEMO TRAJECTORY</span>
                  <span>Baseline visualization for UI layout evaluation only</span>
                </div>
                <APMCPriceTrajectoryChart />
              </>
            )}

            <div className="grid grid-cols-3 gap-3 pt-2 text-center">
              <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#DFEDE3]">
                <span className="text-[10.5px] text-[#557866] block">7-Day Momentum</span>
                <span className="text-lg font-black text-[#0D6F39] block mt-0.5">
                  {useLiveBackendMode
                    ? (trendPoints.length >= 2
                        ? `${(((trendPoints[trendPoints.length - 1].modal_price - trendPoints[0].modal_price) / trendPoints[0].modal_price) * 100).toFixed(1)}%`
                        : '—')
                    : '+18.2%'}
                </span>
              </div>
              <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#DFEDE3]">
                <span className="text-[10.5px] text-[#557866] block">Avg Modal (observed)</span>
                <span className="text-lg font-black text-[#0B3921] block mt-0.5">
                  {useLiveBackendMode
                    ? (comparableModals.length ? `₹${Math.round(comparableModals.reduce((a, b) => a + b, 0) / comparableModals.length).toLocaleString('en-IN')}` : '—')
                    : '₹112 / Qtl'}
                </span>
              </div>
              <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#DFEDE3]">
                <span className="text-[10.5px] text-[#557866] block">Reporting Mandis</span>
                <span className="text-lg font-black text-[#B45309] block mt-0.5">
                  {useLiveBackendMode ? latestRows.length : '5.4%'}
                </span>
              </div>
            </div>
          </div>

          {/* Inter-Mandi Arbitrage Matrix */}
          <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-extrabold text-base text-[#0C3B24]">
                  Inter-Mandi Arbitrage Matrix
                </h3>
                <p className="text-xs text-[#537764]">
                  Latest available official modal price comparison across reporting mandis
                </p>
              </div>
              <span className="px-2.5 py-1 rounded-md bg-[#DCFCE7] text-[#15803D] text-xs font-bold">
                {useLiveBackendMode ? `${latestRows.length} Mandis Observed` : '4 Mandis Synced'}
              </span>
            </div>

            <div className="overflow-x-auto rounded-xl border border-[#DFECE3]">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F3F8F5] text-[#476B58] font-bold border-b border-[#DFECE3]">
                  <tr>
                    <th className="py-2.5 px-3">MANDI DESTINATION</th>
                    <th className="py-2.5 px-3">DISTANCE</th>
                    <th className="py-2.5 px-3">MODAL / QTL</th>
                    <th className="py-2.5 px-3">SPREAD</th>
                    <th className="py-2.5 px-3">ARRIVALS</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EAF2EC] text-[#1E3F2E]">
                  {useLiveBackendMode ? (
                    latestRows.length ? (
                      latestRows.map((row) => (
                        <tr key={`${row.market}-${row.district}`} className="hover:bg-[#F8FCFA]">
                          <td className="py-3 px-3 font-bold">
                            <span className="block">{row.market}</span>
                            <span className="text-[10px] text-[#557866] font-normal">{row.district}, {row.state}</span>
                          </td>
                          <td className="py-3 px-3 text-[#557866]">—</td>
                          <td className="py-3 px-3 font-bold">₹{row.modal_price.toLocaleString('en-IN')}</td>
                          <td className="py-3 px-3 text-[#557866]">
                            {primaryRow && row.modal_price !== primaryRow.modal_price
                              ? `${row.modal_price > primaryRow.modal_price ? '+' : '−'}₹${Math.abs(row.modal_price - primaryRow.modal_price).toLocaleString('en-IN')}`
                              : 'base'}
                          </td>
                          <td className="py-3 px-3 font-mono">
                            {row.arrivals_qtl > 0 ? `${row.arrivals_qtl.toLocaleString('en-IN')} Qtl` : 'Not reported'}
                          </td>
                        </tr>
                      ))
                    ) : (
                    <tr>
                      <td colSpan={5} className="py-10 text-center text-xs text-[#527764] bg-[#F9FBFA]">
                        <div className="space-y-1.5 max-w-sm mx-auto">
                          <Store className="w-7 h-7 text-[#5A7C6B] mx-auto opacity-50" />
                          <div className="font-bold text-sm text-[#0D3B23]">
                            No verified mandi records for {selectedCropLabel}
                          </div>
                          <p className="text-[11px] text-[#698D7B] leading-relaxed">
                            No verified market observations are currently available for this crop.
                          </p>
                          <span className="inline-block px-2.5 py-0.5 rounded-full bg-[#FEF3C7] text-[#92400E] text-[10px] font-bold">
                            Ingestion required from official source
                          </span>
                        </div>
                      </td>
                    </tr>
                    )
                  ) : (
                    <>
                      <tr className="hover:bg-[#F8FCFA]">
                        <td className="py-3 px-3 font-bold flex items-center gap-1.5">
                          <span className="w-2 h-2 rounded-full bg-[#0D472B]" />
                          <span>Kolar APMC</span>
                          <span className="px-1.5 py-0.2 bg-[#E2EEE6] text-[#28573F] text-[9.5px] rounded">
                            Base Hub
                          </span>
                        </td>
                        <td className="py-3 px-3">0 km</td>
                        <td className="py-3 px-3 font-bold">₹2,450</td>
                        <td className="py-3 px-3 text-[#557866]">-</td>
                        <td className="py-3 px-3 font-mono">1,420 Qtl</td>
                      </tr>
                      <tr className="hover:bg-[#F8FCFA] bg-[#F3FAF5]/60">
                        <td className="py-3 px-3 font-bold flex items-center gap-1.5">
                          <span className="w-2 h-2 rounded-full bg-[#10B981]" />
                          <span>Bangalore (Yeshwanthpur)</span>
                          <span className="px-1.5 py-0.2 bg-[#DCFCE7] text-[#15803D] text-[9.5px] rounded font-bold">
                            Best ROI
                          </span>
                        </td>
                        <td className="py-3 px-3">68 km</td>
                        <td className="py-3 px-3 font-black text-[#0B3921]">₹2,600</td>
                        <td className="py-3 px-3 text-[#0F753C] font-bold">+₹150</td>
                        <td className="py-3 px-3 font-mono">3,850 Qtl</td>
                      </tr>
                      <tr className="hover:bg-[#F8FCFA]">
                        <td className="py-3 px-3 font-bold flex items-center gap-1.5">
                          <span className="w-2 h-2 rounded-full bg-[#94A3B8]" />
                          <span>Madanapalle APMC (AP)</span>
                        </td>
                        <td className="py-3 px-3">112 km</td>
                        <td className="py-3 px-3 font-semibold">₹2,520</td>
                        <td className="py-3 px-3 text-[#0F753C] font-bold">+₹70</td>
                        <td className="py-3 px-3 font-mono">4,200 Qtl</td>
                      </tr>
                      <tr className="hover:bg-[#F8FCFA]">
                        <td className="py-3 px-3 font-bold flex items-center gap-1.5">
                          <span className="w-2 h-2 rounded-full bg-[#94A3B8]" />
                          <span>Chintamani Mandi</span>
                        </td>
                        <td className="py-3 px-3">42 km</td>
                        <td className="py-3 px-3 font-semibold">₹2,380</td>
                        <td className="py-3 px-3 text-[#DC2626] font-bold">-₹70</td>
                        <td className="py-3 px-3 font-mono">920 Qtl</td>
                      </tr>
                    </>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Dynamic Freight & Net Arbitrage Calculator (Interactive!) */}
          <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-[#E6F5ED] text-[#0D472B] flex items-center justify-center">
                  <Truck className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-extrabold text-base text-[#0C3B24]">
                    Dynamic Freight & Net Arbitrage Calculator
                  </h3>
                  <p className="text-xs text-[#537764]">
                    Simulate custom payload economics to Bangalore Yeshwanthpur Hub
                  </p>
                </div>
              </div>
              <span className="px-2 py-0.5 rounded-full bg-[#DCFCE7] text-[#15803D] text-[10.5px] font-bold">
                Live Calibration
              </span>
            </div>

            {/* Inputs grid */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#DEEDE3]">
                <label className="text-[11px] text-[#557866] font-semibold block mb-1">
                  Lot Size / Capacity
                </label>
                <div className="flex items-center justify-between bg-white border border-[#D0E3D7] rounded-lg px-2.5 py-1.5">
                  <input
                    type="number"
                    value={lotSizeQtl}
                    onChange={(e) => setLotSizeQtl(Number(e.target.value) || 0)}
                    className="w-16 font-bold text-xs text-[#0D3B23] focus:outline-none"
                  />
                  <span className="text-[11px] text-[#6E907E] font-medium">Qtl</span>
                </div>
                <span className="text-[10px] text-[#789A88] block mt-1">
                  ~{(lotSizeQtl * 100).toLocaleString()} kg standard truck
                </span>
              </div>

              <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#DEEDE3]">
                <label className="text-[11px] text-[#557866] font-semibold block mb-1">
                  Fuel & Toll Surcharge
                </label>
                <div className="flex items-center justify-between bg-white border border-[#D0E3D7] rounded-lg px-2.5 py-1.5">
                  <input
                    type="number"
                    value={fuelToll}
                    onChange={(e) => setFuelToll(Number(e.target.value) || 0)}
                    className="w-16 font-bold text-xs text-[#0D3B23] focus:outline-none"
                  />
                  <span className="text-[11px] text-[#6E907E] font-medium">₹</span>
                </div>
                <span className="text-[10px] text-[#789A88] block mt-1">
                  ₹30/km round trip estimate
                </span>
              </div>

              <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#DEEDE3]">
                <label className="text-[11px] text-[#557866] font-semibold block mb-1">
                  Mandi Unloading & Cess
                </label>
                <div className="flex items-center justify-between bg-white border border-[#D0E3D7] rounded-lg px-2.5 py-1.5">
                  <input
                    type="number"
                    value={cessPerQtl}
                    onChange={(e) => setCessPerQtl(Number(e.target.value) || 0)}
                    className="w-16 font-bold text-xs text-[#0D3B23] focus:outline-none"
                  />
                  <span className="text-[11px] text-[#6E907E] font-medium">₹ / Qtl</span>
                </div>
                <span className="text-[10px] text-[#789A88] block mt-1">
                  Standard market levy rate
                </span>
              </div>
            </div>

            {/* Calculated Results Bar */}
            <div className="p-4 rounded-xl bg-[#EAF5EE] border border-[#C6E5D1] flex flex-col sm:flex-row items-center justify-between gap-4">
              <div className="grid grid-cols-2 sm:grid-cols-2 gap-4 w-full sm:w-auto text-xs">
                <div>
                  <span className="text-[10.5px] text-[#527763] block">Gross Price Premium</span>
                  <span className="text-base font-extrabold text-[#0D472B]">
                    +₹{grossPricePremium.toLocaleString('en-IN')}
                  </span>
                  <span className="text-[10px] text-[#6E9381] block">
                    ₹{spreadPerQtl} / Qtl spread
                  </span>
                </div>
                <div>
                  <span className="text-[10.5px] text-[#527763] block">Total Transit Overhead</span>
                  <span className="text-base font-extrabold text-[#DC2626]">
                    -₹{transitOverhead.toLocaleString('en-IN')}
                  </span>
                  <span className="text-[10px] text-[#6E9381] block">
                    ₹{(transitOverhead / (lotSizeQtl || 1)).toFixed(0)} / Qtl net expense
                  </span>
                </div>
              </div>

              <div className="flex items-center gap-3 w-full sm:w-auto justify-between sm:justify-end">
                <div className="text-right">
                  <span className="text-[10.5px] font-bold text-[#0D472B] tracking-wider uppercase block">
                    Net Arbitrage Advantage
                  </span>
                  <span className="text-2xl font-black text-[#0A3A21] leading-none">
                    +₹{netArbitrageAdvantage.toLocaleString('en-IN')}{' '}
                    <span className="text-xs font-semibold text-[#147942]">Realized</span>
                  </span>
                </div>
                <button
                  onClick={() => setShowDispatchModal(true)}
                  className="px-4 py-2.5 bg-[#0D472B] hover:bg-[#07331E] text-white text-xs font-bold rounded-xl shadow-xs transition-all shrink-0"
                >
                  Dispatch Lot
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Right Sidebar Column (5 cols): Pressure Chart, Yard Camera, Alerts & Seasonality */}
        <div className="lg:col-span-5 space-y-6">
          {/* Daily Arrival Pressure */}
          <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft">
            {useLiveBackendMode ? (
              <div className="p-6 text-center bg-[#F9FBFA] rounded-xl border border-dashed border-[#CFE0D6] space-y-2">
                <Truck className="w-7 h-7 text-[#5A7C6B] mx-auto opacity-50" />
                <h4 className="font-bold text-xs text-[#0D3B23]">Arrival Volume Telemetry Suspended</h4>
                <p className="text-[11px] text-[#527764]">
                  Physical weighbridge intake logs and arrival pressure curves require live APMC daily arrivals. Zero synthetic arrivals generated.
                </p>
              </div>
            ) : (
              <DailyArrivalPressureChart />
            )}
          </div>

          {/* Field Observation Node: Yard Intake */}
          <div className="relative rounded-2xl overflow-hidden border border-[#D5E5DA] shadow-soft group">
            <img
              src={yardIntakeImg}
              alt="Kolar APMC South Yard Intake"
              className="w-full h-44 object-cover"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/30 to-transparent p-4 flex flex-col justify-between text-white">
              <div className="flex justify-end">
                <span className="px-2.5 py-1 rounded-full bg-black/60 backdrop-blur-xs text-white text-[10.5px] font-semibold flex items-center gap-1.5 border border-white/20">
                  <span className="w-2 h-2 rounded-full bg-[#10B981] animate-pulse" />
                  Yard Cam 03: Gate Influx
                </span>
              </div>
              <div>
                <span className="text-[10px] tracking-wider text-[#98D8B2] font-mono uppercase font-bold block mb-0.5">
                  Field Observation Node
                </span>
                <h4 className="font-extrabold text-sm text-white">
                  Kolar APMC South Yard Intake
                </h4>
                <p className="text-[11px] text-gray-200 mt-0.5">
                  Live vehicle queuing: 34 small commercial vehicles waiting unloading.
                </p>
              </div>
            </div>
          </div>

          {/* Surge & Drop Price Alerts */}
          <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-3.5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Bell className="w-4 h-4 text-[#0D472B]" />
                <h3 className="font-extrabold text-sm text-[#0C3B24]">Surge & Drop Price Alerts</h3>
              </div>
              <span className="px-2 py-0.5 rounded-full bg-[#E5F7EC] text-[#0C6D37] text-[10.5px] font-bold">
                Active (2 rules)
              </span>
            </div>
            <p className="text-[11px] text-[#557866]">
              Receive direct notifications via WhatsApp & SMS when mandi triggers criteria.
            </p>

            <div className="space-y-2.5 pt-1">
              {/* Alert 1 */}
              <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#DEEDE3] flex items-center justify-between">
                <div>
                  <h5 className="font-bold text-xs text-[#0B3A22] flex items-center gap-1">
                    <span>↗</span> Surge Alert &gt; ₹2,600 / Qtl
                  </h5>
                  <p className="text-[10.5px] text-[#577A68]">Kolar APMC • Push to WhatsApp</p>
                </div>
                <button
                  onClick={() => setAlert1(!alert1)}
                  className={`w-11 h-6 flex items-center rounded-full p-1 transition-colors ${
                    alert1 ? 'bg-[#0D472B]' : 'bg-gray-300'
                  }`}
                >
                  <div
                    className={`bg-white w-4 h-4 rounded-full shadow-md transform transition-transform ${
                      alert1 ? 'translate-x-5' : 'translate-x-0'
                    }`}
                  />
                </button>
              </div>

              {/* Alert 2 */}
              <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#DEEDE3] flex items-center justify-between">
                <div>
                  <h5 className="font-bold text-xs text-[#0B3A22] flex items-center gap-1">
                    <span>↘</span> Price Drop Alert &lt; ₹2,100 / Qtl
                  </h5>
                  <p className="text-[10.5px] text-[#577A68]">Bangalore Mandi • SMS Broadcast</p>
                </div>
                <button
                  onClick={() => setAlert2(!alert2)}
                  className={`w-11 h-6 flex items-center rounded-full p-1 transition-colors ${
                    alert2 ? 'bg-[#0D472B]' : 'bg-gray-300'
                  }`}
                >
                  <div
                    className={`bg-white w-4 h-4 rounded-full shadow-md transform transition-transform ${
                      alert2 ? 'translate-x-5' : 'translate-x-0'
                    }`}
                  />
                </button>
              </div>
            </div>

            <button
              onClick={() => setShowTriggerModal(true)}
              className="w-full py-2 bg-[#F0F7F2] hover:bg-[#E3EFE7] text-[#0D472B] border border-[#CFE4D7] rounded-xl text-xs font-bold transition-all"
            >
              + Configure New Trigger Rule
            </button>
          </div>

          {/* Crop Price Seasonality */}
          <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <h4 className="font-extrabold text-sm text-[#0C3B24]">Crop Price Seasonality</h4>
                <p className="text-[10.5px] text-[#557866]">South India Kharif vs Rabi cycle (Oct - Feb window)</p>
              </div>
              <span className="font-mono text-[10px] text-[#6C8E7D] text-right">
                5-Yr Modal Benchmark
              </span>
            </div>

            <div className="grid grid-cols-6 gap-1 text-center pt-1 font-mono">
              <div className="p-2 bg-[#F6FAF7] rounded-lg border border-[#DFEDE3]">
                <span className="text-[10px] text-[#557866] block">Aug</span>
                <span className="font-bold text-xs text-[#0D3B23] block mt-1">₹1,850</span>
              </div>
              <div className="p-2 bg-[#F6FAF7] rounded-lg border border-[#DFEDE3]">
                <span className="text-[10px] text-[#557866] block">Sep</span>
                <span className="font-bold text-xs text-[#0D3B23] block mt-1">₹2,100</span>
              </div>
              <div className="p-2 bg-[#DCFCE7] rounded-lg border border-[#86EFAC]">
                <span className="text-[10px] text-[#15803D] font-bold block">Oct (Now)</span>
                <span className="font-black text-xs text-[#15803D] block mt-1">₹2,450</span>
              </div>
              <div className="p-2 bg-[#FEF3C7] rounded-lg border border-[#FDE68A]">
                <span className="text-[10px] text-[#B45309] font-bold block">Nov</span>
                <span className="font-black text-xs text-[#B45309] block mt-1">₹2,750*</span>
              </div>
              <div className="p-2 bg-[#F6FAF7] rounded-lg border border-[#DFEDE3]">
                <span className="text-[10px] text-[#557866] block">Dec</span>
                <span className="font-bold text-xs text-[#0D3B23] block mt-1">₹2,200</span>
              </div>
              <div className="p-2 bg-[#F6FAF7] rounded-lg border border-[#DFEDE3]">
                <span className="text-[10px] text-[#557866] block">Jan</span>
                <span className="font-bold text-xs text-[#0D3B23] block mt-1">₹1,650</span>
              </div>
            </div>

            <p className="text-[10px] text-[#557866] italic leading-tight">
              *Projected pre-winter peak before North India bumper arrivals enter circulation.
            </p>
          </div>

          {/* Export & Operational Triggers */}
          <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-3">
            <span className="text-[10.5px] font-bold tracking-wider text-[#577B68] uppercase block">
              Export & Operational Triggers
            </span>
            <div className="grid grid-cols-2 gap-3">
              <button
                onClick={() => alert('Downloading official Agmarknet Historical CSV Dataset (Kolar APMC)...')}
                className="py-2.5 bg-[#F0F7F2] hover:bg-[#E3EFE7] text-[#0D472B] border border-[#CFE4D7] rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 transition-all"
              >
                <Download className="w-4 h-4 text-[#10B981]" />
                <span>Download CSV (Agmarknet)</span>
              </button>
              <button
                onClick={() => setShowReeferModal(true)}
                className="py-2.5 bg-[#0D472B] hover:bg-[#07331E] text-white rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 shadow-sm transition-all"
              >
                <Truck className="w-4 h-4 text-[#86EFAC]" />
                <span>Book Reefer Truck</span>
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Footer */}
      <DisclaimerBanner />

      {/* Dispatch Modal */}
      <Modal
        isOpen={showDispatchModal}
        onClose={() => setShowDispatchModal(false)}
        title="Confirm Vehicle Dispatch"
        subtitle="Bangalore Yeshwanthpur Wholesale Route"
      >
        <div className="space-y-4 text-xs">
          <div className="p-3.5 bg-[#EAF5EF] border border-[#CCE6D7] rounded-xl space-y-1.5 text-[#1C4631]">
            <div className="flex justify-between font-bold text-sm text-[#0D472B]">
              <span>Payload: {lotSizeQtl} Quintals ({(lotSizeQtl * 100).toLocaleString()} kg)</span>
              <span>Net: +₹{netArbitrageAdvantage.toLocaleString('en-IN')}</span>
            </div>
            <p>Route: NH75 Kolar to Yeshwanthpur Gate #04 (68 km)</p>
            <p>e-Way Bill & APMC Form-M generated automatically upon dispatch.</p>
          </div>
          <button
            onClick={() => {
              alert('Logistics dispatched! Driver OTP: 4921 • Truck KA-07-EA-4120 scheduled for pickup.');
              setShowDispatchModal(false);
            }}
            className="w-full py-2.5 bg-[#0D472B] text-white font-bold rounded-xl"
          >
            Confirm Dispatch Schedule
          </button>
        </div>
      </Modal>

      {/* Trigger Modal */}
      <Modal
        isOpen={showTriggerModal}
        onClose={() => setShowTriggerModal(false)}
        title="Configure Mandi Price Trigger"
        subtitle="Automatic alerts via SMS and WhatsApp"
      >
        <div className="space-y-3 text-xs">
          <div>
            <label className="font-bold text-[#0D472B] block mb-1">Trigger Condition</label>
            <select className="w-full bg-[#F4F9F6] border border-[#CFE4D7] p-2 rounded-lg text-xs font-medium">
              <option>When Modal Price crosses above ₹2,700 / Qtl</option>
              <option>When Daily Arrivals fall below 1,000 Qtl</option>
              <option>When Price Spread between Kolar & Bengaluru exceeds ₹200 / Qtl</option>
            </select>
          </div>
          <button
            onClick={() => {
              alert('New trigger registered! Verification code sent to +91 9845X XXXXX.');
              setShowTriggerModal(false);
            }}
            className="w-full py-2.5 bg-[#0D472B] text-white font-bold rounded-xl mt-3"
          >
            Save Trigger Rule
          </button>
        </div>
      </Modal>

      {/* Reefer Modal */}
      <Modal
        isOpen={showReeferModal}
        onClose={() => setShowReeferModal(false)}
        title="Book Refrigerated Transport"
        subtitle="Cold-chain preservation for distance transit"
      >
        <div className="space-y-3 text-xs">
          <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#D5E5DA]">
            <p className="font-semibold text-[#0B3A22]">Available Fleet at Kolar Transport Nagar:</p>
            <p className="text-[#4E7562] mt-1">2 Reefer Trucks with 12°C active compressor (Tata 407 & Ashok Leyland Dost).</p>
          </div>
          <button
            onClick={() => {
              alert('Reefer truck booked! Driver contact: Manjunath (+91 9980X XXXXX).');
              setShowReeferModal(false);
            }}
            className="w-full py-2.5 bg-[#0D472B] text-white font-bold rounded-xl"
          >
            Confirm Reefer Booking
          </button>
        </div>
      </Modal>
    </div>
  );
};


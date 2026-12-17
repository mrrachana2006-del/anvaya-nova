import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  CalendarDays,
  ChevronDown,
  Clock,
  FileText,
  Info,
  MapPin,
  RefreshCw,
  Sliders,
  Store,
  TrendingUp,
} from 'lucide-react';
import { DisclaimerBanner } from '../components/common/DisclaimerBanner';
import { PageId } from '../data/types';
import {
  getCrops,
  getMarketStatus,
  getMarketPrices,
  getMarketLocations,
  getMarketKpiSummary,
  type CropSummary,
  type MarketKpiSummary,
  type MarketPriceItem,
  type MarketPricesResponse,
  type MarketStatusResponse,
} from '../services/api';
import {
  latestObservationDate,
  latestRowPerMarket,
  modalPriceRangePerKg,
  normaliseObservationDate,
  observationAgeDays,
  observationDateLabel,
  rowsOnLatestDate,
  summariseByDistrict,
} from '../lib/marketInsights';
import { cx } from '../lib/format';
import {
  PageHeader,
  SectionCard,
  Card,
  Button,
  ProvenanceBadge,
  StatusBadge,
  StatCard,
  EmptyState,
  ErrorState,
  LoadingState,
  Notice,
} from '../components/ui';

// Map crop ids to the commodity names used by AGMARKNET (kept in sync with backend).
const CROP_COMMODITY: Record<string, string> = {
  crop_wheat: 'Wheat',
  crop_rice: 'Rice',
  crop_maize: 'Maize',
  crop_ragi: 'Ragi',
  crop_tomato: 'Tomato',
  crop_potato: 'Potato',
  crop_onion: 'Onion',
  crop_ginger: 'Ginger',
  crop_mango: 'Mango',
  crop_banana: 'Banana',
  crop_apple: 'Apple',
};

const FALLBACK_CROPS = [
  { id: 'crop_tomato', name: 'Tomato', scientific: 'Solanum lycopersicum' },
  { id: 'crop_rice', name: 'Rice (Paddy)', scientific: 'Oryza sativa' },
  { id: 'crop_wheat', name: 'Wheat', scientific: 'Triticum aestivum' },
  { id: 'crop_maize', name: 'Maize (Corn)', scientific: 'Zea mays' },
  { id: 'crop_potato', name: 'Potato', scientific: 'Solanum tuberosum' },
  { id: 'crop_onion', name: 'Onion', scientific: 'Allium cepa' },
  { id: 'crop_mango', name: 'Mango', scientific: 'Mangifera indica' },
  { id: 'crop_banana', name: 'Banana', scientific: 'Musa acuminata' },
  { id: 'crop_apple', name: 'Apple', scientific: 'Malus domestica' },
];

const commodityFor = (cropId: string) => CROP_COMMODITY[cropId] ?? cropId;

function formatQtl(value: number | null | undefined): string {
  return value !== null && value !== undefined && value > 0
    ? `₹${value.toLocaleString('en-IN')}`
    : '—';
}

function freshnessTone(isCurrent: boolean): { bg: string; text: string; border: string } {
  return isCurrent
    ? { bg: '#ECFDF5', text: '#059669', border: '#A7F3D0' }
    : { bg: '#FEF3C7', text: '#D97706', border: '#FDE68A' };
}

interface MandiMarketAnalysisProps {
  onNavigate: (page: PageId) => void;
}

interface ObservedTrendPoint {
  date: string;
  min_price: number;
  modal_price: number;
  max_price: number;
  record_count: number;
}

export const MandiMarketAnalysisPage: React.FC<MandiMarketAnalysisProps> = ({ onNavigate }) => {
  // Filters
  const [cropsList, setCropsList] = useState<CropSummary[]>([]);
  const [selectedCrop, setSelectedCrop] = useState('crop_tomato');
  const [selectedState, setSelectedState] = useState('Karnataka');
  const [selectedDistrict, setSelectedDistrict] = useState('');
  const [selectedMarket, setSelectedMarket] = useState('');
  const [showCommodityDropdown, setShowCommodityDropdown] = useState(false);

  // Filtered market data (drives the KPI cards and the price trajectory).
  const [marketStatus, setMarketStatus] = useState<MarketStatusResponse | null>(null);
  const [marketPrices, setMarketPrices] = useState<MarketPricesResponse | null>(null);
  const [kpi, setKpi] = useState<MarketKpiSummary | null>(null);
  const [locations, setLocations] = useState<{
    states: string[];
    districts: string[];
    markets: string[];
  }>({ states: [], districts: [], markets: [] });

  // Statewide data (never filtered by district/market, so every district stays visible).
  const [boardRows, setBoardRows] = useState<MarketPriceItem[]>([]);
  const [boardLoading, setBoardLoading] = useState(false);

  const [loadingMarket, setLoadingMarket] = useState(true);
  const [marketError, setMarketError] = useState<string | null>(null);
  const [trendWindow, setTrendWindow] = useState<7 | 30 | 90>(30);
  const [refreshNonce, setRefreshNonce] = useState(0);

  const commodity = commodityFor(selectedCrop);
  const cropOptions = cropsList.length
    ? cropsList.map((crop) => ({
        id: crop.crop_id,
        name: crop.common_name,
        scientific: crop.scientific_name,
      }))
    : FALLBACK_CROPS;
  const selectedCropLabel =
    cropOptions.find((crop) => crop.id === selectedCrop)?.name ?? commodity;

  useEffect(() => {
    let cancelled = false;
    getCrops()
      .then((response) => {
        if (!cancelled && response?.crops) setCropsList(response.crops);
      })
      .catch(() => {
        if (!cancelled) setCropsList([]);
      });
    getMarketStatus()
      .then((response) => {
        if (!cancelled) setMarketStatus(response);
      })
      .catch(() => {
        if (!cancelled) setMarketStatus(null);
      });
    return () => {
      cancelled = true;
    };
  }, [refreshNonce]);

  useEffect(() => {
    let cancelled = false;
    getMarketLocations(selectedState || undefined)
      .then((data) => {
        if (cancelled) return;
        setLocations(data);
        if (selectedDistrict && !data.districts.includes(selectedDistrict)) {
          setSelectedDistrict('');
        }
        if (selectedMarket && !data.markets.includes(selectedMarket)) {
          setSelectedMarket('');
        }
      })
      .catch(() => {
        if (!cancelled) setLocations({ states: [], districts: [], markets: [] });
      });
    return () => {
      cancelled = true;
    };
  }, [selectedState]);

  useEffect(() => {
    let cancelled = false;
    setLoadingMarket(true);
    setMarketError(null);
    Promise.all([
      getMarketPrices(
        commodity,
        {
          state: selectedState || undefined,
          district: selectedDistrict || undefined,
          market: selectedMarket || undefined,
        },
        1000,
      ),
      getMarketKpiSummary(
        selectedCrop,
        selectedState || undefined,
        selectedDistrict || undefined,
        selectedMarket || undefined,
      ).catch(() => null),
    ])
      .then(([prices, kpiResponse]) => {
        if (cancelled) return;
        setMarketPrices(prices);
        setKpi(kpiResponse);
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setMarketPrices(null);
        setKpi(null);
        setMarketError(error instanceof Error ? error.message : 'Market prices could not be loaded.');
      })
      .finally(() => {
        if (!cancelled) setLoadingMarket(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedCrop, selectedState, selectedDistrict, selectedMarket, refreshNonce]);

  useEffect(() => {
    if (!selectedState) {
      setBoardRows([]);
      setBoardLoading(false);
      return;
    }
    let cancelled = false;
    setBoardLoading(true);
    getMarketPrices(commodity, { state: selectedState }, 1000)
      .then((response) => {
        if (!cancelled) setBoardRows(response.data);
      })
      .catch(() => {
        if (!cancelled) setBoardRows([]);
      })
      .finally(() => {
        if (!cancelled) setBoardLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedCrop, selectedState, refreshNonce]);

  const realRows = marketPrices?.data ?? [];
  const latestRows = latestRowPerMarket(realRows);
  const latestDate = latestObservationDate(realRows);
  const latestDateRows = rowsOnLatestDate(realRows);
  const latestAgeDays = observationAgeDays(latestDate);
  const latestIsCurrent = latestAgeDays !== null && latestAgeDays <= 1;
  const latestDistrictCount = new Set(latestDateRows.map((row) => row.district)).size;
  const latestMarketCount = new Set(latestDateRows.map((row) => row.market)).size;

  // Primary desk: prefer the server-computed KPI, then fall back to the highest observed modal on
  // the newest date. Both are real observations; nothing is synthesised.
  const primaryRow = latestDate
    ? latestRows
        .filter((row) => normaliseObservationDate(row.arrival_date) === latestDate)
        .sort((a, b) => b.modal_price - a.modal_price)[0] ?? null
    : null;
  const comparableRows = primaryRow
    ? latestRows.filter(
        (row) =>
          normaliseObservationDate(row.arrival_date) ===
          normaliseObservationDate(primaryRow.arrival_date),
      )
    : [];
  const genuineMin = comparableRows.map((row) => row.min_price).filter((value) => value > 0);
  const genuineMax = comparableRows.map((row) => row.max_price).filter((value) => value > 0);
  const observedMin = genuineMin.length ? Math.min(...genuineMin) : null;
  const observedMax = genuineMax.length ? Math.max(...genuineMax) : null;
  const comparableModals = comparableRows.map((row) => row.modal_price).filter((value) => value > 0);
  const averageComparableModal = comparableModals.length
    ? Math.round(comparableModals.reduce((total, value) => total + value, 0) / comparableModals.length)
    : null;

  const kpiMarket = kpi?.primary.market ?? primaryRow?.market ?? null;
  const kpiModal = kpi?.primary.modal_price ?? primaryRow?.modal_price ?? null;
  const kpiDate = kpi?.observation_date ?? primaryRow?.arrival_date ?? null;
  const kpiSource = kpi?.primary.source_name ?? primaryRow?.source_name ?? null;
  const kpiMin = kpi?.band_min_price ?? observedMin;
  const kpiMax = kpi?.band_max_price ?? observedMax;
  const kpiCount = kpi?.comparable_market_count ?? comparableRows.length;

  // Statewide board uses only the newest observation date. Older quotes are never carried forward.
  const boardLatestDate = latestObservationDate(boardRows);
  const boardLatestRows = rowsOnLatestDate(boardRows);
  const boardLatestAgeDays = observationAgeDays(boardLatestDate);
  const boardIsCurrent = boardLatestAgeDays !== null && boardLatestAgeDays <= 1;
  const boardRange = modalPriceRangePerKg(boardLatestRows);
  const boardSummaries = summariseByDistrict(boardLatestRows);
  const boardSummaryMap = new Map(boardSummaries.map((summary) => [summary.district, summary]));
  const boardDistrictNames = locations.districts.length
    ? [...locations.districts].sort((a, b) => a.localeCompare(b))
    : boardSummaries.map((summary) => summary.district);
  const districtBoard = boardDistrictNames.map((district) => ({
    district,
    summary: boardSummaryMap.get(district) ?? null,
  }));
  const boardDistrictCount = new Set(boardLatestRows.map((row) => row.district)).size;
  const boardMarketCount = new Set(boardLatestRows.map((row) => row.market)).size;
  const boardQuoteCount = boardLatestRows.length;

  // Client-side trend from the filtered observations. This respects the state/district/market
  // filters (the windowed API endpoint is commodity-wide) and never fills a missing date.
  const observedTrend = useMemo<ObservedTrendPoint[]>(() => {
    const byDate = new Map<string, MarketPriceItem[]>();
    for (const row of realRows) {
      const date = normaliseObservationDate(row.arrival_date);
      if (!date) continue;
      const bucket = byDate.get(date);
      if (bucket) bucket.push(row);
      else byDate.set(date, [row]);
    }
    return Array.from(byDate.entries())
      .sort(([left], [right]) => left.localeCompare(right))
      .slice(-trendWindow)
      .map(([date, rows]) => {
        const modals = rows.map((row) => row.modal_price).filter((value) => value > 0);
        const mins = rows.map((row) => row.min_price).filter((value) => value > 0);
        const maxs = rows.map((row) => row.max_price).filter((value) => value > 0);
        return {
          date,
          modal_price: modals.length
            ? Math.round(modals.reduce((total, value) => total + value, 0) / modals.length)
            : 0,
          min_price: mins.length ? Math.min(...mins) : 0,
          max_price: maxs.length ? Math.max(...maxs) : 0,
          record_count: rows.length,
        };
      });
  }, [realRows, trendWindow]);

  const trendFirst = observedTrend[0]?.modal_price ?? null;
  const trendLast = observedTrend[observedTrend.length - 1]?.modal_price ?? null;
  const trendChangePercent =
    trendFirst && trendLast !== null
      ? ((trendLast - trendFirst) / trendFirst) * 100
      : null;

  const refresh = () => setRefreshNonce((value) => value + 1);

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <PageHeader
        title="Mandi Market Analysis"
        subtitle="Current and latest-available Agmarknet prices across districts. The filters inspect one market; the all-district board below always covers the whole selected state."
        eyebrow="Market Intelligence"
        icon={<Store className="h-6 w-6" />}
        actions={
          <>
            <ProvenanceBadge provenance="LIVE" size="xs" />
            <StatusBadge tone={latestIsCurrent ? 'success' : 'warning'} size="xs" dot>
              {latestIsCurrent ? 'Current' : 'Latest Available'}
            </StatusBadge>
          </>
        }
      />

      {/* Filters, provenance and freshness */}
      <SectionCard
        title="Filters & Data Freshness"
        subtitle="Select commodity, state, district and market to view prices"
        icon={<Sliders className="h-5 w-5" />}
        flushBody
      >
        <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between p-5">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[10.5px] font-extrabold uppercase tracking-wide text-emerald-700">
              <Store className="h-3.5 w-3.5" /> Official APMC observations
            </span>
          </div>
          <ProvenanceBadge provenance="LIVE" size="xs" />
        </div>

        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 xl:grid-cols-[1.2fr_1fr_1fr_1.2fr_auto] xl:items-end p-5 border-t border-slate-100">
          {/* Commodity */}
          <div className="relative">
            <span className="block text-[10px] font-semibold text-slate-500">Commodity</span>
            <button
              type="button"
              onClick={() => setShowCommodityDropdown((open) => !open)}
              className="mt-0.5 flex w-full items-center justify-between text-left text-xs font-semibold text-slate-900 rounded-lg border border-slate-200 bg-white px-3 py-2 focus:outline-none focus:ring-2 focus:ring-[#4338CA]"
              aria-haspopup="listbox"
              aria-expanded={showCommodityDropdown}
            >
              <span className="truncate">{selectedCropLabel}</span>
              <ChevronDown className="ml-1 h-3.5 w-3.5 shrink-0 text-slate-400" />
            </button>

            {showCommodityDropdown && (
              <div
                role="listbox"
                className="absolute left-0 top-full z-50 mt-1.5 max-h-64 w-60 overflow-y-auto rounded-lg border border-slate-200 bg-white py-1.5 shadow-lg"
              >
                <div className="border-b border-slate-100 px-3 py-1 text-[10px] font-bold text-slate-500">
                  Registered crops ({cropOptions.length})
                </div>
                {cropOptions.map((crop) => (
                  <button
                    key={crop.id}
                    type="button"
                    role="option"
                    aria-selected={selectedCrop === crop.id}
                    onClick={() => {
                      setSelectedCrop(crop.id);
                      setShowCommodityDropdown(false);
                    }}
                    className={cx(
                      'flex w-full items-center justify-between px-3 py-1.5 text-left text-xs transition-colors hover:bg-slate-50',
                      selectedCrop === crop.id
                        ? 'bg-indigo-50 font-semibold text-[#4338CA]'
                        : 'text-slate-700',
                    )}
                  >
                    <span>{crop.name}</span>
                    <span className="text-[10px] italic text-slate-400">
                      {crop.scientific.split(' ')[0]}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* State */}
          <div>
            <span className="block text-[10px] font-semibold text-slate-500">State</span>
            <select
              value={selectedState}
              onChange={(event) => {
                setSelectedState(event.target.value);
                setSelectedDistrict('');
                setSelectedMarket('');
              }}
              className="mt-0.5 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#4338CA]"
            >
              <option value="">All states</option>
              {selectedState && !locations.states.includes(selectedState) && (
                <option value={selectedState}>{selectedState}</option>
              )}
              {locations.states.map((state) => (
                <option key={state} value={state}>
                  {state}
                </option>
              ))}
            </select>
          </div>

          {/* District */}
          <div>
            <span className="block text-[10px] font-semibold text-slate-500">District</span>
            <select
              value={selectedDistrict}
              onChange={(event) => {
                setSelectedDistrict(event.target.value);
                setSelectedMarket('');
              }}
              className="mt-0.5 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#4338CA]"
            >
              <option value="">All districts</option>
              {selectedDistrict && !locations.districts.includes(selectedDistrict) && (
                <option value={selectedDistrict}>{selectedDistrict}</option>
              )}
              {locations.districts.map((district) => (
                <option key={district} value={district}>
                  {district}
                </option>
              ))}
            </select>
          </div>

          {/* Market */}
          <div>
            <span className="block text-[10px] font-semibold text-slate-500">APMC market</span>
            <select
              value={selectedMarket}
              onChange={(event) => setSelectedMarket(event.target.value)}
              className="mt-0.5 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#4338CA]"
            >
              <option value="">All markets</option>
              {selectedMarket && !locations.markets.includes(selectedMarket) && (
                <option value={selectedMarket}>{selectedMarket}</option>
              )}
              {locations.markets.map((market) => (
                <option key={market} value={market}>
                  {market}
                </option>
              ))}
            </select>
          </div>

          <Button size="sm" onClick={refresh} icon={<RefreshCw className={cx('h-3.5 w-3.5', loadingMarket && 'animate-spin')} />} className="h-10">
            Refresh
          </Button>
        </div>

        {/* Latest-observation notice */}
        <div className="p-5 border-t border-slate-100">
          <div className="flex flex-col gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
            <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
              <div className="flex items-start gap-2">
                <span
                  className={`mt-1 h-2 w-2 shrink-0 rounded-full ${latestIsCurrent ? 'bg-emerald-600' : 'bg-amber-600'}`}
                />
                <div>
                  <div className="font-semibold">
                    {latestDate
                      ? `Latest official observation: ${observationDateLabel(latestDate)} · ${latestDistrictCount} district${latestDistrictCount === 1 ? '' : 's'} · ${latestMarketCount} mandi${latestMarketCount === 1 ? '' : 's'}`
                      : 'No official observation for the selected crop and filter'}
                  </div>
                  <p className="text-[11px] leading-relaxed text-slate-500">
                    {marketStatus
                      ? `Agmarknet OGD feed · Resource ${marketStatus.resource_id.slice(0, 8)} · ${marketStatus.contributing_agency} · License: ${marketStatus.license}`
                      : 'Reported APMC observations from Agmarknet feeds (Ministry of Agriculture & Farmers Welfare).'}
                  </p>
                </div>
              </div>
            </div>
            <div className="flex shrink-0 flex-wrap items-center gap-1.5">
              {latestDate && (
                <span className="rounded-full px-2.5 py-1 text-[10.5px] font-semibold" style={freshnessTone(latestIsCurrent)}>
                  {latestIsCurrent
                    ? 'Current'
                    : latestAgeDays === null
                    ? 'Age unknown'
                    : `Latest available · ${latestAgeDays} day${latestAgeDays === 1 ? '' : 's'} old`}
                </span>
              )}
              <span className="font-mono text-[10.5px] text-slate-500">
                {marketStatus
                  ? `${marketStatus.total_local_records.toLocaleString('en-IN')} records ingested`
                  : 'Source status unavailable'}
              </span>
            </div>
          </div>
          {latestDate && !latestIsCurrent && (
            <Notice tone="warning" className="mt-3">
              These are the latest official prices available, not live spot auction rates. The feed has
              not refreshed for{' '}
              {latestAgeDays === null
                ? 'an unknown period'
                : `${latestAgeDays} day${latestAgeDays === 1 ? '' : 's'}`}.
            </Notice>
          )}
        </div>

        {marketError && (
          <Notice tone="warning" title="Error" className="mt-3">
            {marketError}
          </Notice>
        )}

        {marketStatus && marketStatus.total_local_records === 0 && (
          <Notice tone="warning" title="Official market records: ingestion pending (0 local records)" className="mt-3" action={
            <span className="shrink-0 rounded-lg border border-amber-200 bg-white/80 px-2 py-1 font-mono text-[10.5px] font-semibold text-amber-700">
              0 mock prices
            </span>
          }>
            Synthetic or mock prices are never generated. Ingestion requires an authenticated
            OGD India API session.
          </Notice>
        )}
      </SectionCard>

      {/* KPI cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Card className="flex flex-col justify-between" padded>
          <div className="mb-1 flex items-center justify-between">
            <span className="text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">
              Primary market desk
            </span>
            <div className="flex h-6 w-6 items-center justify-center rounded-full bg-indigo-50 text-indigo-700">
              <TrendingUp className="h-3.5 w-3.5" />
            </div>
          </div>
          <div className="my-1">
            <div className="flex items-baseline gap-1.5">
              <span className="text-3xl font-extrabold text-slate-900 tabular-nums">
                {kpiModal !== null ? `₹${kpiModal.toLocaleString('en-IN')}` : '—'}
              </span>
              <span className="text-xs text-slate-500">/ Qtl</span>
            </div>
            <span className="mt-0.5 block text-xs font-semibold text-emerald-700">
              {kpiMarket
                ? `${kpiMarket} · observed ${observationDateLabel(kpiDate)}`
                : 'No verified observation for this filter'}
            </span>
          </div>
          <div className="flex items-center justify-between border-t border-slate-100 pt-3 text-xs">
            <span className="text-slate-500">
              {kpiSource ? `Source: ${kpiSource}` : 'Official source not available'}
            </span>
            <span className="text-slate-500">
              {primaryRow ? 'Verified observation' : 'No verified observation'}
            </span>
          </div>
        </Card>

        <Card className="flex flex-col justify-between" padded>
          <div className="mb-1 flex items-center justify-between">
            <span className="text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">
              Day trading band
            </span>
            <CalendarDays className="h-4 w-4 text-slate-400" />
          </div>
          <div className="my-1">
            <div className="text-2xl font-extrabold text-slate-900 tabular-nums">
              {kpiMin !== null && kpiMax !== null
                ? `₹${kpiMin.toLocaleString('en-IN')} – ₹${kpiMax.toLocaleString('en-IN')}`
                : '—'}
            </div>
            <span className="mt-0.5 block text-xs text-slate-500">
              {comparableModals.length
                ? `Genuine min/max from ${kpiCount} same-date market observation${kpiCount === 1 ? '' : 's'}`
                : '0 price quotes recorded'}
            </span>
          </div>
          <div className="pt-2">
            <div className="relative h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div className="absolute inset-y-0 left-0 w-full bg-slate-200" />
            </div>
            <div className="mt-1 flex items-center justify-between font-mono text-[10px] text-slate-500">
              <span>{kpiMin !== null ? `Min ₹${kpiMin.toLocaleString('en-IN')}` : 'Min —'}</span>
              <span className="font-extrabold text-slate-900">
                {kpiModal !== null ? `Modal ₹${kpiModal.toLocaleString('en-IN')}` : 'Modal —'}
              </span>
              <span>{kpiMax !== null ? `Max ₹${kpiMax.toLocaleString('en-IN')}` : 'Max —'}</span>
            </div>
          </div>
        </Card>

        <Card className="flex flex-col justify-between bg-indigo-50 border-indigo-100" padded>
          <div className="mb-1 flex items-center justify-between">
            <span className="text-[10.5px] font-extrabold uppercase tracking-wider text-indigo-700">
              Highest observed modal (same date)
            </span>
            <div className="flex h-6 w-6 items-center justify-center rounded-full bg-indigo-600 text-[10px] font-bold text-white">
              ⚡
            </div>
          </div>
          <div className="my-1">
            <div className="text-lg font-extrabold text-slate-900">
              {kpi?.highest.market ?? 'No comparable observation'}
            </div>
            <span className="mt-0.5 block text-xs font-medium text-amber-700">
              {kpi
                ? `${formatQtl(kpi.highest.modal_price)} / Qtl · observed ${observationDateLabel(kpiDate)}`
                : 'No same-date observations available'}
            </span>
            <span className="mt-1 block text-[10px] text-slate-500">
              Compared with the primary desk on observation date {observationDateLabel(kpiDate)}.
            </span>
          </div>
          <div className="flex items-center justify-between border-t border-indigo-200 pt-3">
            <div>
              <span className="block text-[10px] text-slate-500">
                Observed modal difference (same date):
              </span>
              <span className="text-sm font-extrabold text-slate-900 tabular-nums">
                {kpi?.highest.difference_vs_primary !== undefined
                  ? `${kpi.highest.difference_vs_primary >= 0 ? '+' : ''}₹${kpi.highest.difference_vs_primary.toLocaleString('en-IN')} / Qtl`
                  : '—'}
              </span>
              <span className="mt-0.5 block max-w-[230px] text-[9.5px] text-amber-700">
                {kpi?.disclaimer ??
                  'Price difference only — transport, handling and commission are not included; actual return may differ.'}
              </span>
            </div>
            <Button variant="ghost" size="sm" onClick={() => onNavigate('decision-support')} icon={<ArrowRight className="h-4 w-4" />} aria-label="Open what to do guidance" />
          </div>
        </Card>
      </div>

      {/* All-district board */}
      <SectionCard
        title="All-District Mandi Price Board"
        subtitle={`Every district in ${selectedState || 'the selected state'}, using only the latest official observation date. District and market filters above do not hide districts from this board.`}
        icon={<MapPin className="h-5 w-5" />}
        actions={
          <>
            {boardLatestDate && (
              <StatusBadge tone={boardIsCurrent ? 'success' : 'warning'} size="xs" dot>
                {boardIsCurrent
                  ? 'Current'
                  : boardLatestAgeDays === null
                  ? 'Age unknown'
                  : `Latest available · ${boardLatestAgeDays} day${boardLatestAgeDays === 1 ? '' : 's'} old`}
              </StatusBadge>
            )}
            <StatusBadge tone="info" size="xs" dot>
              {boardDistrictCount} of {districtBoard.length} districts reporting
            </StatusBadge>
          </>
        }
      >
        {!selectedState ? (
          <EmptyState
            title="Choose a state for the district board"
            message="The all-district board compares districts within one state. Select Karnataka (or your state) above to load it."
            icon={<Store className="h-8 w-8 text-slate-300" />}
          />
        ) : (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-4">
              <Card className="p-3 text-center" padded>
                <span className="block text-[10.5px] text-slate-500">Latest official date</span>
                <span className="mt-0.5 block text-sm font-extrabold text-slate-900">
                  {observationDateLabel(boardLatestDate)}
                </span>
                <span className="mt-0.5 block text-[10px] text-slate-500">
                  {boardQuoteCount} official quote{boardQuoteCount === 1 ? '' : 's'} from{' '}
                  {boardMarketCount} mandi{boardMarketCount === 1 ? '' : 's'}
                </span>
              </Card>
              <Card className="p-3 text-center" padded>
                <span className="block text-[10.5px] text-slate-500">Statewide modal range</span>
                <span className="mt-0.5 block text-sm font-extrabold text-slate-900 tabular-nums">
                  {boardRange
                    ? `₹${boardRange.minPerKg.toFixed(2)} – ₹${boardRange.maxPerKg.toFixed(2)} / kg`
                    : 'Price unavailable'}
                </span>
                <span className="mt-0.5 block text-[10px] text-slate-500">
                  {boardRange
                    ? `₹${Math.round(boardRange.minPerKg * 100).toLocaleString('en-IN')} – ₹${Math.round(boardRange.maxPerKg * 100).toLocaleString('en-IN')} / quintal`
                    : 'No verified quote on the latest date'}
                </span>
              </Card>
              <Card className="p-3 text-center" padded>
                <span className="block text-[10.5px] text-slate-500">Districts reporting</span>
                <span className="mt-0.5 block text-sm font-extrabold text-slate-900 tabular-nums">
                  {boardDistrictCount} / {districtBoard.length}
                </span>
                <span className="mt-0.5 block text-[10px] text-slate-500">
                  Districts without a quote stay visible below
                </span>
              </Card>
            </div>

            <div className="max-h-[620px] overflow-auto rounded-lg border border-slate-200">
              <table className="w-full min-w-[860px] text-left text-xs">
                <thead className="sticky top-0 z-10 border-b border-slate-200 bg-slate-50 font-extrabold text-[10.5px] uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-4 py-2.5">DISTRICT</th>
                    <th className="px-4 py-2.5">REPORTING MARKETS</th>
                    <th className="px-4 py-2.5 text-right">MODAL RANGE ₹/QTL</th>
                    <th className="px-4 py-2.5 text-right">AVERAGE MODAL</th>
                    <th className="px-4 py-2.5 text-right">ARRIVALS</th>
                    <th className="px-4 py-2.5">LATEST QUOTE</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {boardLoading ? (
                    <tr>
                      <td colSpan={6} className="bg-slate-50 py-10 text-center text-xs text-slate-500">
                        Loading official district prices…
                      </td>
                    </tr>
                  ) : districtBoard.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="bg-slate-50 py-10 text-center">
                        <Store className="mx-auto h-7 w-7 text-slate-300" />
                        <div className="mt-1 text-sm font-semibold text-slate-700">
                          No verified {selectedCropLabel} records for {selectedState}
                        </div>
                        <p className="mx-auto mt-1 max-w-md text-[11px] leading-relaxed text-slate-500">
                          No official observation is available for this crop in the selected state.
                          Ingestion from the official source is required; no price is invented.
                        </p>
                      </td>
                    </tr>
                  ) : (
                    districtBoard.map(({ district, summary }) => (
                      <tr
                        key={district}
                        className={cx('hover:bg-slate-50/50', !summary && 'bg-slate-50/50')}
                      >
                        <td className="px-4 py-3 font-semibold">
                          <span className="flex items-center gap-1.5">
                            <MapPin className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                            {district}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          {summary ? (
                            <div>
                              <span className="block font-medium text-slate-700">
                                {summary.marketCount} mandi{summary.marketCount === 1 ? '' : 's'}
                              </span>
                              <span
                                className="block max-w-[240px] truncate text-[10px] text-slate-500"
                                title={summary.markets.join(', ')}
                              >
                                {summary.markets.slice(0, 3).join(', ')}
                                {summary.markets.length > 3
                                  ? ` +${summary.markets.length - 3} more`
                                  : ''}
                              </span>
                            </div>
                          ) : (
                            <span className="text-slate-400">—</span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-right">
                          {summary ? (
                            <div>
                              <span className="block font-extrabold text-slate-900 tabular-nums">
                                {summary.minModalPrice.toLocaleString('en-IN')} –{' '}
                                {summary.maxModalPrice.toLocaleString('en-IN')}
                              </span>
                              <span className="block text-[10px] text-slate-500">
                                ₹{(summary.minModalPrice / 100).toFixed(2)} – ₹
                                {(summary.maxModalPrice / 100).toFixed(2)} / kg
                              </span>
                            </div>
                          ) : (
                            <span className="text-slate-400">Price unavailable</span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-right font-extrabold tabular-nums">
                          {summary ? formatQtl(summary.averageModalPrice) : '—'}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-[11px] tabular-nums">
                          {summary
                            ? summary.arrivalsQtl > 0
                              ? `${summary.arrivalsQtl.toLocaleString('en-IN')} Qtl`
                              : 'Not reported'
                            : '—'}
                        </td>
                        <td className="px-4 py-3">
                          {summary ? (
                            <div>
                              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 text-emerald-700 px-2 py-0.5 text-[10px] font-bold">
                                <Clock className="h-3 w-3" /> Reported
                              </span>
                              <span className="mt-0.5 block text-[10px] text-slate-500">
                                {observationDateLabel(summary.observationDate)}
                              </span>
                            </div>
                          ) : (
                            <span className="inline-flex rounded-full bg-amber-50 text-amber-700 px-2 py-0.5 text-[10px] font-bold">
                              No current quote
                            </span>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            <Notice tone="info" className="mt-4">
              Prices are official Agmarknet observations in ₹ per quintal; ₹/kg values are a simple
              divide-by-100 conversion. The board does not carry an older price forward or interpolate a
              missing district. "No current quote" means no official record was reported for that
              district on the latest observation date.
            </Notice>
          </>
        )}
      </SectionCard>

      {/* Observed trajectory + source notes */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <SectionCard
          title="Observed Price Trajectory"
          subtitle="Average modal price across markets reporting on each date. Only actual observation dates are shown; missing days are not filled, so 'obs' counts dates, not days."
          icon={<TrendingUp className="h-5 w-5" />}
        >
          <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-1">
              {([7, 30, 90] as const).map((window) => (
                <button
                  key={window}
                  type="button"
                  onClick={() => setTrendWindow(window)}
                  className={cx(
                    'rounded-lg px-2.5 py-1.5 text-[11px] font-bold transition-all',
                    trendWindow === window
                      ? 'bg-[#4338CA] text-white shadow-xs'
                      : 'text-slate-600 hover:text-slate-900 hover:bg-white',
                  )}
                >
                  Last {window} obs
                </button>
              ))}
            </div>
          </div>

          {observedTrend.length >= 2 ? (
            <div className="overflow-x-auto rounded-lg border border-slate-200">
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="px-4 py-2 text-left font-extrabold uppercase tracking-wider text-[10.5px]">Observation date</th>
                    <th className="px-4 py-2 text-right font-extrabold uppercase tracking-wider text-[10.5px]">Min ₹/qtl</th>
                    <th className="px-4 py-2 text-right font-extrabold uppercase tracking-wider text-[10.5px]">Avg modal ₹/qtl</th>
                    <th className="px-4 py-2 text-right font-extrabold uppercase tracking-wider text-[10.5px]">Max ₹/qtl</th>
                    <th className="px-4 py-2 text-right font-extrabold uppercase tracking-wider text-[10.5px]">Quotes</th>
                  </tr>
                </thead>
                <tbody>
                  {observedTrend.map((point) => (
                    <tr key={point.date} className="border-t border-slate-100">
                      <td className="px-4 py-2">{observationDateLabel(point.date)}</td>
                      <td className="px-4 py-2 text-right tabular-nums">{point.min_price.toLocaleString('en-IN')}</td>
                      <td className="px-4 py-2 text-right font-extrabold tabular-nums">
                        {point.modal_price.toLocaleString('en-IN')}
                      </td>
                      <td className="px-4 py-2 text-right tabular-nums">{point.max_price.toLocaleString('en-IN')}</td>
                      <td className="px-4 py-2 text-right tabular-nums">{point.record_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState
              title="Insufficient observations for a trajectory"
              message="Fewer than two observation dates are available for this filter. Trend charts require actual historical observations — no synthetic values are plotted."
              icon={<TrendingUp className="h-8 w-8 text-slate-300" />}
            />
          )}

          <div className="grid grid-cols-2 gap-3 pt-1 sm:grid-cols-3">
            <Card className="p-3 text-center" padded>
              <span className="block text-[10.5px] text-slate-500">Change over window</span>
              <span
                className={cx(
                  'mt-0.5 block text-lg font-extrabold tabular-nums',
                  trendChangePercent === null
                    ? 'text-slate-900'
                    : trendChangePercent >= 0
                    ? 'text-emerald-700'
                    : 'text-amber-700',
                )}
              >
                {trendChangePercent === null
                  ? '—'
                  : `${trendChangePercent >= 0 ? '+' : ''}${trendChangePercent.toFixed(1)}%`}
              </span>
            </Card>
            <Card className="p-3 text-center" padded>
              <span className="block text-[10.5px] text-slate-500">Avg modal (same date)</span>
              <span className="mt-0.5 block text-lg font-extrabold text-slate-900 tabular-nums">
                {formatQtl(averageComparableModal)}
              </span>
            </Card>
            <Card className="p-3 text-center sm:col-span-2" padded>
              <span className="block text-[10.5px] text-slate-500">Reporting mandis</span>
              <span className="mt-0.5 block text-lg font-extrabold text-amber-700 tabular-nums">
                {latestMarketCount || '—'}
              </span>
            </Card>
          </div>
        </SectionCard>

        <div className="space-y-4">
          <SectionCard
            title="Coverage & Source"
            subtitle="Data provenance and licensing"
            icon={<FileText className="h-5 w-5" />}
          >
            <dl className="space-y-2 text-xs">
              <div className="flex items-start justify-between gap-3">
                <dt className="text-slate-500">Dataset</dt>
                <dd className="text-right font-semibold text-slate-900">Agmarknet (OGD India)</dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="text-slate-500">Contributing agency</dt>
                <dd className="text-right font-semibold text-slate-900">
                  {marketStatus?.contributing_agency ?? 'Ministry of Agriculture & Farmers Welfare'}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="text-slate-500">Latest observation</dt>
                <dd className="text-right font-semibold text-slate-900">
                  {observationDateLabel(boardLatestDate || latestDate)}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="text-slate-500">Records ingested</dt>
                <dd className="text-right font-semibold text-slate-900 tabular-nums">
                  {marketStatus
                    ? marketStatus.total_local_records.toLocaleString('en-IN')
                    : 'Unavailable'}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="text-slate-500">License</dt>
                <dd className="text-right font-semibold text-slate-900">
                  {marketStatus?.license ?? 'Unavailable'}
                </dd>
              </div>
            </dl>
            <Notice tone="info" className="mt-3">
              This page shows reported APMC prices only. It does not estimate transport cost, buyer
              demand, future prices or profit.
            </Notice>
            <div className="flex flex-wrap gap-2 mt-3">
              <Button variant="secondary" onClick={() => onNavigate('value-addition')}>
                Processing ideas
              </Button>
              <Button variant="outline" onClick={() => onNavigate('decision-support')}>
                What to do?
              </Button>
            </div>
          </SectionCard>

          <SectionCard
            title="How to read this page"
            subtitle="Guidance on interpreting the data"
            icon={<Info className="h-5 w-5" />}
          >
            <ul className="space-y-2 text-[11px] leading-relaxed text-slate-500">
              <li>
                <span className="font-semibold text-slate-700">Current</span> means the newest official
                date is today or yesterday. Otherwise the page labels the data "latest available".
              </li>
              <li>
                <span className="font-semibold text-slate-700">Modal price</span> is the most common
                reported price in ₹ per quintal. It is not a guaranteed price for your lot.
              </li>
              <li>
                <span className="font-semibold text-slate-700">Arrivals</span> are shown only when the
                official record reports them; otherwise the cell says "Not reported".
              </li>
            </ul>
          </SectionCard>
        </div>
      </div>

      <DisclaimerBanner />
    </div>
  );
};
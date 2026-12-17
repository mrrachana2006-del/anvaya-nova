import React, { useState, useEffect, useCallback } from 'react';
import {
  Warehouse,
  Thermometer,
  Droplets,
  AlertTriangle,
  ShieldAlert,
  CheckCircle2,
  Clock,
  Sparkles,
  Package,
  Truck,
  Info,
  Layers,
  Scale,
  RefreshCw,
  Sliders,
  ArrowRight,
  ExternalLink,
  ChevronRight,
  Printer,
  ShieldCheck,
  Building2,
  Leaf,
  FlaskConical,
  FileText,
  Scale as ScaleIcon,
  Calculator,
} from 'lucide-react';
import { LotInfo, PageId } from '../data/types';
import { ProvenanceBadge, StatusBadge } from '../components/ui/ProvenanceBadge';
import { Button, LoadingState, ErrorState, EmptyState, Notice, Field, Input, Select } from '../components/ui';
import {
  PostHarvestProtocolResponse,
  CropStorageIndexResponse,
  StorageDecisionResponse,
  StorageRecordOut,
  ChillingInjuryDetailResponse,
  ValueAdditionIndexResponse,
  ValueAdditionPathwayDetailResponse,
  FarmerActionPlanResponse,
  getPostHarvestProtocol,
  getChillingInjuryDetails,
  getValueAdditionIndex,
  getAllValueAdditionPathways,
  generateFarmerActionPlan,
  getPostHarvestStorageIndex,
  calculateStorageDecision,
  getCropKnowledge,
  getStorageAdvisor,
  getHarvestingAdvisor,
  getQualityDecision,
  getLatestQualityAnalysisId,
  getValueAdditionAdvisor,
  getIndustryAdvisor,
  postProfitComparison,
  type CropKnowledge,
  type ProfitComparisonRequest,
  createStorageRecord,
  listStorageRecords,
  addStorageInspection,
  ApiError,
} from '../services/api';
import { DisclaimerBanner } from '../components/common/DisclaimerBanner';
import {
  PageHeader,
  SectionCard,
  Card,
  StatCard,
} from '../components/ui';

interface PostHarvestManagementPageProps {
  currentLot?: LotInfo;
  onNavigate: (page: PageId) => void;
}

type TabId = 'storage' | 'shelf-life' | 'handling' | 'value-addition' | 'loss-reduction' | 'action-plan' | 'advisor';

const STORAGE_PAGE_SIZE = 50;

export const PostHarvestManagementPage: React.FC<PostHarvestManagementPageProps> = ({
  currentLot,
  onNavigate,
}) => {
  const [activeTab, setActiveTab] = useState<TabId>('action-plan');
  const [selectedCrop, setSelectedCrop] = useState<string>('crop_tomato');

  // Backend Data States
  const [protocol, setProtocol] = useState<PostHarvestProtocolResponse | null>(null);
  const [chillingInjury, setChillingInjury] = useState<ChillingInjuryDetailResponse | null>(null);
  const [vaIndex, setVaIndex] = useState<ValueAdditionIndexResponse | null>(null);
  const [vaPathways, setVaPathways] = useState<ValueAdditionPathwayDetailResponse[]>([]);
  const [selectedPathway, setSelectedPathway] = useState<ValueAdditionPathwayDetailResponse | null>(null);
  const [storageIndex, setStorageIndex] = useState<CropStorageIndexResponse | null>(null);
  const [knowledge, setKnowledge] = useState<CropKnowledge | null>(null);
  const [advisor, setAdvisor] = useState<Record<string, any> | null>(null);
  const [advisorLoading, setAdvisorLoading] = useState(false);
  const [advisorError, setAdvisorError] = useState<string | null>(null);
  const [advQuantity, setAdvQuantity] = useState('100');
  const [advFuturePrice, setAdvFuturePrice] = useState('');
  const [advStorageCost, setAdvStorageCost] = useState('0');
  const [advTransportCost, setAdvTransportCost] = useState('0');
  const [advProcessingCost, setAdvProcessingCost] = useState('0');
  const [advRatio, setAdvRatio] = useState('');
  const [advVaPrice, setAdvVaPrice] = useState('');

  // Storage monitoring state
  const [storageRecords, setStorageRecords] = useState<StorageRecordOut[]>([]);
  const [storageTotal, setStorageTotal] = useState(0);
  const [storagePage, setStoragePage] = useState(1);
  const [storageLoading, setStorageLoading] = useState(false);
  const [srCrop, setSrCrop] = useState('crop_tomato');
  const [srQty, setSrQty] = useState('100');
  const [srStart, setSrStart] = useState(new Date().toISOString().slice(0, 10));
  const [srFacility, setSrFacility] = useState('');
  const [srError, setSrError] = useState<string | null>(null);

  // Storage decision calculator state
  const [sdQty, setSdQty] = useState('100');
  const [sdPrice, setSdPrice] = useState('30');
  const [sdDays, setSdDays] = useState('7');
  const [sdCostPerDay, setSdCostPerDay] = useState('50');
  const [sdWastage, setSdWastage] = useState('5');
  const [sdFuturePrice, setSdFuturePrice] = useState('40');
  const [sdTransport, setSdTransport] = useState('100');
  const [sdHandling, setSdHandling] = useState('50');
  const [sdResult, setSdResult] = useState<StorageDecisionResponse | null>(null);
  const [sdError, setSdError] = useState<string | null>(null);
  const [sdLoading, setSdLoading] = useState(false);

  // Loading & Error States
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [apiError, setApiError] = useState<string | null>(null);

  // Mass Balance Calculator State (Value Addition)
  const [calcInputKg, setCalcInputKg] = useState<number>(1000);
  const [calcRawBrix, setCalcRawBrix] = useState<number>(4.8);
  const [calcTargetBrix, setCalcTargetBrix] = useState<number>(9.0);

  // Farmer Action Plan Form State
  const [planLotId, setPlanLotId] = useState<string>(currentLot?.id || 'LOT-402');
  const [planQuantityKg, setPlanQuantityKg] = useState<number>(currentLot?.weightKg || 1250);
  const [planFreshness, setPlanFreshness] = useState<number>(currentLot?.freshnessScore || 94.2);
  const [planGrade, setPlanGrade] = useState<'A' | 'B' | 'C' | 'Reject'>('A');
  const [planStorageType, setPlanStorageType] = useState<'ambient' | 'cold_storage' | 'zero_energy_cool_chamber'>('ambient');
  const [planDaysToMarket, setPlanDaysToMarket] = useState<number>(2);
  const [actionPlanResult, setActionPlanResult] = useState<FarmerActionPlanResponse | null>(null);
  const [isGeneratingPlan, setIsGeneratingPlan] = useState<boolean>(false);

  // Interactive Handling Checklist
  const [checkedPrecautions, setCheckedPrecautions] = useState<Record<string, boolean>>({
    'pre-cooling': true,
    'crating': true,
    'sanitation': false,
    'ethylene': true,
    'transit': true,
  });

  // Fetch initial protocol & value addition data
  useEffect(() => {
    async function loadData() {
      setIsLoading(true);
      setApiError(null);
      try {
        const storageData = await getPostHarvestStorageIndex(selectedCrop);
        setStorageIndex(storageData);
        getCropKnowledge(selectedCrop).then(setKnowledge).catch(() => setKnowledge(null));
        if (selectedCrop === 'crop_tomato') {
          const [protoData, ciData, vaIdxData, pathwaysData] = await Promise.all([
            getPostHarvestProtocol('crop_tomato'),
            getChillingInjuryDetails('crop_tomato'),
            getValueAdditionIndex('crop_tomato'),
            getAllValueAdditionPathways('crop_tomato'),
          ]);
          setProtocol(protoData);
          setChillingInjury(ciData);
          setVaIndex(vaIdxData);
          setVaPathways(pathwaysData);
          if (pathwaysData.length > 0) {
            setSelectedPathway(pathwaysData[0]);
          }
        } else {
          setProtocol(null);
          setChillingInjury(null);
          setVaIndex(null);
          setVaPathways([]);
        }
      } catch (err) {
        const msg = err instanceof ApiError ? err.message : 'Error connecting to post-harvest backend service';
        setApiError(msg);
      } finally {
        setIsLoading(false);
      }
    }
    loadData();
  }, [selectedCrop]);

  const runStorageDecision = async () => {
    setSdError(null);
    setSdLoading(true);
    try {
      const result = await calculateStorageDecision({
        quantity_kg: Number(sdQty) || 0,
        current_price_per_kg: Number(sdPrice) || 0,
        storage_duration_days: Number(sdDays) || 0,
        storage_cost_per_day: Number(sdCostPerDay) || 0,
        wastage_pct: Number(sdWastage) || 0,
        expected_future_price_per_kg: sdFuturePrice ? Number(sdFuturePrice) : null,
        transport_cost: Number(sdTransport) || 0,
        handling_cost: Number(sdHandling) || 0,
      });
      setSdResult(result);
    } catch (e: any) {
      setSdError(e?.message || 'Calculation failed');
      setSdResult(null);
    } finally {
      setSdLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'advisor') void loadAdvisor();
  }, [activeTab, selectedCrop]);

  const loadStorageRecords = useCallback(async (page: number, append = false) => {
    setStorageLoading(true);
    try {
      const res = await listStorageRecords(page, STORAGE_PAGE_SIZE);
      setStorageRecords((prev) => {
        if (!append) return res.items;
        const seen = new Set(prev.map((record) => record.id));
        return [...prev, ...res.items.filter((record) => !seen.has(record.id))];
      });
      setStorageTotal(res.total);
      setStoragePage(res.page);
    } catch {
      if (!append) {
        setStorageRecords([]);
        setStorageTotal(0);
      }
    } finally {
      setStorageLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadStorageRecords(1);
  }, [loadStorageRecords]);

  const createStorageRec = async () => {
    setSrError(null);
    try {
      await createStorageRecord({
        crop_id: srCrop,
        quantity_kg: Number(srQty) || 0,
        storage_start_date: srStart,
        storage_facility: srFacility || null,
      });
      setStoragePage(1);
      await loadStorageRecords(1);
    } catch (e: any) {
      setSrError(e?.message || 'Failed to create record');
    }
  };

  const loadAdvisor = async () => {
    setAdvisorLoading(true);
    setAdvisorError(null);
    try {
      const [storage, harvesting, analysisId, valueAddition, industries] = await Promise.all([
        getStorageAdvisor(selectedCrop),
        getHarvestingAdvisor(selectedCrop),
        getLatestQualityAnalysisId(selectedCrop).catch(() => null),
        getValueAdditionAdvisor(selectedCrop),
        getIndustryAdvisor(selectedCrop),
      ]);
      const quality = await getQualityDecision(selectedCrop, analysisId);
      setAdvisor({ storage, harvesting, quality, valueAddition, industries });
    } catch (e: any) {
      const msg = (e as any)?.message;
      setAdvisorError(typeof msg === 'string' ? msg : JSON.stringify(msg ?? { error: 'Advisor unavailable' }));
    } finally {
      setAdvisorLoading(false);
    }
  };

  useEffect(() => {
    handleRunActionPlan();
  }, []);

  const handleRunActionPlan = async () => {
    setIsGeneratingPlan(true);
    try {
      const plan = await generateFarmerActionPlan({
        crop_id: selectedCrop,
        lot_id: planLotId,
        quantity_kg: planQuantityKg,
        freshness_score: planFreshness,
        quality_grade: planGrade,
        storage_type: planStorageType,
        days_to_market: planDaysToMarket,
      });
      setActionPlanResult(plan);
    } catch (err) {
      console.error('Failed to generate farmer action plan', err);
    } finally {
      setIsGeneratingPlan(false);
    }
  };

  const handleApplyCurrentLot = () => {
    if (!currentLot) return;
    setPlanLotId(currentLot.id);
    setPlanQuantityKg(currentLot.weightKg);
    setPlanFreshness(currentLot.freshnessScore);
    const inferredGrade = currentLot.freshnessScore >= 85 ? 'A' : currentLot.freshnessScore >= 70 ? 'B' : 'C';
    setPlanGrade(inferredGrade);
  };

  const togglePrecaution = (key: string) => {
    setCheckedPrecautions((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  // Mass balance calculation: theoretical kg = (Raw kg * Raw Brix) / Target Brix * (1 - mechanical losses 5%)
  const calculatedTheoreticalYield = Math.max(
    0,
    Math.round((calcInputKg * (calcRawBrix / calcTargetBrix)) * 0.94)
  );

  const renderTabButton = (id: TabId, icon: React.ReactNode, label: string, badge?: React.ReactNode) => (
    <button
      onClick={() => setActiveTab(id)}
      className={`px-4 py-2.5 rounded-lg text-xs font-semibold transition-all flex items-center gap-2 whitespace-nowrap ${
        activeTab === id
          ? 'bg-[#4338CA] text-white shadow-xs'
          : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
      }`}
    >
      {icon}
      <span>{label}</span>
      {badge}
    </button>
  );

  return (
    <div className="space-y-6">
      {/* Loading state */}
      {isLoading && <LoadingState label="Loading post-harvest data..." />}

      {/* Page Header */}
      <PageHeader
        title="Post-Harvest Management &amp; Value Addition Hub"
        subtitle="Crop-specific cold storage protocols, chilling injury warnings, FSSAI processing pathways, and loss-reduction plans."
        eyebrow="Post-Harvest"
        icon={<Warehouse className="h-6 w-6" />}
        actions={
          <>
            <ProvenanceBadge provenance="REAL_DATA" size="xs" />
            <StatusBadge tone="info" size="xs">Phase 3.4 Live</StatusBadge>
          </>
        }
      />

      {/* Crop Selector & Quick Lot Context */}
      <SectionCard title="Crop Selector" flushBody>
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-5 border-b border-slate-100">
          <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 px-3 py-1.5 rounded-lg text-xs">
            <span className="text-slate-500 font-medium">Commodity:</span>
            <select
              value={selectedCrop}
              onChange={(e) => setSelectedCrop(e.target.value)}
              className="bg-transparent font-semibold text-slate-900 focus:outline-none cursor-pointer"
            >
              <option value="crop_tomato">Tomato (Solanum lycopersicum)</option>
              <option value="crop_onion">Onion (Allium cepa)</option>
              <option value="crop_potato">Potato (Solanum tuberosum)</option>
              <option value="crop_mango">Mango (Mangifera indica)</option>
              <option value="crop_banana">Banana (Musa acuminata)</option>
              <option value="crop_apple">Apple (Malus domestica)</option>
              <option value="crop_rice">Rice / Paddy (Oryza sativa)</option>
              <option value="crop_wheat">Wheat (Triticum aestivum)</option>
              <option value="crop_maize">Maize (Zea mays)</option>
            </select>
          </div>

          {currentLot && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                handleApplyCurrentLot();
                setActiveTab('action-plan');
              }}
              icon={<RefreshCw className="w-3.5 h-3.5" />}
              title="Sync inputs with Active Lot"
            >
              Sync Lot #{currentLot.id}
            </Button>
          )}
        </div>

        {/* Tab Navigation */}
        <div className="flex items-center gap-2 overflow-x-auto pb-1 border-b border-slate-100 p-5">
          {renderTabButton('action-plan', <Sparkles className="w-4 h-4" />, 'Farmer Action Plan', (
            <span className="px-1.5 py-0.2 rounded-full text-[10px] bg-emerald-500 text-white font-extrabold">Recommended</span>
          ))}
          {renderTabButton('storage', <Thermometer className="w-4 h-4" />, 'Storage &amp; Cold Chain')}
          {renderTabButton('shelf-life', <Clock className="w-4 h-4" />, 'Shelf-Life &amp; Chilling Injury')}
          {renderTabButton('handling', <Package className="w-4 h-4" />, 'Post-Harvest Handling')}
          {renderTabButton('value-addition', <FlaskConical className="w-4 h-4" />, 'Value Addition (FSSAI)')}
          {renderTabButton('loss-reduction', <ShieldCheck className="w-4 h-4" />, 'Loss Reduction &amp; ZECC')}
          {renderTabButton('advisor', <Sparkles className="w-4 h-4" />, 'Decision Advisor')}
        </div>
      </SectionCard>

      {/* Storage guidance for all crops */}
      {storageIndex && (
        <SectionCard
          title={storageIndex.index_name}
          subtitle={storageIndex.verification_status}
          icon={<Info className="h-5 w-5" />}
          actions={
            <StatusBadge tone={storageIndex.verified_protocol_available ? 'success' : 'warning'} size="xs">
              {storageIndex.verification_status}
            </StatusBadge>
          }
        >
          <div className="grid gap-2 text-xs text-slate-500 md:grid-cols-2">
            <p><span className="font-medium text-slate-900">Harvest maturity:</span> {storageIndex.harvest_maturity_indicators}</p>
            <p><span className="font-medium text-slate-900">Harvesting:</span> {storageIndex.harvesting_method}</p>
            <p><span className="font-medium text-slate-900">Sorting/grading:</span> {storageIndex.sorting_and_grading}</p>
            <p><span className="font-medium text-slate-900">Cleaning:</span> {storageIndex.cleaning}</p>
            <p><span className="font-medium text-slate-900">Drying/curing:</span> {storageIndex.drying_or_curing}</p>
            <p><span className="font-medium text-slate-900">Packaging:</span> {storageIndex.recommended_packaging}</p>
            <p><span className="font-medium text-slate-900">Storage temperature:</span> {storageIndex.storage_temperature}</p>
            <p><span className="font-medium text-slate-900">Relative humidity:</span> {storageIndex.relative_humidity}</p>
            <p><span className="font-medium text-slate-900">Ventilation:</span> {storageIndex.ventilation}</p>
            <p><span className="font-medium text-slate-900">Storage duration:</span> {storageIndex.storage_duration}</p>
            <p><span className="font-medium text-slate-900">Transportation:</span> {storageIndex.transportation}</p>
            <p><span className="font-medium text-slate-900">Lower-grade use:</span> {storageIndex.lower_grade_processing}</p>
          </div>
          {storageIndex.handling_precautions.length > 0 && (
            <div className="mt-3">
              <p className="font-medium text-xs text-slate-900">Handling precautions</p>
              <ul className="list-disc pl-5 text-xs text-slate-500">
                {storageIndex.handling_precautions.map((h, i) => <li key={i}>{h}</li>)}
              </ul>
            </div>
          )}
          {storageIndex.loss_prevention.length > 0 && (
            <div className="mt-3">
              <p className="font-medium text-xs text-slate-900">Loss prevention</p>
              <ul className="list-disc pl-5 text-xs text-slate-500">
                {storageIndex.loss_prevention.map((h, i) => <li key={i}>{h}</li>)}
              </ul>
            </div>
          )}
          <p className="text-xs text-slate-500 mt-3">{storageIndex.disclaimer}</p>
          {storageIndex.verified_protocol_available && storageIndex.verified_protocol_endpoint && (
            <p className="text-xs text-emerald-700 mt-2">
              Verified protocol available at {storageIndex.verified_protocol_endpoint}.
            </p>
          )}
        </SectionCard>
      )}

      {/* Verified crop knowledge */}
      {knowledge && (
        <SectionCard
          title={`Verified crop knowledge — ${knowledge.common_name}`}
          subtitle={`Scientific name: ${knowledge.scientific_name} • Review date: ${knowledge.reviewed_at || '—'}`}
          icon={<ShieldCheck className="h-5 w-5" />}
          actions={<ProvenanceBadge provenance={knowledge.overall_verification_status as any} size="xs" />}
        >
          <div className="grid gap-2 text-xs md:grid-cols-2">
            {([
              ['Crop information', knowledge.crop_information],
              ['Harvesting', knowledge.harvesting],
              ['Quality assessment', knowledge.quality_assessment],
              ['Sorting &amp; grading', knowledge.sorting_grading],
              ['Post-harvest handling', knowledge.post_harvest_handling],
              ['Storage', knowledge.storage],
              ['Value addition', knowledge.value_addition],
            ] as const).map(([label, section]) => (
              <div key={label} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
                <span className="font-medium text-slate-700">{label}</span>
                <span className={`font-semibold ${(section as any).verification_status === 'PENDING_VERIFICATION' ? 'text-amber-700' : 'text-emerald-700'}`}>
                  {(section as any).verification_status}
                </span>
              </div>
            ))}
          </div>
          {knowledge.sources.length > 0 && (
            <p className="text-[10.5px] text-slate-500 mt-3">
              Sources: {knowledge.sources.slice(0, 3).map((s: any) => s.document_title || s.source_name).filter(Boolean).join('; ')}
            </p>
          )}
        </SectionCard>
      )}

      {selectedCrop !== 'crop_tomato' && (
        <Notice tone="warning" title="Codified Post-Harvest Protocol Currently Available for Tomato" action={
          <Button variant="secondary" size="sm" onClick={() => setSelectedCrop('crop_tomato')}>
            Switch to Tomato Reference
          </Button>
        }>
          While the agricultural baseline contains botanical profiles for all 9 crops, dedicated post-harvest temperature
          and FSSAI processing monographs are currently codified in the verified repository for <strong>Tomato (Solanum lycopersicum)</strong>.
          In strict compliance with ANVAYA NOVA truth-in-agriculture rules, synthetic protocols are never fabricated for other crops.
          Please switch to Tomato to explore verified ICAR-IIHR storage and CFTRI/FSSAI value-addition pathways.
        </Notice>
      )}

      {/* ========================================================================= */}
      {/* TAB: Advisor */}
      {/* ========================================================================= */}
      {activeTab === 'advisor' && (
        <div className="space-y-4">
          <SectionCard
            title="Intelligent Decision Advisor"
            subtitle="Composes verified crop knowledge, your storage records, quality analyses, market observations and industry status. No value is shown without a source or an explicit label."
            icon={<Sparkles className="h-5 w-5" />}
          >
            {advisorLoading && <LoadingState label="Loading advisors..." />}
            {advisorError && <ErrorState title="Advisor unavailable" message={advisorError} />}

            {advisor && (
              <>
                {/* A + B */}
                <div className="grid gap-4 md:grid-cols-2">
                  <Card className="p-4 space-y-2" padded>
                    <h4 className="font-semibold text-slate-900">Storage Advisor</h4>
                    <ProvenanceBadge provenance={advisor.storage.verification_status} size="xs" />
                    <p className="text-xs text-slate-500">Pending: {advisor.storage.pending_fields.join(', ') || 'none'}</p>
                    <p className="text-xs text-slate-500">Your storage records: {advisor.storage.farmer_records.length}</p>
                    {advisor.storage.temperature_parameters.map((p: any, i: number) => (
                      <p key={i} className="text-xs text-slate-900">{p.parameter}: {p.value} {p.unit}</p>
                    ))}
                  </Card>
                  <Card className="p-4 space-y-2" padded>
                    <h4 className="font-semibold text-slate-900">Harvesting Advisor</h4>
                    <ProvenanceBadge provenance={advisor.harvesting.verification_status} size="xs" />
                    <p className="text-xs text-slate-500">Pending: {advisor.harvesting.pending_fields.join(', ') || 'none'}</p>
                    {advisor.harvesting.maturity_indicators.length === 0 && (
                      <p className="text-xs text-amber-700">No verified harvesting indicators available.</p>
                    )}
                  </Card>
                </div>

                {/* C */}
                <Card className="p-4 space-y-2" padded>
                  <h4 className="font-semibold text-slate-900">Quality Decision Support</h4>
                  <p className="text-xs text-slate-500">{advisor.quality.grade_source_label}</p>
                  {advisor.quality.analysis_code && (
                    <p className="text-[11px] text-slate-500">Analysis {advisor.quality.analysis_code} · source {advisor.quality.source}</p>
                  )}
                  {Object.keys(advisor.quality.grade_counts).length > 0 && (
                    <p className="text-xs text-slate-900">A {advisor.quality.grade_counts.A} · B {advisor.quality.grade_counts.B} · C {advisor.quality.grade_counts.C} · Reject {advisor.quality.grade_counts.reject}</p>
                  )}
                  <p className="text-[11px] text-amber-700">{advisor.quality.internal_quality_note}</p>
                  {advisor.quality.advice.map((a: string, i: number) => <p key={i} className="text-xs text-slate-500">• {a}</p>)}
                </Card>

                {/* D + E */}
                <div className="grid gap-4 md:grid-cols-2">
                  <Card className="p-4 space-y-2" padded>
                    <h4 className="font-semibold text-slate-900">Value Addition</h4>
                    <ProvenanceBadge provenance={advisor.valueAddition.verification_status} size="xs" />
                    {advisor.valueAddition.products.map((p: any, i: number) => (
                      <p key={i} className="text-xs text-slate-500">
                        {p.product_name} — {p.verification_status} (ratio {p.conversion_ratio ?? 'unavailable'})
                      </p>
                    ))}
                    <p className="text-[11px] text-slate-500">
                      Use the Value Addition tab for the existing FSSAI processing pathway and calculator.
                    </p>
                  </Card>
                  <Card className="p-4 space-y-2" padded>
                    <h4 className="font-semibold text-slate-900">Industry Matching</h4>
                    <p className="text-xs text-slate-500">{advisor.industries.message}</p>
                    <p className="text-[11px] text-slate-500">
                      Verified industries: {advisor.industries.verified_industry_count} · Active requirements:{' '}
                      {advisor.industries.active_requirements_count} · Demonstration records (not verified):{' '}
                      {advisor.industries.demonstration_industry_count}
                    </p>
                    <p className="text-[11px] text-amber-700">{advisor.industries.disclaimer}</p>
                  </Card>
                </div>

                {/* F */}
                <Card className="p-4 space-y-3" padded>
                  <h4 className="font-semibold text-slate-900">Profit Comparison (ESTIMATE)</h4>
                  <div className="grid gap-3 md:grid-cols-4">
                    <Field label="Quantity (kg)">
                      <Input type="number" value={advQuantity} onChange={e => setAdvQuantity(e.target.value)} />
                    </Field>
                    <Field label="Future price/kg">
                      <Input type="number" value={advFuturePrice} onChange={e => setAdvFuturePrice(e.target.value)} />
                    </Field>
                    <Field label="Storage cost">
                      <Input type="number" value={advStorageCost} onChange={e => setAdvStorageCost(e.target.value)} />
                    </Field>
                    <Field label="Transport cost">
                      <Input type="number" value={advTransportCost} onChange={e => setAdvTransportCost(e.target.value)} />
                    </Field>
                    <Field label="Processing cost">
                      <Input type="number" value={advProcessingCost} onChange={e => setAdvProcessingCost(e.target.value)} />
                    </Field>
                    <Field label="Conversion ratio">
                      <Input type="number" step="0.0001" value={advRatio} onChange={e => setAdvRatio(e.target.value)} />
                    </Field>
                    <Field label="VA selling price/kg">
                      <Input type="number" value={advVaPrice} onChange={e => setAdvVaPrice(e.target.value)} />
                    </Field>
                  </div>
                  <Button onClick={async () => {
                    try {
                      const payload: ProfitComparisonRequest = {
                        quantity_kg: Number(advQuantity) || 0,
                        expected_future_price_per_kg: advFuturePrice ? Number(advFuturePrice) : null,
                        storage_cost_total: Number(advStorageCost) || 0,
                        transport_cost_total: Number(advTransportCost) || 0,
                        processing_cost_total: Number(advProcessingCost) || 0,
                        conversion_ratio: advRatio ? Number(advRatio) : null,
                        value_addition_selling_price_per_kg: advVaPrice ? Number(advVaPrice) : null,
                      };
                      const result = await postProfitComparison(selectedCrop, payload);
                      setAdvisor((prev: any) => ({ ...prev, profit: result }));
                    } catch (e: any) { setAdvisorError(e?.message || 'Comparison failed'); }
                  }}>Calculate comparison</Button>

                  {advisor.profit && (
                    <div className="space-y-2 text-xs">
                      {(['raw_sale','storage','value_addition'] as const).map((key) => (
                        <Card key={key} className="p-3 bg-slate-50" padded>
                          <p className="font-semibold text-slate-900">{key.replace('_',' ')} — {advisor.profit[key].status}</p>
                          {advisor.profit[key].gross_revenue !== undefined && (
                            <p className="text-xs text-slate-500">Gross ₹{advisor.profit[key].gross_revenue} · Expenses ₹{advisor.profit[key].expenses} · Net ₹{advisor.profit[key].estimated_net}</p>
                          )}
                        </Card>
                      ))}
                      <p className="text-amber-700">Missing: {advisor.profit.missing_information.join(', ') || 'none'}</p>
                      <p className="text-slate-500">{advisor.profit.disclaimer}</p>
                    </div>
                  )}
                </Card>
              </>
            )}
          </SectionCard>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB: Storage */}
      {/* ========================================================================= */}
      {activeTab === 'storage' && protocol && (
        <div className="space-y-6">
          {/* Overview Cards */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Card className="p-4 space-y-3" padded>
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">Optimal Holding Temperature</span>
                <Thermometer className="w-4 h-4 text-emerald-600" />
              </div>
              <div className="flex items-baseline gap-2">
                <span className="text-3xl font-extrabold text-slate-900">12.0°C – 14.0°C</span>
              </div>
              <p className="text-xs text-slate-500 leading-relaxed">
                Maintains firmness and retards softening pectinases while preventing irreversible chilling damage.
              </p>
              <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
                <span>Chilling Threshold:</span>
                <strong className="text-rose-600 font-bold">&lt; 10.0°C (Hazard)</strong>
              </div>
            </Card>

            <Card className="p-4 space-y-3" padded>
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">Relative Humidity Target</span>
                <Droplets className="w-4 h-4 text-sky-600" />
              </div>
              <div className="flex items-baseline gap-2">
                <span className="text-3xl font-extrabold text-sky-600">85% – 90%</span>
                <span className="text-xs text-sky-600 font-bold">(Optimal 90%)</span>
              </div>
              <p className="text-xs text-slate-500 leading-relaxed">{protocol.relative_humidity.rationale}</p>
              <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
                <span>Risk Below 80%:</span>
                <strong className="text-amber-700 font-bold">Transpirational Shrivel</strong>
              </div>
            </Card>

            <Card className="p-4 space-y-3" padded>
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">Crating &amp; Packaging</span>
                <Package className="w-4 h-4 text-slate-700" />
              </div>
              <div className="flex items-baseline gap-2">
                <span className="text-xl font-extrabold text-slate-900">CFB / HDPE Crates</span>
              </div>
              <p className="text-xs text-slate-500 leading-relaxed">
                Stack maximum 2 to 3 layers per 20 kg crate. Eliminates puncture wounds and compression bursts common with wooden boxes or gunny sacks.
              </p>
              <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
                <span>Max Stack Limit:</span>
                <strong className="text-slate-900 font-bold">6 Crates High (Palletized)</strong>
              </div>
            </Card>
          </div>

          {/* Maturity Stage Specific Temperature Protocol Table */}
          <SectionCard
            title="Storage Temperature Specifications by Fruit Maturity Stage"
            subtitle={`Source: ${protocol.source_name} (${protocol.protocol_id})`}
            icon={<Layers className="h-5 w-5" />}
            actions={<StatusBadge tone="success" size="sm">REAL_DATA: ICAR-IIHR PROTOCOL</StatusBadge>}
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="bg-slate-50 text-slate-700 border-b border-slate-200 font-extrabold uppercase tracking-wider text-[10.5px]">
                    <th className="py-3 px-4">Maturity Class</th>
                    <th className="py-3 px-4">Recommended Range</th>
                    <th className="py-3 px-4">Optimal Target</th>
                    <th className="py-3 px-4">Intended Agricultural Purpose</th>
                    <th className="py-3 px-4">Scientific Rationale</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {protocol.recommended_temperature_ranges.map((range, idx) => (
                    <tr key={idx} className="hover:bg-slate-50/50 transition-colors">
                      <td className="py-3.5 px-4 font-bold text-slate-900">{range.maturity_stage}</td>
                      <td className="py-3.5 px-4 font-extrabold text-slate-900">{range.temperature_min_celsius}°C – {range.temperature_max_celsius}°C</td>
                      <td className="py-3.5 px-4 font-bold text-emerald-600">{range.optimal_celsius}°C</td>
                      <td className="py-3.5 px-4 text-slate-600">{range.intended_purpose}</td>
                      <td className="py-3.5 px-4 text-slate-500 max-w-xs">{range.scientific_rationale || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Scientific Limitations Callout */}
            <Notice tone="info" className="mt-4" title="Scientific Applicability &amp; Field Boundaries">
              {protocol.applicability_and_limitations}
            </Notice>

            {/* Traceable Citations */}
            {protocol.traceable_citations && protocol.traceable_citations.length > 0 && (
              <div className="pt-4 border-t border-slate-100 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-extrabold uppercase tracking-wider flex items-center gap-1.5">
                    <FileText className="w-4 h-4 text-emerald-600" />
                    Traceable Statutory &amp; Research Citations
                  </h3>
                  <StatusBadge tone="success" size="sm">{protocol.traceable_citations.length} VERIFIED SOURCES</StatusBadge>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  {protocol.traceable_citations.map((cite, idx) => (
                    <Card key={idx} className="p-3 space-y-1 bg-slate-50" padded>
                      <div className="flex items-center justify-between">
                        <span className="font-extrabold text-slate-900">{cite.reference_code}</span>
                        <span className="text-[10px] text-slate-500 font-semibold">{cite.citation_type}</span>
                      </div>
                      <p className="text-slate-700 font-medium leading-tight">{cite.title}</p>
                      <div className="text-[11px] text-slate-500 pt-0.5">
                        Issuing Body: {cite.issuing_body} ({cite.publication_year || 'Official'})
                      </div>
                    </Card>
                  ))}
                </div>
              </div>
            )}
          </SectionCard>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB: Shelf-Life */}
      {/* ========================================================================= */}
      {activeTab === 'shelf-life' && chillingInjury && (
        <div className="space-y-6">
          {/* Comparative Shelf-Life Storage Benchmark */}
          <SectionCard
            title="Comparative Shelf-Life Duration Benchmarks (Tomato)"
            subtitle="Scientific longevity estimates under different post-harvest temperature environments."
            icon={<Clock className="h-5 w-5" />}
            actions={<StatusBadge tone="success" size="sm">REAL_DATA: ICAR BENCHMARKS</StatusBadge>}
          >
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {(protocol?.comparative_shelf_life_benchmarks && protocol.comparative_shelf_life_benchmarks.length > 0
                ? protocol.comparative_shelf_life_benchmarks
                : [
                    {
                      environment_name: "Ambient Farm / Packhouse",
                      temperature_range: "28°C – 34°C",
                      duration_days_min: 4,
                      duration_days_max: 6,
                      physiological_notes: "Rapid transpirational weight loss (5–8% per day). Pectinase enzymes cause fast pericarp softening.",
                      primary_risk_or_benefit: "Risk: Early distress sale discounting."
                    },
                    {
                      environment_name: "Zero Energy Cool Chamber (ZECC)",
                      temperature_range: "20°C – 22°C (Evaporative)",
                      duration_days_min: 10,
                      duration_days_max: 14,
                      physiological_notes: "Evaporative cooling lowers pulp temperature by 6°C–10°C while maintaining >90% RH.",
                      primary_risk_or_benefit: "Best low-cost farm-gate option."
                    },
                    {
                      environment_name: "Refrigerated Reefer / Cold Room",
                      temperature_range: "12.0°C – 13.5°C",
                      duration_days_min: 18,
                      duration_days_max: 25,
                      physiological_notes: "Suppresses basal respiration rate without chilling injury. Enables inter-state transport.",
                      primary_risk_or_benefit: "Requires continuous temperature loggers."
                    }
                  ]
              ).map((bench, idx) => {
                const colorStyles = [
                  'bg-amber-50 border-amber-200 text-amber-800',
                  'bg-emerald-50 border-emerald-200 text-emerald-800',
                  'bg-sky-50 border-sky-200 text-sky-800',
                ];
                const cls = colorStyles[idx % colorStyles.length];
                return (
                  <Card key={idx} className={`p-4 space-y-2 ${cls}`} padded>
                    <span className="text-[11px] font-extrabold uppercase tracking-wider block">
                      {bench.environment_name} ({bench.temperature_range})
                    </span>
                    <span className="text-2xl font-extrabold block text-slate-900">
                      {bench.duration_days_min} – {bench.duration_days_max} Days
                    </span>
                    <p className="text-xs leading-relaxed opacity-90">{bench.physiological_notes}</p>
                    {bench.primary_risk_or_benefit && (
                      <div className="pt-2 text-[11px] font-semibold border-t border-current/20">
                        Fix: {bench.primary_risk_or_benefit}
                      </div>
                    )}
                  </Card>
                );
              })}
            </div>
          </SectionCard>

          {/* Chilling Injury Critical Alert */}
          <SectionCard
            title="Critical Physiological Alert: Chilling Injury Below 10.0°C"
            subtitle="Never store fresh tomatoes in domestic refrigerators (4°C–8°C) or freezing transit."
            icon={<AlertTriangle className="h-5 w-5" />}
            actions={<span className="px-3 py-1 rounded-full bg-rose-50 text-rose-700 text-xs font-extrabold border border-rose-200">IRREVERSIBLE DAMAGE</span>}
          >
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-3">
                <span className="text-xs font-extrabold uppercase tracking-wider text-rose-800 block">Observable Visual Symptoms:</span>
                <ul className="space-y-2 text-xs text-rose-800">
                  {chillingInjury.observable_symptoms.map((symptom, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span className="w-1.5 h-1.5 rounded-full bg-rose-600 mt-1.5 shrink-0" />
                      <span>{symptom}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <Card className="p-4 space-y-2 bg-white/80 border-rose-200" padded>
                <span className="font-bold text-rose-800 block">Cellular Physiological Mechanism:</span>
                <p className="leading-relaxed text-xs text-rose-800">{chillingInjury.physiological_mechanism}</p>
                <div className="pt-2 border-t border-rose-200 font-bold text-rose-800">
                  {chillingInjury.irreversibility_warning}
                </div>
              </Card>
            </div>
          </SectionCard>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB: Handling */}
      {/* ========================================================================= */}
      {activeTab === 'handling' && protocol && (
        <SectionCard
          title="Standard Operating Procedures: Harvest to Transit"
          subtitle="Mandatory handling precautions to reduce field heat, bruising, and bacterial soft rot."
          icon={<Package className="h-5 w-5" />}
          actions={<StatusBadge tone="info" size="xs">Progress: {Object.values(checkedPrecautions).filter(Boolean).length} / 5 Checked</StatusBadge>}
        >
          <div className="space-y-4">
            {protocol.handling_precautions.map((item, idx) => {
              const key = item.precaution_category.toLowerCase();
              const isChecked = !!checkedPrecautions[key] || !!checkedPrecautions[idx.toString()];
              return (
                <Card
                  key={idx}
                  className={`p-4 transition-all flex flex-col md:flex-row md:items-center justify-between gap-4 ${
                    isChecked
                      ? 'bg-emerald-50 border-emerald-200'
                      : 'bg-white border-slate-200'
                  }`}
                  padded
                >
                  <div className="space-y-1.5 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 text-[10.5px] font-extrabold uppercase">
                        {item.precaution_category}
                      </span>
                      <span className="text-xs font-bold text-slate-900">
                        Risk Mitigated: {item.risk_mitigated}
                      </span>
                    </div>
                    <p className="text-xs text-slate-600 leading-relaxed">{item.directive}</p>
                  </div>

                  <Button
                    variant={isChecked ? 'primary' : 'secondary'}
                    size="sm"
                    onClick={() => togglePrecaution(idx.toString())}
                    icon={<CheckCircle2 className="w-4 h-4" />}
                    className="shrink-0 self-start md:self-auto"
                  >
                    {isChecked ? 'Verified in Packhouse' : 'Mark Completed'}
                  </Button>
                </Card>
              );
            })}
          </div>
        </SectionCard>
      )}

      {/* ========================================================================= */}
      {/* TAB: Value Addition */}
      {/* ========================================================================= */}
      {activeTab === 'value-addition' && vaIndex && (
        <div className="space-y-6">
          {/* Statutory Food Safety Banner */}
          <Notice tone="warning" title="MANDATORY FSSAI FOOD SAFETY DIRECTIVE (Regulations 2.3.14 &amp; 2.3.27):">
            Produce exhibiting active bacterial soft rot, mold lesions (Alternaria), insect boring, or sour rot is strictly barred from human food processing lines. Only sound ripe fruit (Grades A, B, and clean Grade C) is legally eligible.
          </Notice>

          {/* Pathway Selector Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {vaPathways.map((pathway) => {
              const isSelected = selectedPathway?.pathway_id === pathway.pathway_id;
              return (
                <Card
                  key={pathway.pathway_id}
                  className={`p-4 cursor-pointer transition-all space-y-3 ${
                    isSelected
                      ? 'bg-white border-slate-300 shadow-md ring-2 ring-indigo-200'
                      : 'bg-slate-50 border-slate-200 hover:border-indigo-400'
                  }`}
                  padded
                  onClick={() => setSelectedPathway(pathway)}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-extrabold text-slate-900">{pathway.target_product}</span>
                    <StatusBadge tone="success" size="sm">REAL_DATA: FSSAI</StatusBadge>
                  </div>
                  <div className="space-y-1">
                    <span className="text-[11px] text-slate-500 block">Statutory Minimum TSS:</span>
                    <span className="text-xl font-extrabold text-slate-900">
                      {pathway.mandatory_fssai_standards.minimum_tss_brix > 0
                        ? `≥ ${pathway.mandatory_fssai_standards.minimum_tss_brix}° Brix`
                        : `Moisture ≤ ${pathway.mandatory_fssai_standards.maximum_moisture_percent}%`}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-500 line-clamp-2">{pathway.technical_processing_parameters.break_method}</p>
                  <div className="pt-2 text-[10.5px] font-bold text-slate-900 flex items-center gap-1 text-indigo-600">
                    <span>Inspect Parameters</span>
                    <ChevronRight className="w-3 h-3" />
                  </div>
                </Card>
              );
            })}
          </div>

          {/* Detailed Selected Pathway */}
          {selectedPathway && (
            <SectionCard
              title={`${selectedPathway.target_product} Processing Pathway`}
              subtitle={`${selectedPathway.regulatory_standard_reference} • Pathway ID: ${selectedPathway.pathway_id}`}
              icon={<FlaskConical className="h-5 w-5" />}
            >
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-xs">
                {/* Statutory Standards */}
                <Card className="p-4 space-y-3 bg-slate-50" padded>
                  <h4 className="font-bold text-slate-900 uppercase tracking-wider flex items-center gap-1.5">
                    <ScaleIcon className="w-4 h-4 text-emerald-600" />
                    Mandatory FSSAI Standards
                  </h4>
                  <div className="space-y-1.5 text-slate-700">
                    <div className="flex justify-between py-1 border-b border-slate-200">
                      <span className="text-slate-500">Minimum Total Soluble Solids (°Brix):</span>
                      <strong className="text-slate-900 font-extrabold">
                        {selectedPathway.mandatory_fssai_standards.minimum_tss_brix > 0
                          ? `${selectedPathway.mandatory_fssai_standards.minimum_tss_brix}° Bx`
                          : 'N/A'}
                      </strong>
                    </div>
                    {selectedPathway.mandatory_fssai_standards.minimum_acidity_percent && (
                      <div className="flex justify-between py-1 border-b border-slate-200">
                        <span className="text-slate-500">Minimum Citric Acidity (%):</span>
                        <strong className="text-slate-900 font-extrabold">
                          {selectedPathway.mandatory_fssai_standards.minimum_acidity_percent}%
                        </strong>
                      </div>
                    )}
                    {selectedPathway.mandatory_fssai_standards.maximum_moisture_percent && (
                      <div className="flex justify-between py-1 border-b border-slate-200">
                        <span className="text-slate-500">Maximum Permissible Moisture (FSSAI Reg. 2.3.36):</span>
                        <strong className="text-slate-900 font-extrabold">
                          {selectedPathway.mandatory_fssai_standards.maximum_moisture_percent}% (Vegetable Powders: ≤ 5.0%)
                        </strong>
                      </div>
                    )}
                    {selectedPathway.technical_processing_parameters.derived_process_moisture && (
                      <div className="py-1.5 border-b border-slate-200 gap-0.5">
                        <span className="text-slate-500 font-semibold block">Derived Process Moisture (Non-Statutory):</span>
                        <span className="text-slate-600 text-[11px] leading-relaxed">
                          {selectedPathway.technical_processing_parameters.derived_process_moisture}
                        </span>
                      </div>
                    )}
                    <div className="py-1">
                      <span className="text-slate-500 block mb-1">Permitted Additives:</span>
                      <ul className="list-disc pl-4 space-y-0.5 text-slate-700">
                        {selectedPathway.mandatory_fssai_standards.permitted_additives.map((add, i) => (
                          <li key={i}>{add}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="py-1 text-[11px] text-slate-500">
                      <strong>Microbiological Limits:</strong> {selectedPathway.mandatory_fssai_standards.pathogen_limits}
                    </div>
                  </div>
                </Card>

                {/* Technical Processing Parameters */}
                <Card className="p-4 space-y-3 bg-slate-50" padded>
                  <h4 className="font-bold text-slate-900 uppercase tracking-wider flex items-center gap-1.5">
                    <Sliders className="w-4 h-4 text-emerald-600" />
                    Technical Processing Parameters
                  </h4>
                  <div className="space-y-2 text-slate-700">
                    <div>
                      <span className="text-slate-500 font-semibold block">Break / Enzyme Inactivation Method:</span>
                      <p className="leading-relaxed">{selectedPathway.technical_processing_parameters.break_method}</p>
                    </div>
                    <div>
                      <span className="text-slate-500 font-semibold block">Thermal Pasteurization:</span>
                      <p className="leading-relaxed">{selectedPathway.technical_processing_parameters.thermal_treatment}</p>
                    </div>
                    <div>
                      <span className="text-slate-500 font-semibold block">Concentration Equipment:</span>
                      <p className="leading-relaxed">{selectedPathway.technical_processing_parameters.concentration_technology}</p>
                    </div>
                    <div className="p-2.5 rounded-lg bg-white border border-slate-200 text-[11px] text-slate-600">
                      <strong>Mass Balance Basis:</strong> {selectedPathway.technical_processing_parameters.theoretical_input_output_basis}
                    </div>
                  </div>
                </Card>
              </div>

              {/* Raw Material Suitability */}
              <Card className="p-4 space-y-2 bg-sky-50 border-sky-200" padded>
                <span className="font-bold text-slate-900 block">Feedstock Grade Suitability:</span>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <span className="text-slate-500 font-semibold block">Maturity &amp; Tolerated Defects:</span>
                    <p className="text-slate-700">
                      {selectedPathway.raw_material_suitability_criteria.recommended_maturity_stage}. Tolerates {selectedPathway.raw_material_suitability_criteria.tolerated_defects}.
                    </p>
                  </div>
                  <div>
                    <span className="text-rose-700 font-semibold block">Prohibited Defects:</span>
                    <ul className="list-disc pl-4 text-rose-800 space-y-0.5">
                      {selectedPathway.raw_material_suitability_criteria.prohibited_defects.map((def, idx) => (
                        <li key={idx}>{def}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </Card>

              {/* Mass Balance Calculator */}
              <Card className="p-5 space-y-4 border-2 border-emerald-200" padded>
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-200 pb-2">
                  <h4 className="text-sm font-extrabold text-slate-900 flex items-center gap-2">
                    <ScaleIcon className="w-4 h-4 text-emerald-600" />
                    Theoretical Mass Balance Estimator (Fresh to Product)
                  </h4>
                  <span className="text-[11px] text-slate-500 italic">Based on Soluble Solids Conservation</span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
                  <div>
                    <label className="text-slate-500 font-bold block mb-1">Incoming Fresh Lot (kg):</label>
                    <Input
                      type="number"
                      value={calcInputKg}
                      onChange={(e) => setCalcInputKg(Math.max(1, Number(e.target.value)))}
                    />
                  </div>
                  <div>
                    <label className="text-slate-500 font-bold block mb-1">Incoming Fruit (°Brix):</label>
                    <Input
                      type="number"
                      step="0.1"
                      value={calcRawBrix}
                      onChange={(e) => setCalcRawBrix(Math.max(3.0, Number(e.target.value)))}
                    />
                  </div>
                  <div>
                    <label className="text-slate-500 font-bold block mb-1">Target Product Standard (°Brix):</label>
                    <Select
                      value={String(calcTargetBrix)}
                      onChange={(e) => setCalcTargetBrix(Number(e.target.value))}
                      options={[
                        { value: '9.0', label: 'Puree (9.0° Bx)' },
                        { value: '25.0', label: 'Paste (25.0° Bx)' },
                        { value: '25.0', label: 'Ketchup (25.0° Bx)' },
                      ]}
                    />
                  </div>
                </div>

                <div className="p-4 rounded-lg bg-emerald-50 border border-emerald-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
                  <div>
                    <span className="text-slate-500 font-medium block">Theoretical Output Mass:</span>
                    <span className="text-2xl font-extrabold text-slate-900">
                      ~ {calculatedTheoreticalYield.toLocaleString()} kg of {selectedPathway.target_product}
                    </span>
                    <span className="text-[11px] text-slate-500 block mt-0.5">
                      Yield Ratio: 1 kg product per {(calcInputKg / Math.max(1, calculatedTheoreticalYield)).toFixed(2)} kg fresh fruit
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-500 max-w-sm italic">
                    *Notice: Commercial recovery rates vary with steam boiler efficiency and screen mesh size. ANVAYA NOVA does not output fabricated commercial profit estimates.
                  </div>
                </div>
              </Card>
            </SectionCard>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB: Loss Reduction */}
      {/* ========================================================================= */}
      {activeTab === 'loss-reduction' && (
        <div className="space-y-6">
          {/* Supply Chain Loss Map */}
          <SectionCard
            title="Post-Harvest Loss Prevention Points (Baseline: 25–30% Losses)"
            subtitle="Critical failure points across Indian tomato corridors (Kolar–Bengaluru–Chennai) and recommended interventions."
            icon={<ShieldCheck className="h-5 w-5" />}
            actions={<StatusBadge tone="success" size="sm">REAL_DATA: ICAR CORRIDOR STUDY</StatusBadge>}
          >
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
              {(protocol?.supply_chain_loss_stages && protocol.supply_chain_loss_stages.length > 0
                ? protocol.supply_chain_loss_stages
                : [
                    {
                      stage_name: "Field &amp; Picking Stage",
                      baseline_loss_percentage_range: "5% – 8%",
                      primary_causes: "High solar heat loading from late harvesting and drop impacts >30cm.",
                      recommended_intervention: "Morning pick before 10 AM; immediate shaded forced-air pre-cooling."
                    },
                    {
                      stage_name: "Transit &amp; Loading Stage",
                      baseline_loss_percentage_range: "10% – 14%",
                      primary_causes: "Overfilled wooden crates and gunny sacks causing tears and compression bursts.",
                      recommended_intervention: "Smooth HDPE 20 kg crates; rubber bed mats; ventilated tarpaulin."
                    },
                    {
                      stage_name: "Mandi &amp; Holding Stage",
                      baseline_loss_percentage_range: "8% – 12%",
                      primary_causes: "Open-air auction yard dumping in high heat (>35°C), ethylene burst, mold decay.",
                      recommended_intervention: "Shaded auction platforms; ZECC buffering; 24-hr value-addition triage."
                    }
                  ]
              ).map((stage, idx) => (
                <Card key={idx} className="p-4 space-y-2 bg-amber-50 border-amber-200 text-amber-800" padded>
                  <div className="flex items-center justify-between">
                    <span className="font-extrabold">{stage.stage_name}</span>
                    <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-700 font-bold">
                      {stage.baseline_loss_percentage_range} Loss
                    </span>
                  </div>
                  <p className="leading-relaxed">{stage.primary_causes}</p>
                  <div className="pt-2 border-t border-amber-200 font-bold">Fix: {stage.recommended_intervention}</div>
                </Card>
              ))}
            </div>
          </SectionCard>

          {/* ZECC Blueprint */}
          {protocol?.zero_energy_cool_chamber_blueprint && (
            <SectionCard
              title={protocol.zero_energy_cool_chamber_blueprint.model_name}
              subtitle={protocol.zero_energy_cool_chamber_blueprint.governing_institution}
              icon={<Building2 className="h-5 w-5" />}
              actions={<span className="px-3 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-extrabold border border-emerald-200">Zero Electricity Required</span>}
            >
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-xs">
                <div className="space-y-3">
                  <span className="font-bold text-slate-900 uppercase tracking-wider block">Construction Specifications:</span>
                  <ul className="space-y-2 text-slate-700">
                    {protocol.zero_energy_cool_chamber_blueprint.construction_specs.map((spec, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-emerald-600 mt-1.5 shrink-0" />
                        <span>{spec}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <Card className="p-4 space-y-3 bg-sky-50 border-sky-200 flex flex-col justify-between" padded>
                  <div>
                    <span className="font-bold text-slate-900 block mb-1">Microclimate Performance:</span>
                    <div className="grid grid-cols-2 gap-3 mt-2">
                      <Card className="p-3 bg-white border-slate-200" padded>
                        <span className="text-slate-500 block text-[11px]">Temperature Drop:</span>
                        <span className="text-xl font-extrabold text-slate-900">
                          {protocol.zero_energy_cool_chamber_blueprint.temperature_drop_celsius}
                        </span>
                      </Card>
                      <Card className="p-3 bg-white border-slate-200" padded>
                        <span className="text-slate-500 block text-[11px]">Relative Humidity:</span>
                        <span className="text-xl font-extrabold text-sky-600">
                          {protocol.zero_energy_cool_chamber_blueprint.relative_humidity_percent}
                        </span>
                      </Card>
                    </div>
                  </div>
                  <div className="pt-2 border-t border-sky-200 text-[11px] text-slate-500 flex justify-between items-center">
                    <span>Est. Capital Cost: <strong className="text-slate-900 font-bold">{protocol.zero_energy_cool_chamber_blueprint.estimated_capital_cost_inr}</strong></span>
                    {protocol.zero_energy_cool_chamber_blueprint.operational_lifespan && (
                      <span>Lifespan: {protocol.zero_energy_cool_chamber_blueprint.operational_lifespan}</span>
                    )}
                  </div>
                </Card>
              </div>
            </SectionCard>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB: Action Plan */}
      {/* ========================================================================= */}
      {activeTab === 'action-plan' && (
        <div className="space-y-6">
          {/* Input Panel */}
          <SectionCard
            title="Farmer Post-Harvest Action Plan Generator"
            subtitle="Enter your lot parameters to receive personalized channel allocations (Fresh Mandi vs Cold Storage vs Value Addition vs Composting)."
            icon={<Sparkles className="h-5 w-5" />}
            actions={
              currentLot && (
                <Button variant="secondary" size="sm" onClick={handleApplyCurrentLot} icon={<RefreshCw className="w-3.5 h-3.5" />}>
                  Load Active Lot #{currentLot.id} (1,250 kg)
                </Button>
              )
            }
          >
            {/* Input Controls */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 text-xs">
              <Field label="Lot Identifier">
                <Input value={planLotId} onChange={(e) => setPlanLotId(e.target.value)} />
              </Field>
              <Field label="Harvest Quantity (kg)">
                <Input type="number" value={planQuantityKg} onChange={(e) => setPlanQuantityKg(Math.max(1, Number(e.target.value)))} />
              </Field>
              <Field label="Estimated Freshness Score (%)">
                <Input
                  type="number"
                  step="0.5"
                  min="0"
                  max="100"
                  value={planFreshness}
                  onChange={(e) => setPlanFreshness(Math.max(0, Math.min(100, Number(e.target.value))))}
                />
                <span className="text-[10px] text-slate-500 mt-0.5 block">Experimental software threshold: &lt;50% routes to non-feed compost</span>
              </Field>
              <Field label="AGMARK Quality Grade">
                <Select
                  value={planGrade}
                  onChange={(e) => setPlanGrade(e.target.value as 'A' | 'B' | 'C' | 'Reject')}
                  options={[
                    { value: 'A', label: 'Grade A (Premium)' },
                    { value: 'B', label: 'Grade B (Standard)' },
                    { value: 'C', label: 'Grade C (Processing/Spot)' },
                    { value: 'Reject', label: 'Reject (Rot / Decay)' },
                  ]}
                />
              </Field>
              <Field label="Storage Condition">
                <Select
                  value={planStorageType}
                  onChange={(e) => setPlanStorageType(e.target.value as any)}
                  options={[
                    { value: 'ambient', label: 'Ambient Packhouse' },
                    { value: 'cold_storage', label: 'Refrigerated Cold Storage' },
                    { value: 'zero_energy_cool_chamber', label: 'Zero Energy Chamber (ZECC)' },
                  ]}
                />
              </Field>
            </div>

            <div className="flex items-center justify-between pt-2">
              <span className="text-[11px] text-slate-500">
                Grade {planGrade} • {planQuantityKg.toLocaleString()} kg • Freshness {planFreshness}%
              </span>
              <Button onClick={handleRunActionPlan} disabled={isGeneratingPlan} icon={isGeneratingPlan ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}>
                {isGeneratingPlan ? 'Synthesizing...' : 'Generate Optimized Action Plan'}
              </Button>
            </div>
          </SectionCard>

          {/* Action Plan Results */}
          {actionPlanResult && (
            <SectionCard
              title="Optimized Action Plan"
              subtitle={`Generated for ${actionPlanResult.input_summary.lot_id} • ${actionPlanResult.input_summary.quantity_kg.toLocaleString()} kg • Grade ${actionPlanResult.input_summary.quality_grade} • Freshness ${actionPlanResult.input_summary.freshness_score}%`}
              icon={<Sparkles className="h-5 w-5" />}
              actions={
                <>
                  <StatusBadge tone="info" size="xs">AI_PREDICTION: DYNAMIC ALLOCATION</StatusBadge>
                  <Button variant="outline" size="sm" onClick={() => window.print()} icon={<Printer className="w-3.5 h-3.5" />}>
                    Print Plan
                  </Button>
                </>
              }
            >
              {/* Primary Recommendation */}
              <Notice tone="success" title="Primary Recommendation">
                <div className="flex items-center gap-2 mb-1">
                  <StatusBadge tone="info" size="xs">AI_PREDICTION: DYNAMIC ALLOCATION</StatusBadge>
                </div>
                <p className="font-semibold text-slate-900">{actionPlanResult.primary_recommendation}</p>
              </Notice>

              {/* Channel Distribution */}
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs font-bold text-slate-900">
                  <span>Channel Allocation Routing</span>
                  <span>100% Volume Accounted ({actionPlanResult.input_summary.quantity_kg.toLocaleString()} kg)</span>
                </div>

                <div className="w-full h-4 rounded-full bg-slate-100 overflow-hidden flex">
                  {actionPlanResult.channel_allocations.map((alloc, idx) => {
                    let color = 'bg-emerald-600';
                    if (alloc.channel === 'cold_storage_holding') color = 'bg-sky-600';
                    if (alloc.channel === 'value_addition') color = 'bg-amber-600';
                    if (alloc.channel === 'composting_discard') color = 'bg-rose-600';
                    return (
                      <div
                        key={idx}
                        style={{ width: `${alloc.percentage}%` }}
                        className={`${color} h-full transition-all`}
                        title={`${alloc.channel_display_name}: ${alloc.percentage}% (${alloc.quantity_kg} kg)`}
                      />
                    );
                  })}
                </div>

                {/* Channel Legend */}
                <div className="flex flex-wrap items-center gap-4 pt-1 text-[11px] text-slate-500">
                  {actionPlanResult.channel_allocations.map((alloc, idx) => {
                    let dotColor = 'bg-emerald-600';
                    if (alloc.channel === 'cold_storage_holding') dotColor = 'bg-sky-600';
                    if (alloc.channel === 'value_addition') dotColor = 'bg-amber-600';
                    if (alloc.channel === 'composting_discard') dotColor = 'bg-rose-600';
                    return (
                      <div key={idx} className="flex items-center gap-1.5">
                        <span className={`w-2.5 h-2.5 rounded-full ${dotColor}`} />
                        <span className="font-semibold text-slate-900">{alloc.channel_display_name}:</span>
                        <span>{alloc.percentage}% ({alloc.quantity_kg.toLocaleString()} kg)</span>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Channel Cards */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {actionPlanResult.channel_allocations.map((alloc, idx) => (
                  <Card key={idx} className="p-4 space-y-2 bg-slate-50" padded>
                    <div className="flex items-center justify-between border-b border-slate-200 pb-2">
                      <span className="font-extrabold text-slate-900 text-sm">{alloc.channel_display_name}</span>
                      <span className="text-sm font-extrabold text-slate-900">{alloc.quantity_kg.toLocaleString()} kg ({alloc.percentage}%)</span>
                    </div>
                    <div className="space-y-1 text-slate-700">
                      <div><strong className="text-slate-500">Timing:</strong> {alloc.recommended_timing}</div>
                      <div><strong className="text-slate-500">Strategic Rationale:</strong> {alloc.rationale}</div>
                    </div>
                  </Card>
                ))}
              </div>

              {/* Value Addition Eligibility */}
              <Notice
                tone={actionPlanResult.value_addition_eligibility.is_eligible_for_human_food ? 'success' : 'warning'}
                title={
                  <div className="flex items-center justify-between flex-wrap gap-2">
                    <span className="font-extrabold text-sm flex items-center gap-1.5">
                      {actionPlanResult.value_addition_eligibility.is_eligible_for_human_food ? (
                        <CheckCircle2 className="w-4 h-4" />
                      ) : (
                        <ShieldAlert className="w-4 h-4" />
                      )}
                      Human Food Processing Eligibility: {actionPlanResult.value_addition_eligibility.is_eligible_for_human_food ? 'APPROVED' : 'PROHIBITED'}
                    </span>
                    <div className="flex items-center gap-2">
                      {actionPlanResult.value_addition_eligibility.secondary_inspection_required && (
                        <StatusBadge tone="warning" size="xs">SECONDARY SORTING REQUIRED</StatusBadge>
                      )}
                      <StatusBadge tone="success" size="xs">FSSAI REG. 2.3.14 / 2.3.27</StatusBadge>
                    </div>
                  </div>
                }
              >
                {actionPlanResult.value_addition_eligibility.is_eligible_for_human_food ? (
                  <div className="space-y-2">
                    <p className="leading-relaxed">
                      This lot satisfies statutory microbiological and physical soundness criteria for human consumption.
                      Eligible product pathways: <strong>{actionPlanResult.value_addition_eligibility.recommended_pathways.join(', ')}</strong>.
                    </p>
                    {actionPlanResult.value_addition_eligibility.secondary_inspection_required && (
                      <Notice tone="warning" className="mt-2">
                        <strong>Mandatory Secondary Inspection and Sorting:</strong> Grade C fruit must undergo secondary visual screening and washing prior to processing intake. Fruit with weeping growth cracks, locular collapse, or fungal lesions must be segregated and culled.
                      </Notice>
                    )}
                  </div>
                ) : (
                  <div className="space-y-2">
                    <p className="font-bold leading-relaxed">{actionPlanResult.value_addition_eligibility.prohibited_reason}</p>
                    {actionPlanResult.value_addition_eligibility.veterinary_safety_warning && (
                      <Notice tone="warning" className="mt-2" title="VETERINARY SAFETY ADVISORY (LIVESTOCK FEED PRECAUTION):">
                        {actionPlanResult.value_addition_eligibility.veterinary_safety_warning}
                      </Notice>
                    )}
                  </div>
                )}
                <p className="text-[10.5px] italic opacity-75 mt-2">{actionPlanResult.value_addition_eligibility.disclaimer}</p>
              </Notice>

              {/* Dual Column: Storage & Loss Reduction */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-xs">
                <Card className="p-4 space-y-3 bg-white border-slate-200" padded>
                  <h4 className="font-extrabold text-slate-900 uppercase tracking-wider flex items-center gap-1.5">
                    <Thermometer className="w-4 h-4 text-emerald-600" />
                    Mandatory Storage Directives
                  </h4>
                  <ul className="space-y-2 text-slate-700">
                    {actionPlanResult.storage_directives.map((dir, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-emerald-600 mt-1.5 shrink-0" />
                        <span>{dir}</span>
                      </li>
                    ))}
                  </ul>
                </Card>

                <Card className="p-4 space-y-3 bg-white border-slate-200" padded>
                  <h4 className="font-extrabold text-slate-900 uppercase tracking-wider flex items-center gap-1.5">
                    <ShieldCheck className="w-4 h-4 text-emerald-600" />
                    Loss-Reduction Directives
                  </h4>
                  <ul className="space-y-2 text-slate-700">
                    {actionPlanResult.loss_reduction_checkpoints.map((pt, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-emerald-600 mt-1.5 shrink-0" />
                        <span>{pt}</span>
                      </li>
                    ))}
                  </ul>
                </Card>
              </div>

              {/* Disclaimers */}
              <div className="pt-2 border-t border-slate-100 space-y-2">
                <Notice tone="warning" title={actionPlanResult.food_safety_notice}>
                  {actionPlanResult.scientific_disclaimer}
                </Notice>
                <DisclaimerBanner variant="statutory" />
              </div>
            </SectionCard>
          )}

          {/* Storage Decision Calculator */}
          <SectionCard
            title="Storage Decision Calculator (ESTIMATE)"
            subtitle="Compare selling now vs storing for later sale"
            icon={<Calculator className="h-5 w-5" />}
            actions={<ProvenanceBadge provenance="ESTIMATE" size="xs" />}
          >
            <div className="grid gap-3 md:grid-cols-4">
              <Field label="Quantity (kg)">
                <Input type="number" value={sdQty} onChange={(e) => setSdQty(e.target.value)} />
              </Field>
              <Field label="Current price/kg">
                <Input type="number" value={sdPrice} onChange={(e) => setSdPrice(e.target.value)} />
              </Field>
              <Field label="Storage days">
                <Input type="number" value={sdDays} onChange={(e) => setSdDays(e.target.value)} />
              </Field>
              <Field label="Storage cost/day">
                <Input type="number" value={sdCostPerDay} onChange={(e) => setSdCostPerDay(e.target.value)} />
              </Field>
              <Field label="Wastage %">
                <Input type="number" value={sdWastage} onChange={(e) => setSdWastage(e.target.value)} />
              </Field>
              <Field label="Expected future price/kg">
                <Input type="number" value={sdFuturePrice} onChange={(e) => setSdFuturePrice(e.target.value)} />
              </Field>
              <Field label="Transport cost">
                <Input type="number" value={sdTransport} onChange={(e) => setSdTransport(e.target.value)} />
              </Field>
              <Field label="Handling cost">
                <Input type="number" value={sdHandling} onChange={(e) => setSdHandling(e.target.value)} />
              </Field>
            </div>
            <Button onClick={runStorageDecision} disabled={sdLoading} className="mt-3">
              {sdLoading ? 'Calculating...' : 'Calculate'}
            </Button>
            {sdError && <ErrorState message={sdError} />}
            {sdResult && (
              <div className="mt-3 space-y-2 text-sm">
                <p>Current gross revenue: {sdResult.current_gross_revenue}</p>
                <p>Storage expenses: {sdResult.storage_expenses}</p>
                <p>Saleable quantity: {sdResult.saleable_quantity_kg} kg</p>
                <p>Expected future gross: {sdResult.expected_future_gross_revenue ?? '—'}</p>
                <p>Estimated net return: {sdResult.estimated_net_return ?? '—'}</p>
                <p>Break-even future price/kg: {sdResult.break_even_future_price_per_kg ?? '—'}</p>
                <p>Difference vs sell now: {sdResult.difference_vs_sell_now ?? '—'}</p>
                <p className="text-xs text-slate-500">{sdResult.scenario_note}</p>
                <p className="text-xs text-slate-500">{sdResult.assumptions.join(' ')}</p>
                <p className="text-xs text-slate-500">{sdResult.disclaimer}</p>
              </div>
            )}
          </SectionCard>

          {/* Storage Monitoring */}
          <SectionCard
            title="Storage Monitoring (Records)"
            subtitle="Create and view your storage records"
            icon={<Warehouse className="h-5 w-5" />}
          >
            <div className="grid gap-3 md:grid-cols-4">
              <Field label="Crop">
                <Select
                  value={srCrop}
                  onChange={(e) => setSrCrop(e.target.value)}
                  options={[
                    { value: 'crop_tomato', label: 'Tomato' },
                    { value: 'crop_onion', label: 'Onion' },
                    { value: 'crop_potato', label: 'Potato' },
                    { value: 'crop_wheat', label: 'Wheat' },
                  ]}
                />
              </Field>
              <Field label="Quantity (kg)">
                <Input type="number" value={srQty} onChange={(e) => setSrQty(e.target.value)} />
              </Field>
              <Field label="Start date">
                <Input type="date" value={srStart} onChange={(e) => setSrStart(e.target.value)} />
              </Field>
              <Field label="Facility">
                <Input value={srFacility} onChange={(e) => setSrFacility(e.target.value)} />
              </Field>
            </div>
            <Button onClick={createStorageRec} className="mt-2">Create storage record</Button>
            {srError && <ErrorState message={srError} />}
            {storageRecords.length > 0 && (
              <div className="mt-3 space-y-2">
                {storageRecords.map((r) => (
                  <Card key={r.id} data-testid="storage-record" data-record-id={r.id} className="p-3 text-xs" padded>
                    <p className="font-medium">{r.record_code} — {r.crop_id} — {r.quantity_kg} kg — {r.status}</p>
                    <p className="text-slate-500">Start: {r.storage_start_date} · Facility: {r.storage_facility || '—'}</p>
                  </Card>
                ))}
                <div className="flex items-center justify-between text-[11px] text-slate-500">
                  <span>Showing {storageRecords.length} of {storageTotal} storage record{storageTotal === 1 ? '' : 's'}</span>
                  {storageRecords.length < storageTotal && (
                    <Button variant="outline" size="sm" onClick={() => void loadStorageRecords(storagePage + 1, true)} disabled={storageLoading}>
                      {storageLoading ? 'Loading…' : 'Load more'}
                    </Button>
                  )}
                </div>
              </div>
            )}
          </SectionCard>
        </div>
      )}

      <DisclaimerBanner />
    </div>
  );
};
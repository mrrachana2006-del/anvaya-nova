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
} from 'lucide-react';
import { LotInfo, PageId } from '../data/types';
import { ProvenanceInfo } from '../components/common/ProvenanceInfo';
import { Button, LoadingState, ErrorState } from '../components/ui';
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
import { Badge } from '../components/common/Badge';
import { DisclaimerBanner } from '../components/common/DisclaimerBanner';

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
        // Offset pages can overlap if a record was created after the previous
        // page was loaded. Never render the same storage record twice.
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

  // Load the first page of storage records.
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
      // Re-read page 1 so the server remains the authority for both the row
      // list and the total after the insert.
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

  // Generate initial action plan based on current lot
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

  return (
    <div className="space-y-6">
      {/* Top Breadcrumb & Page Header */}
      <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-[#EEF5F0] pb-5 mb-5">
          <div className="flex items-center gap-3.5">
            <div className="w-12 h-12 rounded-xl bg-[#E6F5ED] text-[#0D472B] flex items-center justify-center shrink-0 border border-[#CEE5D8]">
              <Warehouse className="w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center gap-2 mb-1 flex-wrap">
                <h1 className="text-xl font-extrabold text-[#0B3D23] tracking-tight">
                  Post-Harvest Management & Value Addition Hub
                </h1>
                <Badge variant="green" size="sm">REAL_DATA: ICAR-IIHR & FSSAI</Badge>
                <span className="px-2.5 py-0.5 rounded-full bg-[#E5F7EC] text-[#0C6D37] text-xs font-bold border border-[#C5EBD2]">
                  Phase 3.4 Live
                </span>
              </div>
              <p className="text-xs text-[#527663]">
                Crop-specific cold storage protocols, chilling injury warnings, FSSAI processing pathways, and loss-reduction plans.
              </p>
            </div>
          </div>

          {/* Crop Selector & Quick Lot Context */}
          <div className="flex items-center gap-3 self-start md:self-auto flex-wrap">
            <div className="flex items-center gap-2 bg-[#F8FCFA] border border-[#CFE4D7] px-3 py-1.5 rounded-xl text-xs">
              <span className="text-[#557866] font-medium">Commodity:</span>
              <select
                value={selectedCrop}
                onChange={(e) => setSelectedCrop(e.target.value)}
                className="bg-transparent font-bold text-[#0D472B] focus:outline-hidden cursor-pointer"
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
              <button
                onClick={() => {
                  handleApplyCurrentLot();
                  setActiveTab('action-plan');
                }}
                className="px-3.5 py-1.5 bg-[#E6F5ED] hover:bg-[#D5EFE0] text-[#0D472B] border border-[#BCE3CC] text-xs font-bold rounded-xl transition-all flex items-center gap-1.5"
                title="Sync inputs with Active Lot #402"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Sync Lot #{currentLot.id}</span>
              </button>
            )}
          </div>
        </div>

        {/* Tab Navigation Navigation Bar */}
        <div className="flex items-center gap-2 overflow-x-auto pb-1 border-b border-[#EEF5F0]">
          <button
            onClick={() => setActiveTab('action-plan')}
            className={`px-4 py-2.5 rounded-xl text-xs font-bold transition-all flex items-center gap-2 whitespace-nowrap ${
              activeTab === 'action-plan'
                ? 'bg-[#0D472B] text-white shadow-xs'
                : 'text-[#4A705B] hover:bg-[#F0F7F2] hover:text-[#0D472B]'
            }`}
          >
            <Sparkles className="w-4 h-4" />
            <span>Farmer Action Plan</span>
            <span className="px-1.5 py-0.2 rounded-full text-[10px] bg-[#10B981] text-white font-extrabold">
              Recommended
            </span>
          </button>

          <button
            onClick={() => setActiveTab('storage')}
            className={`px-4 py-2.5 rounded-xl text-xs font-bold transition-all flex items-center gap-2 whitespace-nowrap ${
              activeTab === 'storage'
                ? 'bg-[#0D472B] text-white shadow-xs'
                : 'text-[#4A705B] hover:bg-[#F0F7F2] hover:text-[#0D472B]'
            }`}
          >
            <Thermometer className="w-4 h-4" />
            <span>Storage & Cold Chain</span>
          </button>

          <button
            onClick={() => setActiveTab('shelf-life')}
            className={`px-4 py-2.5 rounded-xl text-xs font-bold transition-all flex items-center gap-2 whitespace-nowrap ${
              activeTab === 'shelf-life'
                ? 'bg-[#0D472B] text-white shadow-xs'
                : 'text-[#4A705B] hover:bg-[#F0F7F2] hover:text-[#0D472B]'
            }`}
          >
            <Clock className="w-4 h-4" />
            <span>Shelf-Life & Chilling Injury</span>
          </button>

          <button
            onClick={() => setActiveTab('handling')}
            className={`px-4 py-2.5 rounded-xl text-xs font-bold transition-all flex items-center gap-2 whitespace-nowrap ${
              activeTab === 'handling'
                ? 'bg-[#0D472B] text-white shadow-xs'
                : 'text-[#4A705B] hover:bg-[#F0F7F2] hover:text-[#0D472B]'
            }`}
          >
            <Package className="w-4 h-4" />
            <span>Post-Harvest Handling</span>
          </button>

          <button
            onClick={() => setActiveTab('value-addition')}
            className={`px-4 py-2.5 rounded-xl text-xs font-bold transition-all flex items-center gap-2 whitespace-nowrap ${
              activeTab === 'value-addition'
                ? 'bg-[#0D472B] text-white shadow-xs'
                : 'text-[#4A705B] hover:bg-[#F0F7F2] hover:text-[#0D472B]'
            }`}
          >
            <FlaskConical className="w-4 h-4" />
            <span>Value Addition (FSSAI)</span>
          </button>

          <button
            onClick={() => setActiveTab('loss-reduction')}
            className={`px-4 py-2.5 rounded-xl text-xs font-bold transition-all flex items-center gap-2 whitespace-nowrap ${
              activeTab === 'loss-reduction'
                ? 'bg-[#0D472B] text-white shadow-xs'
                : 'text-[#4A705B] hover:bg-[#F0F7F2] hover:text-[#0D472B]'
            }`}
          >
            <ShieldCheck className="w-4 h-4" />
            <span>Loss Reduction & ZECC</span>
          </button>

          <button
            onClick={() => setActiveTab('advisor')}
            className={`px-4 py-2.5 rounded-xl text-xs font-bold transition-all flex items-center gap-2 whitespace-nowrap ${
              activeTab === 'advisor'
                ? 'bg-[#0D472B] text-white shadow-xs'
                : 'text-[#4A705B] hover:bg-[#F0F7F2] hover:text-[#0D472B]'
            }`}
          >
            <Sparkles className="w-4 h-4" />
            <span>Decision Advisor</span>
          </button>
        </div>
      </div>

      {/* Storage guidance for all crops (qualitative for non-tomato) */}
      {storageIndex && (
        <div className="bg-white p-5 rounded-2xl border border-[#DDE8E1] space-y-3">
          <div className="flex items-center gap-2 font-bold text-sm text-[#0D472B]">
            <Info className="w-4 h-4" />
            <span>{storageIndex.index_name}</span>
            <Badge variant={storageIndex.verified_protocol_available ? 'green' : 'amber'} size="sm">
              {storageIndex.verification_status}
            </Badge>
          </div>
          <div className="grid gap-2 text-xs text-[#4F7360] md:grid-cols-2">
            <p><span className="font-medium text-[#0D472B]">Harvest maturity:</span> {storageIndex.harvest_maturity_indicators}</p>
            <p><span className="font-medium text-[#0D472B]">Harvesting:</span> {storageIndex.harvesting_method}</p>
            <p><span className="font-medium text-[#0D472B]">Sorting/grading:</span> {storageIndex.sorting_and_grading}</p>
            <p><span className="font-medium text-[#0D472B]">Cleaning:</span> {storageIndex.cleaning}</p>
            <p><span className="font-medium text-[#0D472B]">Drying/curing:</span> {storageIndex.drying_or_curing}</p>
            <p><span className="font-medium text-[#0D472B]">Packaging:</span> {storageIndex.recommended_packaging}</p>
            <p><span className="font-medium text-[#0D472B]">Storage temperature:</span> {storageIndex.storage_temperature}</p>
            <p><span className="font-medium text-[#0D472B]">Relative humidity:</span> {storageIndex.relative_humidity}</p>
            <p><span className="font-medium text-[#0D472B]">Ventilation:</span> {storageIndex.ventilation}</p>
            <p><span className="font-medium text-[#0D472B]">Storage duration:</span> {storageIndex.storage_duration}</p>
            <p><span className="font-medium text-[#0D472B]">Transportation:</span> {storageIndex.transportation}</p>
            <p><span className="font-medium text-[#0D472B]">Lower-grade use:</span> {storageIndex.lower_grade_processing}</p>
          </div>
          {storageIndex.handling_precautions.length > 0 && (
            <div>
              <p className="font-medium text-xs text-[#0D472B]">Handling precautions</p>
              <ul className="list-disc pl-5 text-xs text-[#4F7360]">
                {storageIndex.handling_precautions.map((h, i) => <li key={i}>{h}</li>)}
              </ul>
            </div>
          )}
          {storageIndex.loss_prevention.length > 0 && (
            <div>
              <p className="font-medium text-xs text-[#0D472B]">Loss prevention</p>
              <ul className="list-disc pl-5 text-xs text-[#4F7360]">
                {storageIndex.loss_prevention.map((h, i) => <li key={i}>{h}</li>)}
              </ul>
            </div>
          )}
          <p className="text-xs text-[#4F7360]">{storageIndex.disclaimer}</p>
          {storageIndex.verified_protocol_available && storageIndex.verified_protocol_endpoint && (
            <p className="text-xs text-[#0A572F]">
              Verified protocol available at {storageIndex.verified_protocol_endpoint}.
            </p>
          )}
        </div>
      )}

      {/* Verified crop knowledge (Phase 3) */}
      {knowledge && (
        <div className="bg-white p-5 rounded-2xl border border-[#DDE8E1] space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-sm text-[#0D472B]">
              Verified crop knowledge — {knowledge.common_name}
            </h3>
            <ProvenanceInfo
              detailed={false}
              metadata={{ verification_status: knowledge.overall_verification_status, source_name: 'Crop knowledge base' }}
            />
          </div>
          <p className="text-xs text-[#4F7360]">
            Scientific name: {knowledge.scientific_name} • Review date: {knowledge.reviewed_at || '—'}
          </p>
          <div className="grid gap-2 text-xs md:grid-cols-2">
            {([
              ['Crop information', knowledge.crop_information],
              ['Harvesting', knowledge.harvesting],
              ['Quality assessment', knowledge.quality_assessment],
              ['Sorting & grading', knowledge.sorting_grading],
              ['Post-harvest handling', knowledge.post_harvest_handling],
              ['Storage', knowledge.storage],
              ['Value addition', knowledge.value_addition],
            ] as const).map(([label, section]) => (
              <div key={label} className="flex items-center justify-between rounded-lg bg-[#F7FAF8] px-3 py-2">
                <span>{label}</span>
                <span className={`font-semibold ${(section as any).verification_status === 'PENDING_VERIFICATION' ? 'text-[#92400E]' : 'text-[#0A572F]'}`}>
                  {(section as any).verification_status}
                </span>
              </div>
            ))}
          </div>
          {knowledge.sources.length > 0 && (
            <p className="text-[10.5px] text-[#4F7360]">
              Sources: {knowledge.sources.slice(0, 3).map((s: any) => s.document_title || s.source_name).filter(Boolean).join('; ')}
            </p>
          )}
        </div>
      )}
      {selectedCrop !== 'crop_tomato' && (
        <div className="bg-[#FFFBEB] p-5 rounded-2xl border border-[#FDE68A] text-[#92400E] space-y-2">
          <div className="flex items-center gap-2 font-bold text-sm">
            <Info className="w-4 h-4 text-[#D97706]" />
            <span>Codified Post-Harvest Protocol Currently Available for Tomato</span>
            <Badge variant="amber" size="sm">UNAVAILABLE_DATA: IN RESEARCH QUEUE</Badge>
          </div>
          <p className="text-xs leading-relaxed text-[#78350F]">
            While the agricultural baseline contains botanical profiles for all 9 crops, dedicated post-harvest temperature
            and FSSAI processing monographs are currently codified in the verified repository for <strong>Tomato (Solanum lycopersicum)</strong>.
            In strict compliance with ANVAYA NOVA truth-in-agriculture rules, synthetic protocols are never fabricated for other crops.
            Please switch to Tomato to explore verified ICAR-IIHR storage and CFTRI/FSSAI value-addition pathways.
          </p>
          <button
            onClick={() => setSelectedCrop('crop_tomato')}
            className="mt-2 px-3 py-1.5 bg-[#D97706] text-white font-bold text-xs rounded-xl hover:bg-[#B45309] transition-all"
          >
            Switch to Tomato Reference
          </button>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 1: STORAGE MANAGEMENT & COLD CHAIN                                    */}
      {/* ========================================================================= */}
      {activeTab === 'advisor' && (
        <div className="space-y-4">
          <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft">
            <h3 className="font-extrabold text-base text-[#0C3B24]">Intelligent Decision Advisor</h3>
            <p className="text-xs text-[#537764] mt-1">
              Composes verified crop knowledge, your storage records, quality analyses, market
              observations and industry status. No value is shown without a source or an explicit label.
            </p>
          </div>

          {advisorLoading && <LoadingState label="Loading advisors..." />}
          {advisorError && <ErrorState title="Advisor unavailable" message={advisorError} />}

          {advisor && (
            <>
              {/* A + B */}
              <div className="grid gap-4 md:grid-cols-2">
                <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] space-y-2">
                  <h4 className="font-bold text-sm text-[#0D472B]">Storage Advisor</h4>
                  <ProvenanceInfo detailed={false} metadata={{ verification_status: advisor.storage.verification_status }} />
                  <p className="text-xs text-[#4F7360]">Pending: {advisor.storage.pending_fields.join(', ') || 'none'}</p>
                  <p className="text-xs text-[#4F7360]">Your storage records: {advisor.storage.farmer_records.length}</p>
                  {advisor.storage.temperature_parameters.map((p: any, i: number) => (
                    <p key={i} className="text-xs text-[#0D472B]">{p.parameter}: {p.value} {p.unit}</p>
                  ))}
                </div>
                <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] space-y-2">
                  <h4 className="font-bold text-sm text-[#0D472B]">Harvesting Advisor</h4>
                  <ProvenanceInfo detailed={false} metadata={{ verification_status: advisor.harvesting.verification_status }} />
                  <p className="text-xs text-[#4F7360]">Pending: {advisor.harvesting.pending_fields.join(', ') || 'none'}</p>
                  {advisor.harvesting.maturity_indicators.length === 0 && (
                    <p className="text-xs text-[#92400E]">No verified harvesting indicators available.</p>
                  )}
                </div>
              </div>

              {/* C */}
              <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] space-y-2">
                <h4 className="font-bold text-sm text-[#0D472B]">Quality Decision Support</h4>
                <p className="text-xs text-[#4F7360]">{advisor.quality.grade_source_label}</p>
                {advisor.quality.analysis_code && (
                  <p className="text-[11px] text-[#537764]">Analysis {advisor.quality.analysis_code} · source {advisor.quality.source}</p>
                )}
                {Object.keys(advisor.quality.grade_counts).length > 0 && (
                  <p className="text-xs text-[#0D472B]">A {advisor.quality.grade_counts.A} · B {advisor.quality.grade_counts.B} · C {advisor.quality.grade_counts.C} · Reject {advisor.quality.grade_counts.reject}</p>
                )}
                <p className="text-[11px] text-[#854D0E]">{advisor.quality.internal_quality_note}</p>
                {advisor.quality.advice.map((a: string, i: number) => <p key={i} className="text-xs text-[#4F7360]">• {a}</p>)}
              </div>

              {/* D + E */}
              <div className="grid gap-4 md:grid-cols-2">
                <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] space-y-2">
                  <h4 className="font-bold text-sm text-[#0D472B]">Value Addition</h4>
                  <ProvenanceInfo detailed={false} metadata={{ verification_status: advisor.valueAddition.verification_status }} />
                  {advisor.valueAddition.products.map((p: any, i: number) => (
                    <p key={i} className="text-xs text-[#4F7360]">
                      {p.product_name} — {p.verification_status} (ratio {p.conversion_ratio ?? 'unavailable'})
                    </p>
                  ))}
                  <p className="text-[11px] text-[#537764]">
                    Use the Value Addition tab for the existing FSSAI processing pathway and calculator.
                  </p>
                </div>
                <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] space-y-2">
                  <h4 className="font-bold text-sm text-[#0D472B]">Industry Matching</h4>
                  <p className="text-xs text-[#4F7360]">{advisor.industries.message}</p>
                  <p className="text-[11px] text-[#537764]">
                    Verified industries: {advisor.industries.verified_industry_count} · Active requirements:{' '}
                    {advisor.industries.active_requirements_count} · Demonstration records (not verified):{' '}
                    {advisor.industries.demonstration_industry_count}
                  </p>
                  <p className="text-[11px] text-[#854D0E]">{advisor.industries.disclaimer}</p>
                </div>
              </div>

              {/* F */}
              <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] space-y-3">
                <h4 className="font-bold text-sm text-[#0D472B]">Profit Comparison (ESTIMATE)</h4>
                <div className="grid gap-3 md:grid-cols-4">
                  <div><label className="text-xs text-[#4F7360]">Quantity (kg)</label><input className="w-full border rounded px-2 py-1 text-sm" value={advQuantity} onChange={e=>setAdvQuantity(e.target.value)} type="number" /></div>
                  <div><label className="text-xs text-[#4F7360]">Future price/kg</label><input className="w-full border rounded px-2 py-1 text-sm" value={advFuturePrice} onChange={e=>setAdvFuturePrice(e.target.value)} type="number" /></div>
                  <div><label className="text-xs text-[#4F7360]">Storage cost</label><input className="w-full border rounded px-2 py-1 text-sm" value={advStorageCost} onChange={e=>setAdvStorageCost(e.target.value)} type="number" /></div>
                  <div><label className="text-xs text-[#4F7360]">Transport cost</label><input className="w-full border rounded px-2 py-1 text-sm" value={advTransportCost} onChange={e=>setAdvTransportCost(e.target.value)} type="number" /></div>
                  <div><label className="text-xs text-[#4F7360]">Processing cost</label><input className="w-full border rounded px-2 py-1 text-sm" value={advProcessingCost} onChange={e=>setAdvProcessingCost(e.target.value)} type="number" /></div>
                  <div><label className="text-xs text-[#4F7360]">Conversion ratio</label><input className="w-full border rounded px-2 py-1 text-sm" value={advRatio} onChange={e=>setAdvRatio(e.target.value)} type="number" step="0.0001" /></div>
                  <div><label className="text-xs text-[#4F7360]">VA selling price/kg</label><input className="w-full border rounded px-2 py-1 text-sm" value={advVaPrice} onChange={e=>setAdvVaPrice(e.target.value)} type="number" /></div>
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
                      <div key={key} className="rounded-xl bg-[#F7FAF8] p-3">
                        <p className="font-bold">{key.replace('_',' ')} — {advisor.profit[key].status}</p>
                        {advisor.profit[key].gross_revenue !== undefined && (
                          <p>Gross ₹{advisor.profit[key].gross_revenue} · Expenses ₹{advisor.profit[key].expenses} · Net ₹{advisor.profit[key].estimated_net}</p>
                        )}
                      </div>
                    ))}
                    <p className="text-[#92400E]">Missing: {advisor.profit.missing_information.join(', ') || 'none'}</p>
                    <p className="text-[#4F7360]">{advisor.profit.disclaimer}</p>
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      )}

      {activeTab === 'storage' && protocol && (
        <div className="space-y-6">
          {/* Overview Cards */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-[#557866] uppercase tracking-wider">Optimal Holding Temperature</span>
                <Thermometer className="w-4 h-4 text-[#10B981]" />
              </div>
              <div className="flex items-baseline gap-2">
                <span className="text-3xl font-extrabold text-[#0D472B]">12.0°C – 14.0°C</span>
              </div>
              <p className="text-xs text-[#527663] leading-relaxed">
                Maintains firmness and retards softening pectinases while preventing irreversible chilling damage.
              </p>
              <div className="pt-2 border-t border-[#EEF5F0] flex items-center justify-between text-[11px] text-[#557866]">
                <span>Chilling Threshold:</span>
                <strong className="text-[#DC2626] font-bold">&lt; 10.0°C (Hazard)</strong>
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-[#557866] uppercase tracking-wider">Relative Humidity Target</span>
                <Droplets className="w-4 h-4 text-[#0284C7]" />
              </div>
              <div className="flex items-baseline gap-2">
                <span className="text-3xl font-extrabold text-[#0284C7]">85% – 90%</span>
                <span className="text-xs text-[#0284C7] font-bold">(Optimal 90%)</span>
              </div>
              <p className="text-xs text-[#527663] leading-relaxed">
                {protocol.relative_humidity.rationale}
              </p>
              <div className="pt-2 border-t border-[#EEF5F0] flex items-center justify-between text-[11px] text-[#557866]">
                <span>Risk Below 80%:</span>
                <strong className="text-[#D97706] font-bold">Transpirational Shrivel</strong>
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-[#557866] uppercase tracking-wider">Crating & Packaging</span>
                <Package className="w-4 h-4 text-[#0D472B]" />
              </div>
              <div className="flex items-baseline gap-2">
                <span className="text-xl font-extrabold text-[#0D472B]">CFB / HDPE Crates</span>
              </div>
              <p className="text-xs text-[#527663] leading-relaxed">
                Stack maximum 2 to 3 layers per 20 kg crate. Eliminates puncture wounds and compression bursts common with wooden boxes or gunny sacks.
              </p>
              <div className="pt-2 border-t border-[#EEF5F0] flex items-center justify-between text-[11px] text-[#557866]">
                <span>Max Stack Limit:</span>
                <strong className="text-[#0D472B] font-bold">6 Crates High (Palletized)</strong>
              </div>
            </div>
          </div>

          {/* Maturity Stage Specific Temperature Protocol Table */}
          <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#EEF5F0] pb-3">
              <div>
                <h2 className="text-base font-bold text-[#0D3E25] flex items-center gap-2">
                  <Layers className="w-4 h-4 text-[#10B981]" />
                  Storage Temperature Specifications by Fruit Maturity Stage
                </h2>
                <p className="text-xs text-[#527663]">
                  Source: {protocol.source_name} ({protocol.protocol_id})
                </p>
              </div>
              <Badge variant="green" size="sm">REAL_DATA: ICAR-IIHR PROTOCOL</Badge>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="bg-[#F8FCFA] text-[#0D472B] border-b border-[#E0ECE4]">
                    <th className="py-3 px-4 font-bold">Maturity Class</th>
                    <th className="py-3 px-4 font-bold">Recommended Range</th>
                    <th className="py-3 px-4 font-bold">Optimal Target</th>
                    <th className="py-3 px-4 font-bold">Intended Agricultural Purpose</th>
                    <th className="py-3 px-4 font-bold">Scientific Rationale</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF5F0]">
                  {protocol.recommended_temperature_ranges.map((range, idx) => (
                    <tr key={idx} className="hover:bg-[#F9FCFA] transition-colors">
                      <td className="py-3.5 px-4 font-bold text-[#0D3E25]">
                        {range.maturity_stage}
                      </td>
                      <td className="py-3.5 px-4 font-extrabold text-[#0D472B]">
                        {range.temperature_min_celsius}°C – {range.temperature_max_celsius}°C
                      </td>
                      <td className="py-3.5 px-4 font-bold text-[#10B981]">
                        {range.optimal_celsius}°C
                      </td>
                      <td className="py-3.5 px-4 text-[#335945]">
                        {range.intended_purpose}
                      </td>
                      <td className="py-3.5 px-4 text-[#527663] max-w-xs">
                        {range.scientific_rationale || '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Scientific Limitations Callout */}
            <div className="bg-[#F4F9F6] p-4 rounded-xl border border-[#D5EADF] text-xs text-[#345946] space-y-1">
              <span className="font-bold text-[#0D472B] block">Scientific Applicability & Field Boundaries:</span>
              <p className="leading-relaxed">{protocol.applicability_and_limitations}</p>
            </div>

            {/* Traceable Statutory & Scientific Citations */}
            {protocol.traceable_citations && protocol.traceable_citations.length > 0 && (
              <div className="pt-4 border-t border-[#EEF5F0] space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold text-[#0D3E25] uppercase tracking-wider flex items-center gap-1.5">
                    <FileText className="w-4 h-4 text-[#10B981]" />
                    Traceable Statutory & Research Citations
                  </h3>
                  <Badge variant="green" size="sm">5 VERIFIED SOURCES</Badge>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  {protocol.traceable_citations.map((cite, idx) => (
                    <div key={idx} className="p-3 rounded-xl bg-[#F8FCFA] border border-[#E0ECE4] space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="font-extrabold text-[#0D472B]">{cite.reference_code}</span>
                        <span className="text-[10px] text-[#557866] font-semibold">{cite.citation_type}</span>
                      </div>
                      <p className="text-[#345946] font-medium leading-tight">{cite.title}</p>
                      <div className="text-[11px] text-[#527663] pt-0.5">
                        Issuing Body: {cite.issuing_body} ({cite.publication_year || 'Official'})
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 2: SHELF-LIFE GUIDANCE & CHILLING INJURY                              */}
      {/* ========================================================================= */}
      {activeTab === 'shelf-life' && chillingInjury && (
        <div className="space-y-6">
          {/* Comparative Shelf-Life Storage Benchmark */}
          <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#EEF5F0] pb-3">
              <div>
                <h2 className="text-base font-bold text-[#0D3E25] flex items-center gap-2">
                  <Clock className="w-4 h-4 text-[#10B981]" />
                  Comparative Shelf-Life Duration Benchmarks (Tomato)
                </h2>
                <p className="text-xs text-[#527663]">
                  Scientific longevity estimates under different post-harvest temperature environments.
                </p>
              </div>
              <Badge variant="green" size="sm">REAL_DATA: ICAR BENCHMARKS</Badge>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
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
                  'bg-[#FFFBF0] border-[#FEE7AA] text-[#92400E]',
                  'bg-[#F0FDF4] border-[#BBF7D0] text-[#166534]',
                  'bg-[#F0F9FF] border-[#BAE6FD] text-[#0369A1]',
                ];
                const cls = colorStyles[idx % colorStyles.length];
                return (
                  <div key={idx} className={`p-5 rounded-xl border space-y-2 ${cls}`}>
                    <span className="text-[11px] font-bold uppercase tracking-wider block">
                      {bench.environment_name} ({bench.temperature_range})
                    </span>
                    <span className="text-2xl font-extrabold block">
                      {bench.duration_days_min} – {bench.duration_days_max} Days
                    </span>
                    <p className="text-xs leading-relaxed opacity-90">
                      {bench.physiological_notes}
                    </p>
                    {bench.primary_risk_or_benefit && (
                      <div className="pt-2 text-[11px] font-medium border-t border-current/20">
                        {bench.primary_risk_or_benefit}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Chilling Injury Critical Alert Box */}
          <div className="bg-[#FFF5F5] p-6 rounded-2xl border-2 border-[#FECACA] shadow-soft space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-[#FEE2E2] text-[#DC2626] flex items-center justify-center shrink-0 border border-[#FCA5A5]">
                  <AlertTriangle className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-base font-extrabold text-[#991B1B]">
                    Critical Physiological Alert: Chilling Injury Below 10.0°C
                  </h3>
                  <p className="text-xs text-[#B91C1C]">
                    Never store fresh tomatoes in domestic refrigerators (4°C–8°C) or freezing transit.
                  </p>
                </div>
              </div>
              <span className="px-3 py-1 rounded-full bg-[#FEE2E2] text-[#991B1B] text-xs font-extrabold border border-[#FCA5A5]">
                IRREVERSIBLE DAMAGE
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-5 pt-2">
              <div className="space-y-3">
                <span className="text-xs font-bold text-[#991B1B] uppercase tracking-wider block">
                  Observable Visual Symptoms:
                </span>
                <ul className="space-y-2 text-xs text-[#7F1D1D]">
                  {chillingInjury.observable_symptoms.map((symptom, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span className="w-1.5 h-1.5 rounded-full bg-[#DC2626] mt-1.5 shrink-0" />
                      <span>{symptom}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="p-4 rounded-xl bg-white/80 border border-[#FCA5A5] space-y-2 text-xs text-[#7F1D1D]">
                <span className="font-bold text-[#991B1B] block">Cellular Physiological Mechanism:</span>
                <p className="leading-relaxed">{chillingInjury.physiological_mechanism}</p>
                <div className="pt-2 border-t border-[#FCA5A5]/50 font-bold text-[#991B1B]">
                  {chillingInjury.irreversibility_warning}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 3: POST-HARVEST HANDLING & SANITATION                                 */}
      {/* ========================================================================= */}
      {activeTab === 'handling' && protocol && (
        <div className="space-y-6">
          <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#EEF5F0] pb-3">
              <div>
                <h2 className="text-base font-bold text-[#0D3E25] flex items-center gap-2">
                  <Package className="w-4 h-4 text-[#10B981]" />
                  Standard Operating Procedures: Harvest to Transit
                </h2>
                <p className="text-xs text-[#527663]">
                  Mandatory handling precautions to reduce field heat, bruising, and bacterial soft rot.
                </p>
              </div>
              <span className="text-xs text-[#0D472B] font-bold">
                Progress: {Object.values(checkedPrecautions).filter(Boolean).length} / 5 Checked
              </span>
            </div>

            <div className="space-y-4">
              {protocol.handling_precautions.map((item, idx) => {
                const key = item.precaution_category.toLowerCase();
                const isChecked = !!checkedPrecautions[key] || !!checkedPrecautions[idx.toString()];
                return (
                  <div
                    key={idx}
                    className={`p-4 rounded-xl border transition-all flex flex-col md:flex-row md:items-center justify-between gap-4 ${
                      isChecked
                        ? 'bg-[#F4FAF6] border-[#BDE3CE]'
                        : 'bg-white border-[#DFEBE3]'
                    }`}
                  >
                    <div className="space-y-1.5 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-0.5 rounded-md bg-[#E6F5ED] text-[#0D472B] text-[10.5px] font-extrabold uppercase">
                          {item.precaution_category}
                        </span>
                        <span className="text-xs font-bold text-[#0D3E25]">
                          Risk Mitigated: {item.risk_mitigated}
                        </span>
                      </div>
                      <p className="text-xs text-[#406852] leading-relaxed">
                        {item.directive}
                      </p>
                    </div>

                    <button
                      onClick={() => togglePrecaution(idx.toString())}
                      className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all flex items-center gap-1.5 shrink-0 self-start md:self-auto ${
                        isChecked
                          ? 'bg-[#0D472B] text-white'
                          : 'bg-[#F0F7F2] text-[#0D472B] border border-[#CFE4D7] hover:bg-[#E3EFE7]'
                      }`}
                    >
                      <CheckCircle2 className="w-4 h-4" />
                      <span>{isChecked ? 'Verified in Packhouse' : 'Mark Completed'}</span>
                    </button>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 4: VALUE ADDITION & FSSAI PROCESSING PATHWAYS                         */}
      {/* ========================================================================= */}
      {activeTab === 'value-addition' && vaIndex && (
        <div className="space-y-6">
          {/* Statutory Food Safety Banner */}
          <div className="bg-[#FEF2F2] p-4 rounded-xl border border-[#FECACA] flex items-center gap-3 text-xs text-[#991B1B]">
            <ShieldAlert className="w-5 h-5 text-[#DC2626] shrink-0" />
            <div>
              <strong className="block text-[#991B1B]">MANDATORY FSSAI FOOD SAFETY DIRECTIVE (Regulations 2.3.14 & 2.3.27):</strong>
              Produce exhibiting active bacterial soft rot, mold lesions (Alternaria), insect boring, or sour rot is strictly barred from human food processing lines. Only sound ripe fruit (Grades A, B, and clean Grade C) is legally eligible.
            </div>
          </div>

          {/* 4 Pathway Selector Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {vaPathways.map((pathway) => {
              const isSelected = selectedPathway?.pathway_id === pathway.pathway_id;
              return (
                <div
                  key={pathway.pathway_id}
                  onClick={() => setSelectedPathway(pathway)}
                  className={`p-4 rounded-2xl border cursor-pointer transition-all space-y-3 ${
                    isSelected
                      ? 'bg-white border-[#0D472B] shadow-md ring-2 ring-[#0D472B]/20'
                      : 'bg-[#F8FCFA] border-[#DFEBE3] hover:border-[#10B981]'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-extrabold text-[#0D472B]">
                      {pathway.target_product}
                    </span>
                    <Badge variant="green" size="sm">REAL_DATA: FSSAI</Badge>
                  </div>
                  <div className="space-y-1">
                    <span className="text-[11px] text-[#557866] block">Statutory Minimum TSS:</span>
                    <span className="text-xl font-extrabold text-[#0D472B]">
                      {pathway.mandatory_fssai_standards.minimum_tss_brix > 0
                        ? `≥ ${pathway.mandatory_fssai_standards.minimum_tss_brix}° Brix`
                        : `Moisture ≤ ${pathway.mandatory_fssai_standards.maximum_moisture_percent}%`}
                    </span>
                  </div>
                  <p className="text-[11px] text-[#527663] line-clamp-2">
                    {pathway.technical_processing_parameters.break_method}
                  </p>
                  <div className="pt-2 text-[10.5px] font-bold text-[#0D472B] flex items-center gap-1">
                    <span>Inspect Parameters</span>
                    <ChevronRight className="w-3 h-3" />
                  </div>
                </div>
              );
            })}
          </div>

          {/* Detailed Selected Pathway Specifications */}
          {selectedPathway && (
            <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#EEF5F0] pb-4">
                <div>
                  <h3 className="text-lg font-extrabold text-[#0D3E25]">
                    {selectedPathway.target_product} Processing Pathway
                  </h3>
                  <p className="text-xs text-[#527663]">
                    {selectedPathway.regulatory_standard_reference}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-[#0D472B] bg-[#E6F5ED] px-3 py-1 rounded-full border border-[#C5EBD2]">
                    Pathway ID: {selectedPathway.pathway_id}
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-xs">
                {/* Statutory Standards & Ingredients */}
                <div className="p-4 rounded-xl bg-[#F8FCFA] border border-[#E0ECE4] space-y-3">
                  <h4 className="font-bold text-[#0D3E25] uppercase tracking-wider flex items-center gap-1.5">
                    <Scale className="w-4 h-4 text-[#10B981]" />
                    Mandatory FSSAI Standards
                  </h4>
                  <div className="space-y-1.5 text-[#335945]">
                    <div className="flex justify-between py-1 border-b border-[#EEF5F0]">
                      <span className="text-[#557866]">Minimum Total Soluble Solids (°Brix):</span>
                      <strong className="text-[#0D472B] font-extrabold">
                        {selectedPathway.mandatory_fssai_standards.minimum_tss_brix > 0
                          ? `${selectedPathway.mandatory_fssai_standards.minimum_tss_brix}° Bx`
                          : 'N/A'}
                      </strong>
                    </div>
                    {selectedPathway.mandatory_fssai_standards.minimum_acidity_percent && (
                      <div className="flex justify-between py-1 border-b border-[#EEF5F0]">
                        <span className="text-[#557866]">Minimum Citric Acidity (%):</span>
                        <strong className="text-[#0D472B] font-extrabold">
                          {selectedPathway.mandatory_fssai_standards.minimum_acidity_percent}%
                        </strong>
                      </div>
                    )}
                    {selectedPathway.mandatory_fssai_standards.maximum_moisture_percent && (
                      <div className="flex justify-between py-1 border-b border-[#EEF5F0]">
                        <span className="text-[#557866]">Maximum Permissible Moisture (FSSAI Reg. 2.3.36):</span>
                        <strong className="text-[#0D472B] font-extrabold">
                          {selectedPathway.mandatory_fssai_standards.maximum_moisture_percent}% (Vegetable Powders: ≤ 5.0%)
                        </strong>
                      </div>
                    )}
                    {selectedPathway.technical_processing_parameters.derived_process_moisture && (
                      <div className="flex flex-col py-1.5 border-b border-[#EEF5F0] gap-0.5">
                        <span className="text-[#557866] font-semibold">Derived Process Moisture (Non-Statutory):</span>
                        <span className="text-[#2F5741] text-[11px] font-normal leading-relaxed">
                          {selectedPathway.technical_processing_parameters.derived_process_moisture}
                        </span>
                      </div>
                    )}
                    <div className="py-1">
                      <span className="text-[#557866] block mb-1">Permitted Additives:</span>
                      <ul className="list-disc pl-4 space-y-0.5 text-[#2A4E3B]">
                        {selectedPathway.mandatory_fssai_standards.permitted_additives.map((add, i) => (
                          <li key={i}>{add}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="py-1 text-[11px] text-[#527663]">
                      <strong>Microbiological Limits:</strong> {selectedPathway.mandatory_fssai_standards.pathogen_limits}
                    </div>
                  </div>
                </div>

                {/* Technical Processing Parameters */}
                <div className="p-4 rounded-xl bg-[#F8FCFA] border border-[#E0ECE4] space-y-3">
                  <h4 className="font-bold text-[#0D3E25] uppercase tracking-wider flex items-center gap-1.5">
                    <Sliders className="w-4 h-4 text-[#10B981]" />
                    Technical Processing Parameters
                  </h4>
                  <div className="space-y-2 text-[#335945]">
                    <div>
                      <span className="text-[#557866] font-semibold block">Break / Enzyme Inactivation Method:</span>
                      <p className="leading-relaxed">{selectedPathway.technical_processing_parameters.break_method}</p>
                    </div>
                    <div>
                      <span className="text-[#557866] font-semibold block">Thermal Pasteurization:</span>
                      <p className="leading-relaxed">{selectedPathway.technical_processing_parameters.thermal_treatment}</p>
                    </div>
                    <div>
                      <span className="text-[#557866] font-semibold block">Concentration Equipment:</span>
                      <p className="leading-relaxed">{selectedPathway.technical_processing_parameters.concentration_technology}</p>
                    </div>
                    <div className="p-2.5 rounded-lg bg-white border border-[#D5EADF] text-[11px] text-[#2F5741]">
                      <strong>Mass Balance Basis:</strong> {selectedPathway.technical_processing_parameters.theoretical_input_output_basis}
                    </div>
                  </div>
                </div>
              </div>

              {/* Raw Material Suitability */}
              <div className="p-4 rounded-xl bg-[#F0F7F2] border border-[#CFE4D7] space-y-2 text-xs">
                <span className="font-bold text-[#0D472B] block">Feedstock Grade Suitability:</span>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <span className="text-[#557866] font-semibold block">Maturity & Tolerated Defects:</span>
                    <p className="text-[#2F5741]">
                      {selectedPathway.raw_material_suitability_criteria.recommended_maturity_stage}. Tolerates {selectedPathway.raw_material_suitability_criteria.tolerated_defects}.
                    </p>
                  </div>
                  <div>
                    <span className="text-[#DC2626] font-semibold block">Prohibited Defects:</span>
                    <ul className="list-disc pl-4 text-[#991B1B] space-y-0.5">
                      {selectedPathway.raw_material_suitability_criteria.prohibited_defects.map((def, idx) => (
                        <li key={idx}>{def}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>

              {/* Theoretical Mass Balance Calculator */}
              <div className="p-5 rounded-2xl bg-white border-2 border-[#BCE3CC] space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#EEF5F0] pb-2">
                  <h4 className="text-sm font-extrabold text-[#0D3E25] flex items-center gap-2">
                    <Scale className="w-4 h-4 text-[#10B981]" />
                    Theoretical Mass Balance Estimator (Fresh to Product)
                  </h4>
                  <span className="text-[11px] text-[#557866] italic">
                    Based on Soluble Solids Conservation
                  </span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
                  <div>
                    <label className="text-[#557866] font-bold block mb-1">Incoming Fresh Lot (kg):</label>
                    <input
                      type="number"
                      value={calcInputKg}
                      onChange={(e) => setCalcInputKg(Math.max(1, Number(e.target.value)))}
                      className="w-full px-3 py-2 rounded-xl bg-[#F8FCFA] border border-[#CFE4D7] text-[#0D472B] font-bold"
                    />
                  </div>
                  <div>
                    <label className="text-[#557866] font-bold block mb-1">Incoming Fruit (°Brix):</label>
                    <input
                      type="number"
                      step="0.1"
                      value={calcRawBrix}
                      onChange={(e) => setCalcRawBrix(Math.max(3.0, Number(e.target.value)))}
                      className="w-full px-3 py-2 rounded-xl bg-[#F8FCFA] border border-[#CFE4D7] text-[#0D472B] font-bold"
                    />
                  </div>
                  <div>
                    <label className="text-[#557866] font-bold block mb-1">Target Product Standard (°Brix):</label>
                    <select
                      value={calcTargetBrix}
                      onChange={(e) => setCalcTargetBrix(Number(e.target.value))}
                      className="w-full px-3 py-2 rounded-xl bg-[#F8FCFA] border border-[#CFE4D7] text-[#0D472B] font-bold cursor-pointer"
                    >
                      <option value={9.0}>Puree (9.0° Bx)</option>
                      <option value={25.0}>Paste (25.0° Bx)</option>
                      <option value={25.0}>Ketchup (25.0° Bx)</option>
                    </select>
                  </div>
                </div>

                <div className="p-4 rounded-xl bg-[#F4FBF7] border border-[#CCEADA] flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
                  <div>
                    <span className="text-[#557866] font-medium block">Theoretical Output Mass:</span>
                    <span className="text-2xl font-extrabold text-[#0D472B]">
                      ~ {calculatedTheoreticalYield.toLocaleString()} kg of {selectedPathway.target_product}
                    </span>
                    <span className="text-[11px] text-[#4E7360] block mt-0.5">
                      Yield Ratio: 1 kg product per {(calcInputKg / Math.max(1, calculatedTheoreticalYield)).toFixed(2)} kg fresh fruit
                    </span>
                  </div>
                  <div className="text-[11px] text-[#557866] max-w-sm italic">
                    *Notice: Commercial recovery rates vary with steam boiler efficiency and screen mesh size. ANVAYA NOVA does not output fabricated commercial profit estimates.
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 5: LOSS REDUCTION & ZERO ENERGY COOL CHAMBER (ZECC)                   */}
      {/* ========================================================================= */}
      {activeTab === 'loss-reduction' && (
        <div className="space-y-6">
          {/* Post-Harvest Supply Chain Loss Map */}
          <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#EEF5F0] pb-3">
              <div>
                <h2 className="text-base font-bold text-[#0D3E25] flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-[#10B981]" />
                  Post-Harvest Loss Prevention Points (Baseline: 25–30% Losses)
                </h2>
                <p className="text-xs text-[#527663]">
                  Critical failure points across Indian tomato corridors (Kolar–Bengaluru–Chennai) and recommended interventions.
                </p>
              </div>
              <Badge variant="green" size="sm">REAL_DATA: ICAR CORRIDOR STUDY</Badge>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-5 text-xs">
              {(protocol?.supply_chain_loss_stages && protocol.supply_chain_loss_stages.length > 0
                ? protocol.supply_chain_loss_stages
                : [
                    {
                      stage_name: "Field & Picking Stage",
                      baseline_loss_percentage_range: "5% – 8%",
                      primary_causes: "High solar heat loading from late harvesting and drop impacts >30cm.",
                      recommended_intervention: "Morning pick before 10 AM; immediate shaded forced-air pre-cooling."
                    },
                    {
                      stage_name: "Transit & Loading Stage",
                      baseline_loss_percentage_range: "10% – 14%",
                      primary_causes: "Overfilled wooden crates and gunny sacks causing tears and compression bursts.",
                      recommended_intervention: "Smooth HDPE 20 kg crates; rubber bed mats; ventilated tarpaulin."
                    },
                    {
                      stage_name: "Mandi & Holding Stage",
                      baseline_loss_percentage_range: "8% – 12%",
                      primary_causes: "Open-air auction yard dumping in high heat (>35°C), ethylene burst, mold decay.",
                      recommended_intervention: "Shaded auction platforms; ZECC buffering; 24-hr value-addition triage."
                    }
                  ]
              ).map((stage, idx) => (
                <div key={idx} className="p-4 rounded-xl bg-[#FFFBF0] border border-[#FDE68A] space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-extrabold text-[#92400E]">{stage.stage_name}</span>
                    <span className="px-2 py-0.5 rounded bg-[#FEF3C7] text-[#92400E] font-bold">
                      {stage.baseline_loss_percentage_range} Loss
                    </span>
                  </div>
                  <p className="text-[#78350F] leading-relaxed">
                    {stage.primary_causes}
                  </p>
                  <div className="pt-2 border-t border-[#FDE68A] text-[#92400E] font-bold">
                    Fix: {stage.recommended_intervention}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Low-Cost Zero Energy Cool Chamber (ZECC) Blueprint */}
          {protocol?.zero_energy_cool_chamber_blueprint && (
            <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#EEF5F0] pb-3">
                <div>
                  <h3 className="text-base font-bold text-[#0D3E25] flex items-center gap-2">
                    <Building2 className="w-4 h-4 text-[#10B981]" />
                    {protocol.zero_energy_cool_chamber_blueprint.model_name}
                  </h3>
                  <p className="text-xs text-[#527663]">
                    {protocol.zero_energy_cool_chamber_blueprint.governing_institution}
                  </p>
                </div>
                <span className="px-3 py-1 rounded-full bg-[#E6F5ED] text-[#0D472B] text-xs font-extrabold border border-[#C5EBD2]">
                  Zero Electricity Required
                </span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-xs">
                <div className="space-y-3">
                  <span className="font-bold text-[#0D3E25] uppercase tracking-wider block">Construction Specifications:</span>
                  <ul className="space-y-2 text-[#335945]">
                    {protocol.zero_energy_cool_chamber_blueprint.construction_specs.map((spec, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-[#10B981] mt-1.5 shrink-0" />
                        <span>{spec}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="p-4 rounded-xl bg-[#F6FAF7] border border-[#DFEDE4] space-y-3 flex flex-col justify-between">
                  <div>
                    <span className="font-bold text-[#0D472B] block mb-1">Microclimate Performance:</span>
                    <div className="grid grid-cols-2 gap-3 mt-2">
                      <div className="p-3 rounded-lg bg-white border border-[#DFEDE4]">
                        <span className="text-[#557866] block text-[11px]">Temperature Drop:</span>
                        <span className="text-xl font-extrabold text-[#0D472B]">
                          {protocol.zero_energy_cool_chamber_blueprint.temperature_drop_celsius}
                        </span>
                      </div>
                      <div className="p-3 rounded-lg bg-white border border-[#DFEDE4]">
                        <span className="text-[#557866] block text-[11px]">Relative Humidity:</span>
                        <span className="text-xl font-extrabold text-[#0284C7]">
                          {protocol.zero_energy_cool_chamber_blueprint.relative_humidity_percent}
                        </span>
                      </div>
                    </div>
                  </div>
                  <div className="pt-2 border-t border-[#DFEDE4] text-[11px] text-[#4E7360] flex justify-between items-center">
                    <span>Est. Capital Cost: <strong className="text-[#0D472B] font-bold">{protocol.zero_energy_cool_chamber_blueprint.estimated_capital_cost_inr}</strong></span>
                    {protocol.zero_energy_cool_chamber_blueprint.operational_lifespan && (
                      <span>Lifespan: {protocol.zero_energy_cool_chamber_blueprint.operational_lifespan}</span>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 6: FARMER ACTION PLAN GENERATOR (PRIMARY DECISION ENGINE)             */}
      {/* ========================================================================= */}
      {activeTab === 'action-plan' && (
        <div className="space-y-6">
          {/* Input Panel & Active Lot Synchronizer */}
          <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#EEF5F0] pb-4">
              <div>
                <h2 className="text-base font-extrabold text-[#0D3E25] flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-[#10B981]" />
                  Farmer Post-Harvest Action Plan Generator
                </h2>
                <p className="text-xs text-[#527663]">
                  Enter your lot parameters to receive personalized channel allocations (Fresh Mandi vs Cold Storage vs Value Addition vs Composting).
                </p>
              </div>

              {currentLot && (
                <button
                  onClick={handleApplyCurrentLot}
                  className="px-3.5 py-1.5 bg-[#F0F7F2] hover:bg-[#E3EFE7] border border-[#CFE4D7] text-[#0D472B] text-xs font-bold rounded-xl transition-all flex items-center gap-1.5 self-start sm:self-auto"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  <span>Load Active Lot #{currentLot.id} (1,250 kg)</span>
                </button>
              )}
            </div>

            {/* Input Controls */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 text-xs">
              <div>
                <label className="text-[#557866] font-bold block mb-1">Lot Identifier:</label>
                <input
                  type="text"
                  value={planLotId}
                  onChange={(e) => setPlanLotId(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#F8FCFA] border border-[#CFE4D7] text-[#0D472B] font-bold"
                />
              </div>

              <div>
                <label className="text-[#557866] font-bold block mb-1">Harvest Quantity (kg):</label>
                <input
                  type="number"
                  value={planQuantityKg}
                  onChange={(e) => setPlanQuantityKg(Math.max(1, Number(e.target.value)))}
                  className="w-full px-3 py-2 rounded-xl bg-[#F8FCFA] border border-[#CFE4D7] text-[#0D472B] font-bold"
                />
              </div>

              <div>
                <label className="text-[#557866] font-bold block mb-1">Estimated Freshness Score (%):</label>
                <input
                  type="number"
                  step="0.5"
                  min="0"
                  max="100"
                  value={planFreshness}
                  onChange={(e) => setPlanFreshness(Math.max(0, Math.min(100, Number(e.target.value))))}
                  className="w-full px-3 py-2 rounded-xl bg-[#F8FCFA] border border-[#CFE4D7] text-[#0D472B] font-bold"
                />
                <span className="text-[10px] text-[#557866] mt-0.5 block">Experimental software threshold: &lt;50% routes to non-feed compost</span>
              </div>

              <div>
                <label className="text-[#557866] font-bold block mb-1">AGMARK Quality Grade:</label>
                <select
                  value={planGrade}
                  onChange={(e) => setPlanGrade(e.target.value as 'A' | 'B' | 'C' | 'Reject')}
                  className="w-full px-3 py-2 rounded-xl bg-[#F8FCFA] border border-[#CFE4D7] text-[#0D472B] font-bold cursor-pointer"
                >
                  <option value="A">Grade A (Premium)</option>
                  <option value="B">Grade B (Standard)</option>
                  <option value="C">Grade C (Processing/Spot)</option>
                  <option value="Reject">Reject (Rot / Decay)</option>
                </select>
              </div>

              <div>
                <label className="text-[#557866] font-bold block mb-1">Storage Condition:</label>
                <select
                  value={planStorageType}
                  onChange={(e) => setPlanStorageType(e.target.value as any)}
                  className="w-full px-3 py-2 rounded-xl bg-[#F8FCFA] border border-[#CFE4D7] text-[#0D472B] font-bold cursor-pointer"
                >
                  <option value="ambient">Ambient Packhouse</option>
                  <option value="cold_storage">Refrigerated Cold Storage</option>
                  <option value="zero_energy_cool_chamber">Zero Energy Chamber (ZECC)</option>
                </select>
              </div>
            </div>

            <div className="flex items-center justify-between pt-2">
              <span className="text-[11px] text-[#527663]">
                Grade {planGrade} &bull; {planQuantityKg.toLocaleString()} kg &bull; Freshness {planFreshness}%
              </span>
              <button
                onClick={handleRunActionPlan}
                disabled={isGeneratingPlan}
                className="px-5 py-2.5 bg-[#0D472B] hover:bg-[#07331E] disabled:bg-[#8EA89A] text-white text-xs font-bold rounded-xl shadow-xs transition-all flex items-center gap-2 cursor-pointer"
              >
                {isGeneratingPlan ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                <span>{isGeneratingPlan ? 'Synthesizing...' : 'Generate Optimized Action Plan'}</span>
              </button>
            </div>
          </div>

          {/* Action Plan Generated Results */}
          {actionPlanResult && (
            <div className="bg-white p-6 rounded-2xl border-2 border-[#10B981]/40 shadow-soft space-y-6">
              {/* Primary Recommendation Header Banner */}
              <div className="p-4 rounded-xl bg-[#E6F5ED] border border-[#BCE3CC] flex flex-col md:flex-row md:items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 rounded bg-[#0D472B] text-white text-[10px] font-extrabold uppercase">
                      Primary Recommendation
                    </span>
                    <Badge variant="blue" size="sm">AI_PREDICTION: DYNAMIC ALLOCATION</Badge>
                  </div>
                  <h3 className="text-base font-extrabold text-[#0D472B]">
                    {actionPlanResult.primary_recommendation}
                  </h3>
                </div>

                <div className="flex items-center gap-2 self-start md:self-auto shrink-0">
                  <button
                    onClick={() => window.print()}
                    className="px-3 py-1.5 bg-white text-[#0D472B] border border-[#CFE4D7] rounded-xl text-xs font-bold hover:bg-[#F0F7F2] transition-all flex items-center gap-1.5"
                  >
                    <Printer className="w-3.5 h-3.5" />
                    <span>Print Plan</span>
                  </button>
                </div>
              </div>

              {/* Visual Channel Distribution Multi-Bar */}
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs font-bold text-[#0D3E25]">
                  <span>Channel Allocation Routing</span>
                  <span>100% Volume Accounted ({actionPlanResult.input_summary.quantity_kg.toLocaleString()} kg)</span>
                </div>

                <div className="w-full h-4 rounded-full bg-[#E5E7EB] overflow-hidden flex">
                  {actionPlanResult.channel_allocations.map((alloc, idx) => {
                    let color = 'bg-[#10B981]';
                    if (alloc.channel === 'cold_storage_holding') color = 'bg-[#0284C7]';
                    if (alloc.channel === 'value_addition') color = 'bg-[#D97706]';
                    if (alloc.channel === 'composting_discard') color = 'bg-[#DC2626]';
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
                <div className="flex flex-wrap items-center gap-4 pt-1 text-[11px] text-[#557866]">
                  {actionPlanResult.channel_allocations.map((alloc, idx) => {
                    let dotColor = 'bg-[#10B981]';
                    if (alloc.channel === 'cold_storage_holding') dotColor = 'bg-[#0284C7]';
                    if (alloc.channel === 'value_addition') dotColor = 'bg-[#D97706]';
                    if (alloc.channel === 'composting_discard') dotColor = 'bg-[#DC2626]';
                    return (
                      <div key={idx} className="flex items-center gap-1.5">
                        <span className={`w-2.5 h-2.5 rounded-full ${dotColor}`} />
                        <span className="font-semibold text-[#0D3E25]">{alloc.channel_display_name}:</span>
                        <span>{alloc.percentage}% ({alloc.quantity_kg.toLocaleString()} kg)</span>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Channel Routing Cards */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {actionPlanResult.channel_allocations.map((alloc, idx) => (
                  <div
                    key={idx}
                    className="p-4 rounded-xl bg-[#F8FCFA] border border-[#DFEDE4] space-y-2 text-xs"
                  >
                    <div className="flex items-center justify-between border-b border-[#EEF5F0] pb-2">
                      <span className="font-extrabold text-[#0D3E25] text-sm">
                        {alloc.channel_display_name}
                      </span>
                      <span className="text-sm font-extrabold text-[#0D472B]">
                        {alloc.quantity_kg.toLocaleString()} kg ({alloc.percentage}%)
                      </span>
                    </div>
                    <div className="space-y-1 text-[#345946]">
                      <div>
                        <strong className="text-[#557866]">Timing:</strong> {alloc.recommended_timing}
                      </div>
                      <div>
                        <strong className="text-[#557866]">Strategic Rationale:</strong> {alloc.rationale}
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              {/* Value Addition Eligibility Status Box */}
              <div
                className={`p-4 rounded-xl border space-y-3 text-xs ${
                  actionPlanResult.value_addition_eligibility.is_eligible_for_human_food
                    ? 'bg-[#F0FDF4] border-[#BBF7D0] text-[#14532D]'
                    : 'bg-[#FEF2F2] border-[#FECACA] text-[#991B1B]'
                }`}
              >
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <span className="font-extrabold text-sm flex items-center gap-1.5">
                    {actionPlanResult.value_addition_eligibility.is_eligible_for_human_food ? (
                      <CheckCircle2 className="w-4 h-4 text-[#166534]" />
                    ) : (
                      <ShieldAlert className="w-4 h-4 text-[#DC2626]" />
                    )}
                    <span>
                      Human Food Processing Eligibility:{' '}
                      {actionPlanResult.value_addition_eligibility.is_eligible_for_human_food ? 'APPROVED' : 'PROHIBITED'}
                    </span>
                  </span>
                  <div className="flex items-center gap-2">
                    {actionPlanResult.value_addition_eligibility.secondary_inspection_required && (
                      <Badge variant="amber" size="sm">SECONDARY SORTING REQUIRED</Badge>
                    )}
                    <Badge variant="green" size="sm">FSSAI REG. 2.3.14 / 2.3.27</Badge>
                  </div>
                </div>

                {actionPlanResult.value_addition_eligibility.is_eligible_for_human_food ? (
                  <div className="space-y-2">
                    <p className="leading-relaxed">
                      This lot satisfies statutory microbiological and physical soundness criteria for human consumption.
                      Eligible product pathways: <strong>{actionPlanResult.value_addition_eligibility.recommended_pathways.join(', ')}</strong>.
                    </p>
                    {actionPlanResult.value_addition_eligibility.secondary_inspection_required && (
                      <div className="p-2.5 rounded-lg bg-[#FFFBEB] border border-[#FDE68A] text-[#92400E] font-medium leading-relaxed">
                        <strong>Mandatory Secondary Inspection and Sorting:</strong> Grade C fruit must undergo secondary visual screening and washing prior to processing intake. Fruit with weeping growth cracks, locular collapse, or fungal lesions must be segregated and culled.
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="space-y-2">
                    <p className="font-bold leading-relaxed text-[#991B1B]">
                      {actionPlanResult.value_addition_eligibility.prohibited_reason}
                    </p>
                    {actionPlanResult.value_addition_eligibility.veterinary_safety_warning && (
                      <div className="p-3 rounded-lg bg-white/90 border-2 border-[#FCA5A5] text-[#991B1B] space-y-1">
                        <strong className="block flex items-center gap-1.5">
                          <ShieldAlert className="w-4 h-4 text-[#DC2626]" />
                          VETERINARY SAFETY ADVISORY (LIVESTOCK FEED PRECAUTION):
                        </strong>
                        <p className="leading-relaxed text-[11px]">
                          {actionPlanResult.value_addition_eligibility.veterinary_safety_warning}
                        </p>
                      </div>
                    )}
                  </div>
                )}
                <div className="text-[10.5px] italic opacity-85">
                  {actionPlanResult.value_addition_eligibility.disclaimer}
                </div>
              </div>

              {/* Dual Column: Storage Directives & Loss Reduction Checkpoints */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-xs">
                {/* Storage Directives */}
                <div className="p-4 rounded-xl bg-white border border-[#DFEDE4] space-y-3">
                  <h4 className="font-extrabold text-[#0D3E25] uppercase tracking-wider flex items-center gap-1.5">
                    <Thermometer className="w-4 h-4 text-[#10B981]" />
                    Mandatory Storage Directives
                  </h4>
                  <ul className="space-y-2 text-[#345946]">
                    {actionPlanResult.storage_directives.map((dir, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-[#10B981] mt-1.5 shrink-0" />
                        <span>{dir}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                {/* Loss Reduction Checklist */}
                <div className="p-4 rounded-xl bg-white border border-[#DFEDE4] space-y-3">
                  <h4 className="font-extrabold text-[#0D3E25] uppercase tracking-wider flex items-center gap-1.5">
                    <ShieldCheck className="w-4 h-4 text-[#10B981]" />
                    Loss-Reduction Directives
                  </h4>
                  <ul className="space-y-2 text-[#345946]">
                    {actionPlanResult.loss_reduction_checkpoints.map((pt, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-[#10B981] mt-1.5 shrink-0" />
                        <span>{pt}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              {/* Scientific & Statutory Disclaimers */}
              <div className="pt-2 border-t border-[#EEF5F0] space-y-2">
                <div className="bg-[#F8FCFA] p-3.5 rounded-xl border border-[#DFEDE4] text-xs space-y-1.5">
                  <div className="text-[#991B1B] font-bold">
                    {actionPlanResult.food_safety_notice}
                  </div>
                  <div className="text-[#527663] text-[11px] leading-relaxed">
                    {actionPlanResult.scientific_disclaimer}
                  </div>
                </div>
                <DisclaimerBanner variant="statutory" />
              </div>
            </div>
          )}
        </div>
      )}
      {/* Storage decision calculator (ESTIMATE) */}
      <div className="bg-white p-5 rounded-2xl border border-[#DDE8E1] space-y-3">
        <h3 className="font-bold text-sm text-[#0D472B]">Storage decision calculator (ESTIMATE)</h3>
        <div className="grid gap-3 md:grid-cols-4">
          <div>
            <label className="text-xs font-medium text-[#4F7360]">Quantity (kg)</label>
            <input className="w-full border rounded px-2 py-1 text-sm" value={sdQty} onChange={(e) => setSdQty(e.target.value)} type="number" />
          </div>
          <div>
            <label className="text-xs font-medium text-[#4F7360]">Current price/kg</label>
            <input className="w-full border rounded px-2 py-1 text-sm" value={sdPrice} onChange={(e) => setSdPrice(e.target.value)} type="number" />
          </div>
          <div>
            <label className="text-xs font-medium text-[#4F7360]">Storage days</label>
            <input className="w-full border rounded px-2 py-1 text-sm" value={sdDays} onChange={(e) => setSdDays(e.target.value)} type="number" />
          </div>
          <div>
            <label className="text-xs font-medium text-[#4F7360]">Storage cost/day</label>
            <input className="w-full border rounded px-2 py-1 text-sm" value={sdCostPerDay} onChange={(e) => setSdCostPerDay(e.target.value)} type="number" />
          </div>
          <div>
            <label className="text-xs font-medium text-[#4F7360]">Wastage %</label>
            <input className="w-full border rounded px-2 py-1 text-sm" value={sdWastage} onChange={(e) => setSdWastage(e.target.value)} type="number" />
          </div>
          <div>
            <label className="text-xs font-medium text-[#4F7360]">Expected future price/kg</label>
            <input className="w-full border rounded px-2 py-1 text-sm" value={sdFuturePrice} onChange={(e) => setSdFuturePrice(e.target.value)} type="number" />
          </div>
          <div>
            <label className="text-xs font-medium text-[#4F7360]">Transport cost</label>
            <input className="w-full border rounded px-2 py-1 text-sm" value={sdTransport} onChange={(e) => setSdTransport(e.target.value)} type="number" />
          </div>
          <div>
            <label className="text-xs font-medium text-[#4F7360]">Handling cost</label>
            <input className="w-full border rounded px-2 py-1 text-sm" value={sdHandling} onChange={(e) => setSdHandling(e.target.value)} type="number" />
          </div>
        </div>
        <button
          onClick={runStorageDecision}
          disabled={sdLoading}
          className="mt-3 px-4 py-2 bg-[#0D472B] text-white text-sm font-bold rounded-xl hover:bg-[#0A3A23] transition-all disabled:opacity-50"
        >
          {sdLoading ? 'Calculating...' : 'Calculate'}
        </button>
        {sdError && <p className="text-xs text-red-600">{sdError}</p>}
        {sdResult && (
          <div className="mt-3 space-y-2 text-sm">
            <p>Current gross revenue: {sdResult.current_gross_revenue}</p>
            <p>Storage expenses: {sdResult.storage_expenses}</p>
            <p>Saleable quantity: {sdResult.saleable_quantity_kg} kg</p>
            <p>Expected future gross: {sdResult.expected_future_gross_revenue ?? '—'}</p>
            <p>Estimated net return: {sdResult.estimated_net_return ?? '—'}</p>
            <p>Break-even future price/kg: {sdResult.break_even_future_price_per_kg ?? '—'}</p>
            <p>Difference vs sell now: {sdResult.difference_vs_sell_now ?? '—'}</p>
            <p className="text-xs text-[#4F7360]">{sdResult.scenario_note}</p>
            <p className="text-xs text-[#4F7360]">{sdResult.assumptions.join(' ')}</p>
            <p className="text-xs text-[#4F7360]">{sdResult.disclaimer}</p>
          </div>
        )}
      </div>

      {/* Storage monitoring */}
      <div className="bg-white p-5 rounded-2xl border border-[#DDE8E1] space-y-3">
        <h3 className="font-bold text-sm text-[#0D472B]">Storage monitoring (records)</h3>
        <div className="grid gap-3 md:grid-cols-4">
          <div>
            <label className="text-xs font-medium text-[#4F7360]">Crop</label>
            <select className="w-full border rounded px-2 py-1 text-sm" value={srCrop} onChange={(e) => setSrCrop(e.target.value)}>
              <option value="crop_tomato">Tomato</option>
              <option value="crop_onion">Onion</option>
              <option value="crop_potato">Potato</option>
              <option value="crop_wheat">Wheat</option>
            </select>
          </div>
          <div>
            <label className="text-xs font-medium text-[#4F7360]">Quantity (kg)</label>
            <input className="w-full border rounded px-2 py-1 text-sm" value={srQty} onChange={(e) => setSrQty(e.target.value)} type="number" />
          </div>
          <div>
            <label className="text-xs font-medium text-[#4F7360]">Start date</label>
            <input className="w-full border rounded px-2 py-1 text-sm" value={srStart} onChange={(e) => setSrStart(e.target.value)} type="date" />
          </div>
          <div>
            <label className="text-xs font-medium text-[#4F7360]">Facility</label>
            <input className="w-full border rounded px-2 py-1 text-sm" value={srFacility} onChange={(e) => setSrFacility(e.target.value)} />
          </div>
        </div>
        <button onClick={createStorageRec} className="mt-2 px-4 py-2 bg-[#0D472B] text-white text-sm font-bold rounded-xl hover:bg-[#0A3A23] transition-all">
          Create storage record
        </button>
        {srError && <p className="text-xs text-red-600">{srError}</p>}
        {storageRecords.length > 0 && (
          <div className="mt-3 space-y-2">
            {storageRecords.map((r) => (
              <div key={r.id} data-testid="storage-record" data-record-id={r.id} className="border border-[#DDE8E1] rounded-xl p-3 text-xs">
                <p className="font-medium">{r.record_code} — {r.crop_id} — {r.quantity_kg} kg — {r.status}</p>
                <p className="text-[#4F7360]">Start: {r.storage_start_date} · Facility: {r.storage_facility || '—'}</p>
              </div>
            ))}
            <div className="flex items-center justify-between text-[11px] text-[#4F7360]">
              <span>
                Showing {storageRecords.length} of {storageTotal} storage record{storageTotal === 1 ? '' : 's'}
              </span>
              {storageRecords.length < storageTotal && (
                <button
                  type="button"
                  onClick={() => void loadStorageRecords(storagePage + 1, true)}
                  disabled={storageLoading}
                  className="px-3 py-1 rounded-lg border border-[#CFE3D6] text-[#0D472B] font-bold disabled:opacity-50"
                >
                  {storageLoading ? 'Loading…' : 'Load more'}
                </button>
              )}
            </div>
          </div>
        )}
      </div>

    </div>
  );
};

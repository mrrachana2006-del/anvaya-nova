import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  BadgeCheck,
  Building2,
  CheckCircle2,
  Compass,
  Download,
  Filter,
  Handshake,
  MapPin,
  MessageSquare,
  Phone,
  RefreshCw,
  Search,
  Send,
  SlidersHorizontal,
  Sparkles,
  Store,
  X,
  XCircle,
} from 'lucide-react';
import { useAuth } from '../lib/auth';
import { ProvenanceInfo } from '../components/common/ProvenanceInfo';
import { api } from '../lib/apiClient';
import {
  INDUSTRY_CATEGORY_OPTIONS,
  Industry,
  IndustryRequirement,
  ListingMatchResult,
  MatchResult,
  MatchSort,
  RequirementHistoryEvent,
  VerificationEvent,
  canCloseRequirement,
  canEditRequirement,
  canPauseRequirement,
  canPublishRequirementStatus,
  canResumeRequirement,
  canSubmitForReview,
  categoryLabel,
  factorStatusLabel,
  factorStatusTone,
  filterListingMatches,
  filterMatches,
  formatDistanceKm,
  formatPricePerKg,
  formatPriceRange,
  formatQuantityRange,
  formatTotalQuantity,
  formatValidity,
  gradeList,
  isVerified,
  matchStatusLabel,
  matchStatusTone,
  qualitySourceLabel,
  requirementIsLive,
  requirementStatusLabel,
  requirementStatusTone,
  sortListingMatches,
  sortMatches,
  sortMatchesBy,
  verificationLabel,
  verificationTone,
  workflowStateLabel,
  workflowStateTone,
} from '../lib/industries';
import {
  ENQUIRY_DISCLAIMER,
  ENQUIRY_STATUS_OPTIONS,
  Enquiry,
  EnquiryEvent,
  canAcceptEnquiry,
  canProvideEnquiryInformation,
  canRejectEnquiry,
  canRequestEnquiryInformation,
  canRespondToEnquiry,
  canReviewEnquiry,
  canWithdrawEnquiry,
  enquiryActorLabel,
  enquiryEventLabel,
  enquiryStatusLabel,
  enquiryStatusTone,
  isEnquiryTerminal,
} from '../lib/enquiries';
import {
  acceptEnquiry,
  createEnquiry,
  getEnquiryHistory,
  listIncomingEnquiries,
  listMyEnquiries,
  provideEnquiryInformation,
  rejectEnquiry,
  requestEnquiryInformation,
  respondToEnquiry,
  reviewEnquiry,
  withdrawEnquiry,
} from '../services/enquiriesApi';
import {
  closeRequirement,
  createRequirement,
  getIndustryVerificationHistory,
  getRequirementHistory,
  listIndustries,
  listMyIndustries,
  listPendingIndustries,
  matchListing,
  matchRequirement,
  pauseRequirement,
  publishRequirement,
  resumeRequirement,
  submitIndustryForReview,
  updateIndustry,
  updateRequirement,
  verifyIndustry,
} from '../services/industriesApi';
import { getCrops, CropSummary } from '../services/api';
import { ProduceListing } from '../data/types';
import {
  Button,
  Card,
  Checkbox,
  EmptyState,
  ErrorState,
  Field,
  Input,
  LoadingState,
  Notice,
  PageHeader,
  ProvenanceBadge,
  SectionCard,
  Select,
  StatCard,
  StatusBadge,
  Tabs,
  Textarea,
} from '../components/ui';
import { Modal } from '../components/common/Modal';
import { ROUTES } from '../app/paths';
import { debounce } from '../lib/utils';

type TabId = 'discover' | 'match' | 'mine' | 'verify' | 'enquiries';

type EnquiryActionMode =
  | 'create'
  | 'review'
  | 'respond'
  | 'request-information'
  | 'accept'
  | 'reject'
  | 'withdraw'
  | 'information';

interface EnquiryActionState {
  mode: EnquiryActionMode;
  enquiry?: Enquiry;
  listingCode?: string;
  requirementId?: number;
  industryName?: string;
}

interface EnquiryActionCopy {
  title: string;
  description: string;
  submitLabel: string;
  reason: boolean;
  message: boolean;
  important: boolean;
}

const ENQUIRY_ACTION_COPY: Record<EnquiryActionMode, EnquiryActionCopy> = {
  create: {
    title: 'Send enquiry',
    description:
      'This sends a message about one of your published listings to the industry that owns the procurement requirement. It is not a purchase offer.',
    submitLabel: 'Send enquiry',
    reason: false,
    message: true,
    important: false,
  },
  review: {
    title: 'Start reviewing this enquiry',
    description: 'The farmer will see that the industry has opened the enquiry for review.',
    submitLabel: 'Start review',
    reason: false,
    message: false,
    important: false,
  },
  respond: {
    title: 'Respond to the farmer',
    description: 'Your response is recorded in the enquiry history. It does not change the status.',
    submitLabel: 'Send response',
    reason: false,
    message: true,
    important: false,
  },
  'request-information': {
    title: 'Request more information',
    description:
      'Explain exactly what the farmer must provide. A reason is required and the enquiry waits for their response.',
    submitLabel: 'Request information',
    reason: true,
    message: false,
    important: false,
  },
  accept: {
    title: 'Accept this enquiry',
    description:
      'Acceptance revalidates the listing, requirement and matching eligibility first. It records buyer interest only — it is not a purchase or agreement.',
    submitLabel: 'Accept enquiry',
    reason: false,
    message: true,
    important: true,
  },
  reject: {
    title: 'Reject this enquiry',
    description:
      'Rejection is final. A reason is required and is shown to the farmer in the enquiry history.',
    submitLabel: 'Reject enquiry',
    reason: true,
    message: false,
    important: true,
  },
  withdraw: {
    title: 'Withdraw this enquiry',
    description:
      'Withdrawal is final. You can send a new enquiry for the same listing and requirement later if it is still eligible.',
    submitLabel: 'Withdraw enquiry',
    reason: false,
    message: true,
    important: true,
  },
  information: {
    title: 'Provide the requested information',
    description: 'Your answer returns the enquiry to the industry for review.',
    submitLabel: 'Submit information',
    reason: false,
    message: true,
    important: false,
  },
};

const STATUS_CLASSES: Record<string, string> = {
  success: 'bg-[#DCFCE7] text-[#15803D] border-[#C2ECCF]',
  warning: 'bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]',
  danger: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
  info: 'bg-[#E0F2FE] text-[#075985] border-[#BAE6FD]',
  neutral: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]',
};

const Chip: React.FC<{ tone: string; children: React.ReactNode; onRemove?: () => void }> = ({
  tone,
  children,
  onRemove,
}) => (
  <span
    className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-bold ${
      STATUS_CLASSES[tone] ?? STATUS_CLASSES.neutral
    }`}
  >
    {children}
    {onRemove && (
      <button type="button" onClick={onRemove} className="ml-1 hover:opacity-70">
        <X className="h-2.5 w-2.5" />
      </button>
    )}
  </span>
);

const errorMessage = (error: unknown): string => {
  if (error instanceof Error && error.message) return error.message;
  return 'The request could not be completed.';
};

interface IndustryFormState {
  industry_name: string;
  category: string;
  description: string;
  address_line: string;
  city: string;
  state: string;
  district: string;
  pin_code: string;
  latitude: string;
  longitude: string;
  annual_capacity_mt: string;
  contact_person: string;
  contact_phone: string;
  contact_email: string;
  website: string;
  acceptable_defects: string;
  processing_purpose: string;
  pickup_available: string;
}

const emptyIndustryForm = (industry?: Industry): IndustryFormState => ({
  industry_name: industry?.industry_name ?? '',
  category: industry?.category ?? 'food_processing',
  description: industry?.description ?? '',
  address_line: industry?.address_line ?? '',
  city: industry?.city ?? '',
  state: industry?.state ?? '',
  district: industry?.district ?? '',
  pin_code: industry?.pin_code ?? '',
  latitude: industry?.latitude != null ? String(industry.latitude) : '',
  longitude: industry?.longitude != null ? String(industry.longitude) : '',
  annual_capacity_mt: industry?.annual_capacity_mt != null ? String(industry.annual_capacity_mt) : '',
  contact_person: industry?.contact_person ?? '',
  contact_phone: industry?.contact_phone ?? '',
  contact_email: industry?.contact_email ?? '',
  website: industry?.website ?? '',
  acceptable_defects: industry?.acceptable_defects ?? '',
  processing_purpose: industry?.processing_purpose ?? '',
  pickup_available: industry?.pickup_available == null ? '' : industry.pickup_available ? 'yes' : 'no',
});

interface RequirementFormState {
  crop_id: string;
  variety: string;
  required_grades: string;
  min_freshness_pct: string;
  title: string;
  total_quantity_kg: string;
  min_quantity_kg: string;
  max_quantity_kg: string;
  offered_price_per_kg: string;
  min_price_per_kg: string;
  max_price_per_kg: string;
  price_type: 'indicative' | 'confirmed';
  status: 'draft' | 'published';
  collection_location: string;
  quality_requirements: string;
  moisture_max_pct: string;
  preferred_state: string;
  preferred_district: string;
  max_distance_km: string;
  processing_purpose: string;
  valid_from: string;
  valid_to: string;
}

const emptyRequirementForm = (requirement?: IndustryRequirement): RequirementFormState => ({
  crop_id: requirement?.crop_id ?? '',
  variety: requirement?.variety ?? '',
  required_grades: requirement?.required_grades ?? 'A,B',
  min_freshness_pct: requirement?.min_freshness_pct != null ? String(requirement.min_freshness_pct) : '',
  title: requirement?.title ?? '',
  total_quantity_kg: requirement?.total_quantity_kg != null ? String(requirement.total_quantity_kg) : '',
  min_quantity_kg: requirement?.min_quantity_kg != null ? String(requirement.min_quantity_kg) : '',
  max_quantity_kg: requirement?.max_quantity_kg != null ? String(requirement.max_quantity_kg) : '',
  offered_price_per_kg: requirement?.offered_price_per_kg != null ? String(requirement.offered_price_per_kg) : '',
  min_price_per_kg: requirement?.min_price_per_kg != null ? String(requirement.min_price_per_kg) : '',
  max_price_per_kg: requirement?.max_price_per_kg != null ? String(requirement.max_price_per_kg) : '',
  price_type: requirement?.price_type === 'confirmed' ? 'confirmed' : 'indicative',
  status: requirement?.status === 'draft' ? 'draft' : 'published',
  collection_location: requirement?.collection_location ?? '',
  quality_requirements: requirement?.quality_requirements ?? '',
  moisture_max_pct: requirement?.moisture_max_pct != null ? String(requirement.moisture_max_pct) : '',
  preferred_state: requirement?.preferred_state ?? '',
  preferred_district: requirement?.preferred_district ?? '',
  max_distance_km: requirement?.max_distance_km != null ? String(requirement.max_distance_km) : '',
  processing_purpose: requirement?.processing_purpose ?? '',
  valid_from: requirement?.valid_from ?? '',
  valid_to: requirement?.valid_to ?? '',
});

const numberOrNull = (value: string): number | null => {
  if (!value.trim()) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
};

const textOrNull = (value: string): string | null => (value.trim() ? value.trim() : null);

export const IndustryConnectPage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const role = user?.role;

  const tabs = useMemo(() => {
    const items = [
      { id: 'discover', label: 'Discover industries', badge: undefined as React.ReactNode },
      { id: 'match', label: 'Match my produce', badge: undefined as React.ReactNode },
    ];
    if (role === 'buyer' || role === 'admin') {
      items.push({ id: 'mine', label: 'My industry', badge: undefined });
    }
    if (role === 'admin') {
      items.push({ id: 'verify', label: 'Verification queue', badge: undefined });
    }
    if (role === 'farmer' || role === 'buyer' || role === 'admin') {
      items.push({
        id: 'enquiries',
        label:
          role === 'farmer'
            ? 'My enquiries'
            : role === 'admin'
              ? 'All enquiries'
              : 'Incoming enquiries',
        badge: undefined,
      });
    }
    return items;
  }, [role]);

  const [tab, setTab] = useState<TabId>('discover');
  const [crops, setCrops] = useState<CropSummary[]>([]);
  const [notice, setNotice] = useState<{ kind: 'success' | 'error'; text: string } | null>(null);

  // Directory state
  const [industries, setIndustries] = useState<Industry[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(12);
  const [totalPages, setTotalPages] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [searchDebounced, setSearchDebounced] = useState('');
  const [cropFilter, setCropFilter] = useState('');
  const [stateFilter, setStateFilter] = useState('');
  const [districtFilter, setDistrictFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [sortBy, setSortBy] = useState<'name' | 'state' | 'category'>('name');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');

  // Matching state
  const [listings, setListings] = useState<ProduceListing[]>([]);
  const [listingCode, setListingCode] = useState('');
  const [matches, setMatches] = useState<MatchResult[]>([]);
  const [matchLoading, setMatchLoading] = useState(false);
  const [matchError, setMatchError] = useState<string | null>(null);
  const [matchRan, setMatchRan] = useState(false);
  const [expandedMatch, setExpandedMatch] = useState<number | null>(null);
  const [matchSort, setMatchSort] = useState<MatchSort>('score');
  const [matchEligibleOnly, setMatchEligibleOnly] = useState(false);
  const [matchMinScore, setMatchMinScore] = useState('');

  // Industry-side requirement -> listing matching
  const [listingMatchTarget, setListingMatchTarget] = useState<IndustryRequirement | null>(null);
  const [listingMatchItems, setListingMatchItems] = useState<ListingMatchResult[]>([]);
  const [listingMatchLoading, setListingMatchLoading] = useState(false);
  const [listingMatchError, setListingMatchError] = useState<string | null>(null);
  const [listingMatchSort, setListingMatchSort] = useState<MatchSort>('score');
  const [listingMatchFilters, setListingMatchFilters] = useState({
    state: '',
    district: '',
    grade: '',
    minQuantityKg: '',
    minScore: '',
  });
  const [expandedListingMatch, setExpandedListingMatch] = useState<number | null>(null);

  // Owner state
  const [myIndustries, setMyIndustries] = useState<Industry[]>([]);
  const [mineLoading, setMineLoading] = useState(false);
  const [mineError, setMineError] = useState<string | null>(null);
  const [industryForm, setIndustryForm] = useState<IndustryFormState | null>(null);
  const [editingIndustry, setEditingIndustry] = useState<Industry | null>(null);
  const [savingIndustry, setSavingIndustry] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [requirementTarget, setRequirementTarget] = useState<Industry | null>(null);
  const [editingRequirement, setEditingRequirement] = useState<IndustryRequirement | null>(null);
  const [requirementForm, setRequirementForm] = useState<RequirementFormState | null>(null);
  const [savingRequirement, setSavingRequirement] = useState(false);
  const [requirementActionId, setRequirementActionId] = useState<number | null>(null);
  const [requirementHistoryTarget, setRequirementHistoryTarget] = useState<IndustryRequirement | null>(null);
  const [requirementHistory, setRequirementHistory] = useState<RequirementHistoryEvent[]>([]);
  const [requirementHistoryLoading, setRequirementHistoryLoading] = useState(false);
  const [requirementHistoryError, setRequirementHistoryError] = useState<string | null>(null);

  // Admin state
  const [pending, setPending] = useState<Industry[]>([]);
  const [pendingLoading, setPendingLoading] = useState(false);
  const [pendingError, setPendingError] = useState<string | null>(null);
  const [submittingReviewId, setSubmittingReviewId] = useState<number | null>(null);
  const [decisionTarget, setDecisionTarget] = useState<Industry | null>(null);
  const [decisionApproved, setDecisionApproved] = useState(true);
  const [decisionForm, setDecisionForm] = useState({
    reason: '',
    evidence_type: 'registry_certificate',
    evidence_reference: '',
    notes: '',
  });
  const [savingDecision, setSavingDecision] = useState(false);
  const [historyTarget, setHistoryTarget] = useState<Industry | null>(null);
  const [historyItems, setHistoryItems] = useState<VerificationEvent[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);

  // Enquiry state (Stage 6.5)
  const [enquiries, setEnquiries] = useState<Enquiry[]>([]);
  const [enquiryCounts, setEnquiryCounts] = useState<Record<string, number>>({});
  const [enquiryLoading, setEnquiryLoading] = useState(false);
  const [enquiryError, setEnquiryError] = useState<string | null>(null);
  const [enquiryStatusFilter, setEnquiryStatusFilter] = useState('');
  const [enquiryCropFilter, setEnquiryCropFilter] = useState('');
  const [enquiryAction, setEnquiryAction] = useState<EnquiryActionState | null>(null);
  const [enquiryMessage, setEnquiryMessage] = useState('');
  const [enquiryReason, setEnquiryReason] = useState('');
  const [enquiryConfirmed, setEnquiryConfirmed] = useState(false);
  const [enquirySaving, setEnquirySaving] = useState(false);
  const [enquiryFormError, setEnquiryFormError] = useState<string | null>(null);
  const [enquiryHistoryTarget, setEnquiryHistoryTarget] = useState<Enquiry | null>(null);
  const [enquiryHistory, setEnquiryHistory] = useState<EnquiryEvent[]>([]);
  const [enquiryHistoryLoading, setEnquiryHistoryLoading] = useState(false);
  const [enquiryHistoryError, setEnquiryHistoryError] = useState<string | null>(null);

  const cropLabel = useCallback(
    (cropId: string) => crops.find((crop) => crop.crop_id === cropId)?.common_name ?? cropId,
    [crops],
  );

  // Debounced search handler
  const debouncedSearch = useMemo(
    () => debounce((value: string) => {
      setSearchDebounced(value);
      setPage(1);
    }, 300),
    []
  );

  // Debounced filter handler
  const debouncedFilters = useMemo(
    () => debounce(() => {
      setPage(1);
    }, 300),
    []
  );

  // Directory filters that trigger debounced reload
  const handleCropFilterChange = useCallback((value: string) => {
    setCropFilter(value);
    debouncedFilters();
  }, [debouncedFilters]);

  const handleStateFilterChange = useCallback((value: string) => {
    setStateFilter(value);
    setDistrictFilter('');
    debouncedFilters();
  }, [debouncedFilters]);

  const handleDistrictFilterChange = useCallback((value: string) => {
    setDistrictFilter(value);
    debouncedFilters();
  }, [debouncedFilters]);

  const handleCategoryFilterChange = useCallback((value: string) => {
    setCategoryFilter(value);
    debouncedFilters();
  }, [debouncedFilters]);

  const handleVerifiedOnlyChange = useCallback((value: boolean) => {
    setVerifiedOnly(value);
    debouncedFilters();
  }, [debouncedFilters]);

  const handleSearchChange = useCallback((value: string) => {
    setSearch(value);
    debouncedSearch(value);
  }, [debouncedSearch]);

  const clearAllFilters = useCallback(() => {
    setSearch('');
    setSearchDebounced('');
    setCropFilter('');
    setStateFilter('');
    setDistrictFilter('');
    setCategoryFilter('');
    setVerifiedOnly(false);
    setPage(1);
  }, []);

  const hasActiveFilters = cropFilter || stateFilter || districtFilter || categoryFilter || verifiedOnly || searchDebounced;

  // Derived: district options based on selected state
  const districtOptions = useMemo(() => {
    if (!stateFilter) return [] as string[];
    const districts = new Set<string>(
      industries
        .filter((i) => i.state?.toLowerCase() === stateFilter.toLowerCase())
        .map((i) => i.district)
        .filter((d): d is string => Boolean(d))
    );
    return Array.from(districts).sort();
  }, [industries, stateFilter]);

  const loadDirectory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await listIndustries({
        crop_id: cropFilter || undefined,
        state: stateFilter || undefined,
        district: districtFilter || undefined,
        category: categoryFilter || undefined,
        verified_only: verifiedOnly,
        search: searchDebounced || undefined,
        page,
        page_size: pageSize,
      });
      setIndustries(response.items ?? []);
      setTotal(response.total ?? 0);
      setTotalPages(Math.ceil((response.total ?? 0) / pageSize));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [cropFilter, stateFilter, districtFilter, categoryFilter, verifiedOnly, searchDebounced, page, pageSize]);

  useEffect(() => {
    void loadDirectory();
  }, [loadDirectory]);

  useEffect(() => {
    getCrops()
      .then((response) => setCrops(response.crops ?? []))
      .catch(() => setCrops([]));
  }, []);

  useEffect(() => {
    if (role !== 'farmer') return;
    api
      .get<{ total: number; items: ProduceListing[] }>('/listings/mine', { page_size: 50 })
      .then((response) => setListings(response.items ?? []))
      .catch(() => setListings([]));
  }, [role]);

  const loadEnquiries = useCallback(async () => {
    if (role !== 'farmer' && role !== 'buyer' && role !== 'admin') return;
    setEnquiryLoading(true);
    setEnquiryError(null);
    try {
      const query = {
        status: enquiryStatusFilter || undefined,
        crop_id: enquiryCropFilter || undefined,
        page_size: 100,
      };
      const response =
        role === 'farmer'
          ? await listMyEnquiries(query)
          : await listIncomingEnquiries(query);
      setEnquiries(response.items ?? []);
      setEnquiryCounts(response.status_counts ?? {});
    } catch (err) {
      setEnquiryError(errorMessage(err));
    } finally {
      setEnquiryLoading(false);
    }
  }, [role, enquiryStatusFilter, enquiryCropFilter]);

  useEffect(() => {
    if (tab === 'enquiries') void loadEnquiries();
  }, [tab, loadEnquiries]);

  const openEnquiryAction = (
    mode: EnquiryActionMode,
    options: {
      enquiry?: Enquiry;
      listingCode?: string;
      requirementId?: number;
      industryName?: string;
    } = {},
  ) => {
    setEnquiryAction({ mode, ...options });
    setEnquiryMessage('');
    setEnquiryReason('');
    setEnquiryConfirmed(false);
    setEnquiryFormError(null);
  };

  const mergeEnquiry = (updated: Enquiry) => {
    setEnquiries((current) =>
      current.map((item) => (item.id === updated.id ? updated : item)),
    );
  };

  const submitEnquiryAction = async () => {
    const action = enquiryAction;
    if (!action) return;
    const mode = action.mode;
    const reason = enquiryReason.trim();
    const message = enquiryMessage.trim();

    if (['request-information', 'reject'].includes(mode) && !reason) {
      setEnquiryFormError(
        mode === 'reject' ? 'A reason is required to reject an enquiry.' : 'Explain what information is needed.',
      );
      return;
    }
    if (['respond', 'information'].includes(mode) && !message) {
      setEnquiryFormError(
        mode === 'information'
          ? 'Enter the information the industry requested.'
          : 'A response message is required.',
      );
      return;
    }
    if (mode === 'create' && (!action.listingCode || !action.requirementId)) {
      setEnquiryFormError('Choose an eligible match before sending an enquiry.');
      return;
    }
    if (ENQUIRY_ACTION_COPY[mode].important && !enquiryConfirmed) {
      setEnquiryFormError('Confirm that you understand this action before continuing.');
      return;
    }

    setEnquirySaving(true);
    setEnquiryFormError(null);
    try {
      let updated: Enquiry | null = null;
      if (mode === 'create') {
        updated = await createEnquiry({
          listing_code: action.listingCode as string,
          requirement_id: action.requirementId as number,
          message: message || null,
        });
      } else if (action.enquiry) {
        const enquiryId = action.enquiry.id;
        const expectedVersion = action.enquiry.version;
        if (mode === 'review') {
          updated = await reviewEnquiry(enquiryId, { expected_version: expectedVersion });
        } else if (mode === 'respond') {
          updated = await respondToEnquiry(enquiryId, {
            message,
            expected_version: expectedVersion,
          });
        } else if (mode === 'request-information') {
          updated = await requestEnquiryInformation(enquiryId, {
            reason,
            expected_version: expectedVersion,
          });
        } else if (mode === 'accept') {
          updated = await acceptEnquiry(enquiryId, {
            message: message || null,
            expected_version: expectedVersion,
          });
        } else if (mode === 'reject') {
          updated = await rejectEnquiry(enquiryId, {
            reason,
            expected_version: expectedVersion,
          });
        } else if (mode === 'withdraw') {
          updated = await withdrawEnquiry(enquiryId, {
            message: message || null,
            expected_version: expectedVersion,
          });
        } else if (mode === 'information') {
          updated = await provideEnquiryInformation(enquiryId, {
            message,
            expected_version: expectedVersion,
          });
        }
      }

      if (updated) mergeEnquiry(updated);
      const notices: Record<EnquiryActionMode, string> = {
        create: 'Enquiry sent. The industry can now review it.',
        review: 'Review started. The farmer can see the new status.',
        respond: 'Response recorded in the enquiry history.',
        'request-information':
          'Information requested. The enquiry now waits for the farmer.',
        accept:
          'Enquiry accepted. This records buyer interest only — it is not a purchase, agreement or committed quantity.',
        reject: 'Enquiry rejected. The reason was added to the history.',
        withdraw: 'Enquiry withdrawn. The history was preserved.',
        information:
          'Information submitted. The enquiry is back under industry review.',
      };
      setNotice({ kind: 'success', text: notices[mode] });
      setEnquiryAction(null);
      setEnquiryMessage('');
      setEnquiryReason('');
      setEnquiryConfirmed(false);
      if (mode === 'create') void loadEnquiries();
    } catch (err) {
      setEnquiryFormError(errorMessage(err));
    } finally {
      setEnquirySaving(false);
    }
  };

  const openEnquiryHistory = async (enquiry: Enquiry) => {
    setEnquiryHistoryTarget(enquiry);
    setEnquiryHistory([]);
    setEnquiryHistoryError(null);
    setEnquiryHistoryLoading(true);
    try {
      const response = await getEnquiryHistory(enquiry.id);
      setEnquiryHistory(response.items ?? []);
    } catch (err) {
      setEnquiryHistoryError(errorMessage(err));
    } finally {
      setEnquiryHistoryLoading(false);
    }
  };

  const loadMine = useCallback(async () => {
    if (role !== 'buyer' && role !== 'admin') return;
    setMineLoading(true);
    setMineError(null);
    try {
      setMyIndustries(await listMyIndustries());
    } catch (err) {
      setMineError(errorMessage(err));
    } finally {
      setMineLoading(false);
    }
  }, [role]);

  useEffect(() => {
    if (tab === 'mine') void loadMine();
  }, [tab, loadMine]);

  const loadPending = useCallback(async () => {
    if (role !== 'admin') return;
    setPendingLoading(true);
    setPendingError(null);
    try {
      setPending(await listPendingIndustries());
    } catch (err) {
      setPendingError(errorMessage(err));
    } finally {
      setPendingLoading(false);
    }
  }, [role]);

  useEffect(() => {
    if (tab === 'verify') void loadPending();
  }, [tab, loadPending]);

  const runMatch = async () => {
    if (!listingCode) return;
    setMatchLoading(true);
    setMatchError(null);
    setNotice(null);
    try {
      const results = await matchListing(listingCode);
      setMatches(sortMatches(results));
      setMatchRan(true);
    } catch (err) {
      setMatchError(errorMessage(err));
      setMatches([]);
    } finally {
      setMatchLoading(false);
    }
  };

  const openListingMatches = async (requirement: IndustryRequirement) => {
    setListingMatchTarget(requirement);
    setListingMatchItems([]);
    setListingMatchError(null);
    setExpandedListingMatch(null);
    setListingMatchLoading(true);
    try {
      const response = await matchRequirement(requirement.id, {
        sort_by: listingMatchSort,
      });
      setListingMatchItems(response.items ?? []);
    } catch (err) {
      setListingMatchError(errorMessage(err));
    } finally {
      setListingMatchLoading(false);
    }
  };

  const saveIndustry = async () => {
    if (!industryForm) return;
    setSavingIndustry(true);
    setFormError(null);
    const payload = {
      industry_name: industryForm.industry_name.trim(),
      category: industryForm.category,
      description: textOrNull(industryForm.description),
      address_line: textOrNull(industryForm.address_line),
      city: textOrNull(industryForm.city),
      state: textOrNull(industryForm.state),
      district: textOrNull(industryForm.district),
      pin_code: textOrNull(industryForm.pin_code),
      latitude: numberOrNull(industryForm.latitude),
      longitude: numberOrNull(industryForm.longitude),
      annual_capacity_mt: numberOrNull(industryForm.annual_capacity_mt),
      contact_person: textOrNull(industryForm.contact_person),
      contact_phone: textOrNull(industryForm.contact_phone),
      contact_email: textOrNull(industryForm.contact_email),
      website: textOrNull(industryForm.website),
      acceptable_defects: textOrNull(industryForm.acceptable_defects),
      processing_purpose: textOrNull(industryForm.processing_purpose),
      pickup_available:
        industryForm.pickup_available === '' ? null : industryForm.pickup_available === 'yes',
    };
    try {
      if (!payload.industry_name) throw new Error('Industry name is required.');
      await updateIndustry(editingIndustry!.id, payload);
      setIndustryForm(null);
      setEditingIndustry(null);
      setNotice({ kind: 'success', text: 'Industry profile updated.' });
      await loadMine();
      await loadDirectory();
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSavingIndustry(false);
    }
  };

  const saveRequirement = async () => {
    if (!requirementForm || !requirementTarget) return;
    setSavingRequirement(true);
    setFormError(null);
    const payload = {
      crop_id: requirementForm.crop_id,
      variety: textOrNull(requirementForm.variety),
      required_grades: requirementForm.required_grades.trim().toUpperCase() || 'A,B',
      min_freshness_pct: numberOrNull(requirementForm.min_freshness_pct),
      title: textOrNull(requirementForm.title),
      total_quantity_kg: numberOrNull(requirementForm.total_quantity_kg),
      min_quantity_kg: numberOrNull(requirementForm.min_quantity_kg) ?? 0,
      max_quantity_kg: numberOrNull(requirementForm.max_quantity_kg),
      offered_price_per_kg: numberOrNull(requirementForm.offered_price_per_kg),
      min_price_per_kg: numberOrNull(requirementForm.min_price_per_kg),
      max_price_per_kg: numberOrNull(requirementForm.max_price_per_kg),
      price_type: requirementForm.price_type,
      collection_location: textOrNull(requirementForm.collection_location),
      quality_requirements: textOrNull(requirementForm.quality_requirements),
      moisture_max_pct: numberOrNull(requirementForm.moisture_max_pct),
      preferred_state: textOrNull(requirementForm.preferred_state),
      preferred_district: textOrNull(requirementForm.preferred_district),
      max_distance_km: numberOrNull(requirementForm.max_distance_km),
      processing_purpose: textOrNull(requirementForm.processing_purpose),
      valid_from: textOrNull(requirementForm.valid_from),
      valid_to: textOrNull(requirementForm.valid_to),
    };
    try {
      if (!payload.crop_id) throw new Error('Select a crop for the requirement.');
      if (payload.min_quantity_kg < 0) throw new Error('Minimum quantity cannot be negative.');
      if (payload.max_quantity_kg != null && payload.max_quantity_kg < payload.min_quantity_kg) {
        throw new Error('Maximum quantity cannot be below the minimum quantity.');
      }
      if (payload.total_quantity_kg != null && payload.total_quantity_kg <= 0) {
        throw new Error('Total required quantity must be greater than zero.');
      }
      if (payload.min_price_per_kg != null && payload.max_price_per_kg != null && payload.max_price_per_kg < payload.min_price_per_kg) {
        throw new Error('Maximum price cannot be below the minimum price.');
      }
      if (editingRequirement) {
        await updateRequirement(editingRequirement.id, {
          ...payload,
          expected_version: editingRequirement.version,
        });
      } else {
        await createRequirement(requirementTarget.id, {
          ...payload,
          status: requirementForm.status,
        });
      }
      const draft = !editingRequirement && requirementForm.status === 'draft';
      setRequirementForm(null);
      setEditingRequirement(null);
      setRequirementTarget(null);
      setNotice({
        kind: 'success',
        text: draft ? 'Procurement requirement saved as a draft.' : 'Procurement requirement saved.',
      });
      await loadMine();
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSavingRequirement(false);
    }
  };

  const transitionRequirement = async (
    requirement: IndustryRequirement,
    action: 'publish' | 'pause' | 'resume' | 'close',
  ) => {
    setNotice(null);
    setRequirementActionId(requirement.id);
    try {
      const payload = { expected_version: requirement.version };
      if (action === 'publish') await publishRequirement(requirement.id, payload);
      if (action === 'pause') await pauseRequirement(requirement.id, payload);
      if (action === 'resume') await resumeRequirement(requirement.id, payload);
      if (action === 'close') await closeRequirement(requirement.id, payload);
      const labels: Record<typeof action, string> = {
        publish: 'Requirement published.',
        pause: 'Requirement paused.',
        resume: 'Requirement resumed.',
        close: 'Requirement closed.',
      };
      setNotice({ kind: 'success', text: labels[action] });
      await loadMine();
    } catch (err) {
      setNotice({ kind: 'error', text: errorMessage(err) });
    } finally {
      setRequirementActionId(null);
    }
  };

  const openRequirementHistory = async (requirement: IndustryRequirement) => {
    setRequirementHistoryTarget(requirement);
    setRequirementHistory([]);
    setRequirementHistoryError(null);
    setRequirementHistoryLoading(true);
    try {
      const response = await getRequirementHistory(requirement.id);
      setRequirementHistory(response.items ?? []);
    } catch (err) {
      setRequirementHistoryError(errorMessage(err));
    } finally {
      setRequirementHistoryLoading(false);
    }
  };

  const retireRequirement = async (requirement: IndustryRequirement) => {
    await transitionRequirement(requirement, 'close');
  };

  const openDecision = (industry: Industry, approved: boolean) => {
    setDecisionTarget(industry);
    setDecisionApproved(approved);
    setDecisionForm({
      reason: '',
      evidence_type: 'registry_certificate',
      evidence_reference: '',
      notes: '',
    });
    setNotice(null);
  };

  const submitDecision = async () => {
    if (!decisionTarget) return;
    if (decisionApproved && !decisionForm.evidence_reference.trim()) {
      setNotice({ kind: 'error', text: 'Record the verification evidence reference before approving.' });
      return;
    }
    if (!decisionApproved && !decisionForm.reason.trim()) {
      setNotice({ kind: 'error', text: 'A rejection reason is required.' });
      return;
    }
    setSavingDecision(true);
    setNotice(null);
    try {
      await verifyIndustry(decisionTarget.id, decisionApproved, {
        reason: decisionForm.reason.trim() || null,
        evidence_type: decisionApproved ? decisionForm.evidence_type : null,
        evidence_reference: decisionApproved ? decisionForm.evidence_reference.trim() : null,
        notes: decisionForm.notes.trim() || null,
      });
      setNotice({
        kind: 'success',
        text: decisionApproved ? 'Industry verified.' : 'Industry rejected.',
      });
      setDecisionTarget(null);
      await loadPending();
      await loadDirectory();
    } catch (err) {
      setNotice({ kind: 'error', text: errorMessage(err) });
    } finally {
      setSavingDecision(false);
    }
  };

  const submitForReview = async (industry: Industry) => {
    setSubmittingReviewId(industry.id);
    setNotice(null);
    try {
      await submitIndustryForReview(industry.id);
      setNotice({ kind: 'success', text: 'Registration submitted for administrator review.' });
      await loadMine();
      await loadPending();
      await loadDirectory();
    } catch (err) {
      setNotice({ kind: 'error', text: errorMessage(err) });
    } finally {
      setSubmittingReviewId(null);
    }
  };

  const openHistory = async (industry: Industry) => {
    setHistoryTarget(industry);
    setHistoryItems([]);
    setHistoryError(null);
    setHistoryLoading(true);
    try {
      const history = await getIndustryVerificationHistory(industry.id);
      setHistoryItems(history.items ?? []);
    } catch (err) {
      setHistoryError(errorMessage(err));
    } finally {
      setHistoryLoading(false);
    }
  };

  const cropOptions = useMemo(
    () => crops.map((crop) => ({ value: crop.crop_id, label: crop.common_name })),
    [crops],
  );

  const matchedCount = matches.filter((item) => item.match_status === 'matched').length;
  const partialCount = matches.filter((item) => item.match_status === 'partial').length;

  const visibleMatches = useMemo(
    () =>
      sortMatchesBy(
        filterMatches(matches, {
          eligibleOnly: matchEligibleOnly,
          minScore: matchMinScore === '' ? null : Number(matchMinScore),
        }),
        matchSort,
      ),
    [matches, matchEligibleOnly, matchMinScore, matchSort],
  );

  const visibleListingMatches = useMemo(
    () =>
      sortListingMatches(
        filterListingMatches(listingMatchItems, {
          state: listingMatchFilters.state,
          district: listingMatchFilters.district,
          grade: listingMatchFilters.grade,
          minQuantityKg:
            listingMatchFilters.minQuantityKg === ''
              ? null
              : Number(listingMatchFilters.minQuantityKg),
          minScore:
            listingMatchFilters.minScore === '' ? null : Number(listingMatchFilters.minScore),
        }),
        listingMatchSort,
      ),
    [listingMatchItems, listingMatchFilters, listingMatchSort],
  );

  const sortedIndustries = useMemo(() => {
    const sorted = [...industries];
    sorted.sort((a, b) => {
      let aVal = '', bVal = '';
      if (sortBy === 'name') {
        aVal = a.industry_name.toLowerCase();
        bVal = b.industry_name.toLowerCase();
      } else if (sortBy === 'state') {
        aVal = (a.state ?? '').toLowerCase();
        bVal = (b.state ?? '').toLowerCase();
      } else if (sortBy === 'category') {
        aVal = (a.category ?? '').toLowerCase();
        bVal = (b.category ?? '').toLowerCase();
      }
      return sortDir === 'asc' ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal);
    });
    return sorted;
  }, [industries, sortBy, sortDir]);

  const handleSort = useCallback((newSortBy: 'name' | 'state' | 'category') => {
    if (sortBy === newSortBy) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(newSortBy);
      setSortDir('asc');
    }
  }, [sortBy]);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Buyer ecosystem"
        title="Industry Connect"
        icon={<Handshake className="h-6 w-6" />}
        subtitle="Verified processing units and bulk buyers publish real procurement requirements. Match your produce against those requirements and start a conversation."
        actions={
          <Button variant="outline" icon={<RefreshCw className="h-3.5 w-3.5" />} onClick={() => void loadDirectory()}>
            Refresh
          </Button>
        }
        meta={
          <>
            <StatusBadge tone="info" size="sm">{total} listed facilities</StatusBadge>
            <ProvenanceBadge provenance="DEMONSTRATION" size="sm" label="Demonstration records are labelled and never verified" />
          </>
        }
      />

      {notice && (
        <Notice tone={notice.kind === 'error' ? 'warning' : 'success'}>
          <div className="flex items-start justify-between gap-3">
            <span>{notice.text}</span>
            <button type="button" onClick={() => setNotice(null)} className="shrink-0 text-[11px] font-bold underline">
              Dismiss
            </button>
          </div>
        </Notice>
      )}

      <Tabs items={tabs} active={tab} onChange={(id) => setTab(id as TabId)} />

      {/* DISCOVER TAB */}
      {tab === 'discover' && (
        <div className="space-y-6">
          {/* Industry Directory */}
          <SectionCard
            title="Industry directory"
            subtitle="Filter by crop, location and processing category. Contact details appear only for verified facilities."
            icon={<Building2 className="h-5 w-5" />}
            actions={
              <>
                {hasActiveFilters && (
                  <Button variant="ghost" size="sm" onClick={clearAllFilters} icon={<X className="h-3.5 w-3.5" />}>
                    Clear filters
                  </Button>
                )}
                <Button variant="outline" size="sm" icon={<RefreshCw className="h-3.5 w-3.5" />} onClick={() => void loadDirectory()}>
                  Refresh
                </Button>
              </>
            }
          >
            {/* Filters */}
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
              <Field label="Search">
                <Input
                  value={search}
                  onChange={(event) => handleSearchChange(event.target.value)}
                  placeholder="Industry name"
                  leadingIcon={<Search className="h-4 w-4" />}
                />
              </Field>
              <Field label="Crop">
                <Select
                  value={cropFilter}
                  onChange={(event) => handleCropFilterChange(event.target.value)}
                  options={[{ value: '', label: 'All crops' }, ...cropOptions]}
                />
              </Field>
              <Field label="Processing category">
                <Select
                  value={categoryFilter}
                  onChange={(event) => handleCategoryFilterChange(event.target.value)}
                  options={[{ value: '', label: 'All categories' }, ...INDUSTRY_CATEGORY_OPTIONS]}
                />
              </Field>
              <Field label="State">
                <Input value={stateFilter} onChange={(event) => handleStateFilterChange(event.target.value)} placeholder="e.g. Karnataka" />
              </Field>
              <Field label="District">
                <Select
                  value={districtFilter}
                  onChange={(event) => handleDistrictFilterChange(event.target.value)}
                  options={[{ value: '', label: 'All districts' }, ...districtOptions.map((d) => ({ value: d, label: d }))]}
                  disabled={!stateFilter}
                />
              </Field>
              <Field label="Verification" hint="Only administrator-verified facilities.">
                <Select
                  value={verifiedOnly ? 'yes' : 'all'}
                  onChange={(event) => handleVerifiedOnlyChange(event.target.value === 'yes')}
                  options={[
                    { value: 'all', label: 'All listed records' },
                    { value: 'yes', label: 'Verified only' },
                  ]}
                />
              </Field>
            </div>

            {/* Sort controls */}
            <div className="mt-4 flex flex-wrap items-center gap-2">
              <span className="text-[11px] text-[#64806F]">Sort by:</span>
              {(['name', 'state', 'category'] as const).map((key) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => handleSort(key)}
                  className={`rounded-lg px-2.5 py-1.5 text-[11px] font-bold transition-colors ${
                    sortBy === key
                      ? `bg-[#0D472B] text-white ${sortDir === 'asc' ? 'ring-2 ring-[#0D472B] ring-offset-2' : ''}`
                      : 'text-[#3E6551] hover:text-[#0D472B]'
                  }`}
                >
                  {key.charAt(0).toUpperCase() + key.slice(1)}
                  {sortBy === key && (sortDir === 'asc' ? ' ↑' : ' ↓')}
                </button>
              ))}
            </div>

            {/* Results */}
            <div className="mt-5">
              {loading ? (
                <LoadingState label="Loading industry directory…" />
              ) : error ? (
                <ErrorState title="Could not load industries" message={error} onRetry={() => void loadDirectory()} />
              ) : sortedIndustries.length === 0 ? (
                <EmptyState
                  title="No industry matches these filters"
                  message="The directory only shows real buyer registrations. Try clearing filters or removing the verified-only restriction."
                  icon={<Store className="h-6 w-6" />}
                />
              ) : (
                <>
                  <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                    {sortedIndustries.map((industry) => (
                      <Card key={industry.id} className="flex flex-col gap-3">
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <h3 className="truncate text-sm font-extrabold text-[#0B3D23]">{industry.industry_name}</h3>
                            <p className="text-[11px] text-[#64806F]">{categoryLabel(industry.category)}</p>
                          </div>
                          <Chip tone={verificationTone(industry.verification)}>{verificationLabel(industry.verification)}</Chip>
                        </div>

                        <p className="flex items-center gap-1 text-[11px] text-[#4F7360]">
                          <MapPin className="h-3 w-3" />
                          {[industry.city, industry.district, industry.state].filter(Boolean).join(', ') || 'Location not published'}
                        </p>

                        {industry.is_demonstration && (
                          <Chip tone="warning">Demonstration record — not a real facility</Chip>
                        )}
                        <ProvenanceInfo
                          detailed={false}
                          metadata={{
                            verification_status: industry.is_demonstration
                              ? 'DEMONSTRATION'
                              : industry.verification === 'verified'
                                ? 'USER_ENTERED'
                                : 'PENDING_VERIFICATION',
                            source_name: 'Industry directory',
                          }}
                        />

                        <div className="space-y-1 text-[11px] text-[#3D6450]">
                          {industry.requirements.length === 0 ? (
                            <p className="text-[#7C9588]">No active procurement requirement published.</p>
                          ) : (
                            industry.requirements.slice(0, 2).map((requirement) => (
                              <p key={requirement.id}>
                                {cropLabel(requirement.crop_id)} · grades {gradeList(requirement.required_grades).join('/') || '—'} ·{' '}
                                {formatQuantityRange(requirement.min_quantity_kg, requirement.max_quantity_kg)}
                                {requirement.offered_price_per_kg != null && ` · ${formatPricePerKg(requirement.offered_price_per_kg)}`}
                              </p>
                            ))
                          )}
                        </div>

                        <div className="mt-auto flex items-center justify-between gap-2">
                          <span className="text-[11px] font-bold text-[#0D472B]">
                            {industry.requirements.length} active requirement{industry.requirements.length === 1 ? '' : 's'}
                          </span>
                          <Button size="sm" variant="secondary" onClick={() => navigate(ROUTES.industryProfile(industry.id))}>
                            View profile
                          </Button>
                        </div>
                      </Card>
                    ))}
                  </div>

                  {/* Pagination */}
                  {totalPages > 1 && (
                    <div className="mt-5 flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[11px] text-[#64806F]">
                        Page {page} of {totalPages} · {total} total
                      </span>
                      <div className="flex gap-1">
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={page === 1}
                          onClick={() => setPage((p) => Math.max(1, p - 1))}
                        >
                          Previous
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={page === totalPages}
                          onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                        >
                          Next
                        </Button>
                      </div>
                    </div>
                  )}
                </>
              )}
            </div>
          </SectionCard>
        </div>
      )}

      {/* MATCH MY PRODUCE TAB */}
      {tab === 'match' && (
        <div className="space-y-6">
          <SectionCard
            title="Match one of your listings"
            subtitle="Select a published listing to find compatible processing units and buyers. Matching compares your declared lot against published requirements and explains every outcome."
            icon={<Sparkles className="h-5 w-5" />}
          >
            <div className="grid gap-4 sm:grid-cols-[1fr_auto] sm:items-end">
              <Field label="Produce listing" hint="Only your own published listings are available.">
                <Select
                  value={listingCode}
                  onChange={(event) => setListingCode(event.target.value)}
                  placeholder="Select a listing"
                  options={listings.map((listing) => ({
                    value: listing.listing_code,
                    label: `${cropLabel(listing.crop_id)} · ${Number(listing.quantity_kg).toLocaleString('en-IN')} kg · ${listing.grade ?? 'ungraded'} · ${formatPricePerKg(listing.asking_price_per_kg)}`,
                  }))}
                  disabled={listings.length === 0}
                />
              </Field>
              <Button onClick={() => void runMatch()} loading={matchLoading} disabled={!listingCode || listings.length === 0}>
                Run match
              </Button>
            </div>

            {listings.length === 0 && (
              <Notice tone="warning">
                You have no published listings. Create a listing in the marketplace first, then return here to find matching buyers.
              </Notice>
            )}

            {matchRan && (
              <div className="mt-4 grid gap-3 sm:grid-cols-3">
                <Field label="Sort results">
                  <Select
                    value={matchSort}
                    onChange={(event) => setMatchSort(event.target.value as MatchSort)}
                    options={[
                      { value: 'score', label: 'Best score first' },
                      { value: 'distance', label: 'Nearest first' },
                    ]}
                  />
                </Field>
                <Field label="Minimum score">
                  <Input
                    type="number"
                    min={0}
                    max={100}
                    value={matchMinScore}
                    onChange={(event) => setMatchMinScore(event.target.value)}
                    placeholder="Any score"
                  />
                </Field>
                <Field label="Eligibility" hint="Hide requirements that are paused, closed or unverified.">
                  <Select
                    value={matchEligibleOnly ? 'eligible' : 'all'}
                    onChange={(event) => setMatchEligibleOnly(event.target.value === 'eligible')}
                    options={[
                      { value: 'all', label: 'All evaluated requirements' },
                      { value: 'eligible', label: 'Eligible opportunities only' },
                    ]}
                  />
                </Field>
              </div>
            )}

            {matchError && <ErrorState title="Matching failed" message={matchError} className="mt-4" />}

            {matchRan && !matchLoading && (
              <div>
                <div className="mt-5 grid gap-3 sm:grid-cols-3">
                  <StatCard label="Full matches" value={matchedCount} tone="positive" icon={<CheckCircle2 className="h-4 w-4" />} />
                  <StatCard label="Need more information" value={partialCount} tone="warning" icon={<SlidersHorizontal className="h-4 w-4" />} />
                  <StatCard label="Evaluated requirements" value={matches.length} icon={<Compass className="h-4 w-4" />} />
                </div>

                {visibleMatches.length === 0 ? (
                  <EmptyState
                    className="mt-4"
                    title={
                      matches.length === 0
                        ? 'No verified industry requirement covers this lot'
                        : 'No results match the selected filters'
                    }
                    message={
                      matches.length === 0
                        ? 'No active requirement published by a verified facility matches this crop. This is an honest empty result — nothing is invented to fill the list.'
                        : 'Clear the eligibility or minimum-score filter to see the evaluated requirements again.'
                    }
                    icon={<Building2 className="h-6 w-6" />}
                  />
                ) : (
                  <div className="mt-4 space-y-3">
                    {visibleMatches.map((result) => (
                      <Card key={`${result.industry_id}-${result.requirement_id}`} className="border-[#DFEBE3]">
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <h3 className="text-sm font-extrabold text-[#0B3D23]">{result.industry_name}</h3>
                              <Chip tone={matchStatusTone(result.match_status)}>{matchStatusLabel(result.match_status)}</Chip>
                              {result.match_score != null && (
                                <span className="text-[11px] font-bold text-[#4F7360]">Score {result.match_score}</span>
                              )}
                              <Chip tone={result.eligible ? 'success' : 'neutral'}>{result.eligible ? 'Eligible' : 'Not eligible'}</Chip>
                              {result.distance_km != null && (
                                <span className="text-[11px] text-[#64806F]">{formatDistanceKm(result.distance_km)}</span>
                              )}
                              <Chip tone="info">{categoryLabel(result.industry_category)}</Chip>
                            </div>
                            <p className="mt-1 text-[11px] text-[#64806F]">
                              {result.district ? `${result.district}` : ''}{result.state ? `, ${result.state}` : ''}
                            </p>
                          </div>
                          <div className="flex flex-wrap items-center gap-2">
                            {role === 'farmer' && result.eligible && listingCode && (
                              <Button variant="secondary" size="sm" icon={<Send className="h-3.5 w-3.5" />} onClick={() => openEnquiryAction('create', { listingCode, requirementId: result.requirement_id, industryName: result.industry_name })}>
                                Send enquiry
                              </Button>
                            )}
                            <Button variant="outline" size="sm" onClick={() => setExpandedMatch(expandedMatch === result.requirement_id ? null : result.requirement_id)}>
                              {expandedMatch === result.requirement_id ? 'Hide reasons' : 'Why this result'}
                            </Button>
                          </div>
                        </div>

                        {expandedMatch === result.requirement_id && (
                          <div className="mt-4 space-y-3 border-t border-[#EEF5F0] pt-3">
                            <p className="text-[11px] text-[#204836]">{result.explanation}</p>
                            <div className="grid gap-2 rounded-xl bg-[#F7FBF8] p-3 text-[11px] text-[#3D6450] sm:grid-cols-2 lg:grid-cols-4">
                              <p><span className="font-bold">Crop:</span> {cropLabel(result.industry_category)}</p>
                              <p><span className="font-bold">Processing:</span> {result.industry_category.replace(/_/g, ' ')}</p>
                              <p><span className="font-bold">Quantity:</span> {result.quantity_kg != null ? `${Number(result.quantity_kg).toLocaleString('en-IN')} kg` : 'Not declared'} {result.required_max_quantity_kg != null ? ` · band ${formatQuantityRange(result.required_min_quantity_kg, result.required_max_quantity_kg)}` : ''}</p>
                              <p><span className="font-bold">Remaining capacity:</span> {result.remaining_capacity_kg != null ? `${Number(result.remaining_capacity_kg).toLocaleString('en-IN')} kg` : 'Not published'}</p>
                              <p><span className="font-bold">Distance:</span> {result.distance_km != null ? formatDistanceKm(result.distance_km) : 'Unavailable (no coordinates published)'}</p>
                              <p><span className="font-bold">Price:</span> {result.offered_price_per_kg != null ? `${formatPricePerKg(result.offered_price_per_kg)} (${result.price_type ?? 'indicative'})` : 'Not published'}</p>
                              <p><span className="font-bold">Quality required:</span> grades {gradeList(result.required_grades).join('/') || 'any'} {result.min_freshness_pct != null ? ` · freshness ≥ ${result.min_freshness_pct}%` : ''}</p>
                              <p><span className="font-bold">Quality source:</span> {qualitySourceLabel(result.quality_source)} {result.quality_certified ? ' · independently certified' : ' · not laboratory-certified'}</p>
                            </div>
                            {result.price_note && <p className="text-[10.5px] text-[#92400E]">{result.price_note}</p>}
                            {result.score_breakdown.length > 0 && (
                              <div>
                                <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#204836]">Score breakdown (weighted comparison, not an accuracy percentage)</p>
                                <ul className="mt-1 space-y-1">
                                  {result.score_breakdown.map((factor) => (
                                    <li key={factor.factor} className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#3D6450]">
                                      <span><span className="font-bold">{factor.label}</span> · {factor.detail}</span>
                                      <Chip tone={factorStatusTone(factor.status)}>{factorStatusLabel(factor.status)} ({factor.weight})</Chip>
                                    </li>
                                  ))}
                                </ul>
                              </div>
                            )}
                            {result.unmet_requirements.length > 0 && (
                              <p className="text-[11px] text-[#8A3B3B]">Unmet requirements: {result.unmet_requirements.join(', ')}</p>
                            )}
                            {result.matched_criteria.length > 0 && (
                              <div>
                                <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#15803D]">Matched ({result.matched_criteria.length})</p>
                                <ul className="mt-1 space-y-0.5">
                                  {result.matched_criteria.map((criterion) => (
                                    <li key={criterion.criterion} className="text-[11px] text-[#3D6450]"><span className="font-bold capitalize">{criterion.criterion}</span> · {criterion.detail}</li>
                                  ))}
                                </ul>
                              </div>
                            )}
                            {result.unmatched_criteria.length > 0 && (
                              <div>
                                <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#B91C1C]">Not satisfied ({result.unmatched_criteria.length})</p>
                                <ul className="mt-1 space-y-0.5">
                                  {result.unmatched_criteria.map((criterion) => (
                                    <li key={criterion.criterion} className="text-[11px] text-[#8A3B3B]"><span className="font-bold capitalize">{criterion.criterion}</span> · {criterion.detail}</li>
                                  ))}
                                </ul>
                              </div>
                            )}
                            {result.missing_information.length > 0 && (
                              <p className="text-[11px] text-[#92400E]">Missing information: {result.missing_information.join(', ')}</p>
                            )}
                            {result.contact_available && (
                              <p className="flex flex-wrap items-center gap-3 text-[11px] text-[#204836]">
                                {result.contact_phone && <span className="inline-flex items-center gap-1"><Phone className="h-3 w-3" /> {result.contact_phone}</span>}
                                {result.contact_email && <span>{result.contact_email}</span>}
                                {result.website && <span>{result.website}</span>}
                              </p>
                            )}
                            <p className="text-[10.5px] italic text-[#64806F]">{result.disclaimer}</p>
                          </div>
                        )}
                      </Card>
                    ))}
                  </div>
              )}
            </div>
          )}
          </SectionCard>
        </div>
      )}

      {/* MY INDUSTRY TAB */}
      {tab === 'mine' && (
        <div className="space-y-6">
          {mineError && <ErrorState title="Could not load your industries" message={mineError} onRetry={() => void loadMine()} />}
          {mineLoading ? (
            <LoadingState label="Loading your facilities…" />
          ) : myIndustries.length === 0 ? (
            <EmptyState title="No industry linked to this account" message="A buyer account is created with one facility. If it is missing, contact an administrator." icon={<Building2 className="h-6 w-6" />} />
          ) : (
            myIndustries.map((industry) => (
              <SectionCard
                key={industry.id}
                title={industry.industry_name}
                subtitle={`${categoryLabel(industry.category)} · ${[industry.district, industry.state].filter(Boolean).join(', ') || 'Location not set'}`}
                icon={<Building2 className="h-5 w-5" />}
                actions={
                  <>
                    <Chip tone={workflowStateTone(industry.workflow_state)}>{workflowStateLabel(industry.workflow_state)}</Chip>
                    {canSubmitForReview(industry) && (
                      <Button
                        size="sm"
                        loading={submittingReviewId === industry.id}
                        onClick={() => void submitForReview(industry)}
                      >
                        Submit for verification
                      </Button>
                    )}
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        setEditingIndustry(industry);
                        setIndustryForm(emptyIndustryForm(industry));
                        setFormError(null);
                      }}
                    >
                      Edit profile
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => void openHistory(industry)}>
                      History
                    </Button>
                  </>
                }
              >
                {industry.is_demonstration && (
                  <Notice tone="warning">
                    This is a demonstration record. It is never shown as a real facility and cannot be verified.
                  </Notice>
                )}

                <div className="grid gap-3 text-[12px] text-[#3D6450] sm:grid-cols-2 lg:grid-cols-3">
                  <p><span className="font-bold">Processing purpose:</span> {industry.processing_purpose ?? 'Not published'}</p>
                  <p><span className="font-bold">Pickup:</span> {industry.pickup_available == null ? 'Not specified' : industry.pickup_available ? 'Available' : 'Not available'}</p>
                  <p><span className="font-bold">Defect tolerance:</span> {industry.acceptable_defects ?? 'Not published'}</p>
                  <p><span className="font-bold">Annual capacity:</span> {industry.annual_capacity_mt != null ? `${industry.annual_capacity_mt} MT` : 'Not published'}</p>
                  <p><span className="font-bold">Business registration:</span> {industry.business_registration_number ?? 'Not recorded'}</p>
                  <p><span className="font-bold">Registration type:</span> {industry.business_registration_type ?? 'Not recorded'}</p>
                  <p><span className="font-bold">GSTIN:</span> {industry.gstin ?? 'Not recorded'}</p>
                  <p><span className="font-bold">Supported commodities:</span> {industry.supported_commodities.length ? industry.supported_commodities.map(cropLabel).join(', ') : 'Not recorded'}</p>
                  <p><span className="font-bold">Capacity detail:</span> {industry.processing_capacity_note ?? 'Not published'}</p>
                  <p><span className="font-bold">Contact:</span> {industry.contact_phone ?? industry.contact_email ?? 'Not published'}</p>
                  <p><span className="font-bold">Coordinates:</span> {industry.latitude != null && industry.longitude != null ? `${industry.latitude}, ${industry.longitude}` : 'Not published'}</p>
                  <p><span className="font-bold">Last review note:</span> {industry.verification_note ?? 'No review note'}</p>
                </div>

                <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-[#EEF5F0] pt-4">
                  <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#204836]">
                    Procurement requirements
                  </h3>
                  <Button
                    size="sm"
                    disabled={!industry.is_active}
                    onClick={() => {
                      setRequirementTarget(industry);
                      setEditingRequirement(null);
                      setRequirementForm(emptyRequirementForm());
                      setFormError(null);
                    }}
                  >
                    Add requirement
                  </Button>
                </div>

                {!isVerified(industry) && (
                  <p className="mt-2 text-[11px] text-[#92400E]">
                    Drafts can be saved now. An administrator must verify this facility before a
                    requirement can be published.
                  </p>
                )}

                {industry.requirements.length === 0 ? (
                  <p className="mt-3 text-[12px] text-[#7C9588]">No requirements yet.</p>
                ) : (
                  <div className="mt-3 space-y-2">
                    {industry.requirements.map((requirement) => (
                      <div key={requirement.id} className="rounded-xl border border-[#DFEBE3] bg-[#FAFCFB] p-3">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="text-[11.5px] text-[#3D6450]">
                            <p className="font-bold text-[#0B3D23]">
                              {requirement.title || `${cropLabel(requirement.crop_id)} procurement`}
                            </p>
                            <p>
                              {cropLabel(requirement.crop_id)} · {requirement.variety ?? 'any variety'} · grades{' '}
                              {gradeList(requirement.required_grades).join('/') || '—'}
                            </p>
                            <p>
                              Total {formatTotalQuantity(requirement.total_quantity_kg, requirement.quantity_unit)} ·
                              delivery {formatQuantityRange(requirement.min_quantity_kg, requirement.max_quantity_kg)} ·{' '}
                              {formatPriceRange(
                                requirement.offered_price_per_kg,
                                requirement.min_price_per_kg,
                                requirement.max_price_per_kg,
                              )}{' '}
                              <span className="font-bold uppercase tracking-wide">
                                ({requirement.price_type ?? 'indicative'})
                              </span>
                            </p>
                            <p className="text-[#64806F]">
                              {formatValidity(requirement.valid_from, requirement.valid_to)}
                              {requirement.published_at ? ` · published ${requirement.published_at.slice(0, 10)}` : ''}
                            </p>
                            {(requirement.collection_location ||
                              requirement.quality_requirements ||
                              requirement.moisture_max_pct != null) && (
                              <p className="text-[#64806F]">
                                {requirement.collection_location
                                  ? `Collection: ${requirement.collection_location}`
                                  : ''}
                                {requirement.quality_requirements
                                  ? ` · Quality: ${requirement.quality_requirements}`
                                  : ''}
                                {requirement.moisture_max_pct != null
                                  ? ` · Moisture ≤ ${requirement.moisture_max_pct}%`
                                  : ''}
                              </p>
                            )}
                          </div>
                          <div className="flex shrink-0 flex-wrap items-center gap-2">
                            <Chip tone={requirementStatusTone(requirement.status)}>
                              {requirementStatusLabel(
                                requirement.status || (requirement.is_active ? 'published' : 'draft'),
                              )}
                            </Chip>
                            {requirementIsLive(requirement) && <Chip tone="success">Live</Chip>}
                            {canEditRequirement(requirement) && (
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() => {
                                  setRequirementTarget(industry);
                                  setEditingRequirement(requirement);
                                  setRequirementForm(emptyRequirementForm(requirement));
                                  setFormError(null);
                                }}
                              >
                                Edit
                              </Button>
                            )}
                            {canPublishRequirementStatus(requirement) && (
                              <Button
                                size="sm"
                                loading={requirementActionId === requirement.id}
                                onClick={() => void transitionRequirement(requirement, 'publish')}
                              >
                                Publish
                              </Button>
                            )}
                            {canPauseRequirement(requirement) && (
                              <Button
                                size="sm"
                                variant="outline"
                                loading={requirementActionId === requirement.id}
                                onClick={() => void transitionRequirement(requirement, 'pause')}
                              >
                                Pause
                              </Button>
                            )}
                            {canResumeRequirement(requirement) && (
                              <Button
                                size="sm"
                                loading={requirementActionId === requirement.id}
                                onClick={() => void transitionRequirement(requirement, 'resume')}
                              >
                                Resume
                              </Button>
                            )}
                            {requirementIsLive(requirement) && (
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() => void openListingMatches(requirement)}
                              >
                                Find matching listings
                              </Button>
                            )}
                            <Button size="sm" variant="ghost" onClick={() => void openRequirementHistory(requirement)}>
                              History
                            </Button>
                            {canCloseRequirement(requirement) && (
                              <Button
                                size="sm"
                                variant="ghost"
                                loading={requirementActionId === requirement.id}
                                onClick={() => void retireRequirement(requirement)}
                              >
                                Close
                              </Button>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </SectionCard>
            ))
          )}
        </div>
      )}

      {/* VERIFICATION QUEUE TAB */}
      {tab === 'verify' && (
        <SectionCard
          title="Industry verification queue"
          subtitle="Approve only facilities whose details you can confirm. Every decision is written to the audit log."
          icon={<BadgeCheck className="h-5 w-5" />}
          actions={
            <Button variant="outline" size="sm" icon={<RefreshCw className="h-3.5 w-3.5" />} onClick={() => void loadPending()}>
              Refresh
            </Button>
          }
        >
          {pendingError && <ErrorState title="Could not load the queue" message={pendingError} onRetry={() => void loadPending()} />}
          {pendingLoading ? (
            <LoadingState label="Loading pending registrations…" />
          ) : pending.length === 0 ? (
            <EmptyState
              title="No registrations awaiting review"
              message="New buyer facilities appear here after registration."
              icon={<BadgeCheck className="h-6 w-6" />}
            />
          ) : (
            <div className="space-y-3">
              {pending.map((industry) => (
                <div key={industry.id} className="rounded-xl border border-[#DFEBE3] bg-white p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-sm font-extrabold text-[#0B3D23]">{industry.industry_name}</h3>
                        <Chip tone={workflowStateTone(industry.workflow_state)}>
                          {workflowStateLabel(industry.workflow_state)}
                        </Chip>
                      </div>
                      <p className="text-[11px] text-[#64806F]">
                        {categoryLabel(industry.category)} · {[industry.district, industry.state].filter(Boolean).join(', ') || 'Location not set'}
                      </p>
                      <div className="mt-2 grid gap-1 text-[11px] text-[#3D6450] sm:grid-cols-2 lg:grid-cols-4">
                        <p><span className="font-bold">Business registration:</span> {industry.business_registration_number ?? 'Not recorded'}</p>
                        <p><span className="font-bold">Registration type:</span> {industry.business_registration_type ?? 'Not recorded'}</p>
                        <p><span className="font-bold">GSTIN:</span> {industry.gstin ?? 'Not recorded'}</p>
                        <p><span className="font-bold">Capacity:</span> {industry.processing_capacity_note ?? (industry.annual_capacity_mt != null ? `${industry.annual_capacity_mt} MT/year` : 'Not recorded')}</p>
                        <p><span className="font-bold">Commodities:</span> {industry.supported_commodities.length ? industry.supported_commodities.map(cropLabel).join(', ') : 'Not recorded'}</p>
                        <p><span className="font-bold">Contact:</span> {industry.contact_person ?? 'Not recorded'} · {industry.contact_phone ?? industry.contact_email ?? 'No contact'}</p>
                      </div>
                      <p className="mt-2 text-[11px] text-[#92400E]">
                        Verify only against evidence you have actually checked. Nothing is attached automatically.
                      </p>
                    </div>
                    <div className="flex shrink-0 flex-wrap gap-2">
                      {industry.workflow_state === 'registered' && (
                        <Button
                          size="sm"
                          variant="outline"
                          loading={submittingReviewId === industry.id}
                          onClick={() => void submitForReview(industry)}
                        >
                          Start review
                        </Button>
                      )}
                      {industry.workflow_state === 'under_review' && (
                        <>
                          <Button
                            size="sm"
                            icon={<CheckCircle2 className="h-3.5 w-3.5" />}
                            onClick={() => openDecision(industry, true)}
                          >
                            Approve
                          </Button>
                          <Button
                            size="sm"
                            variant="danger"
                            icon={<XCircle className="h-3.5 w-3.5" />}
                            onClick={() => openDecision(industry, false)}
                          >
                            Reject
                          </Button>
                        </>
                      )}
                      <Button size="sm" variant="ghost" onClick={() => void openHistory(industry)}>
                        History
                      </Button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </SectionCard>
      )}

      {/* ENQUIRIES TAB */}
      {tab === 'enquiries' && (
        <SectionCard
          title={
            role === 'farmer'
              ? 'My enquiries'
              : role === 'admin'
                ? 'All enquiries'
                : 'Incoming enquiries'
          }
          subtitle={
            role === 'farmer'
              ? 'Track every enquiry you sent, read industry responses and answer information requests. Acceptance is interest only, not a purchase.'
              : role === 'admin'
                ? 'Administrators can read every enquiry and its history but cannot respond on behalf of an industry.'
                : 'Enquiries about your published procurement requirements. Respond, request information or record a decision; every action is written to the history.'
          }
          icon={<MessageSquare className="h-5 w-5" />}
          actions={
            <Button
              variant="outline"
              size="sm"
              icon={<RefreshCw className="h-3.5 w-3.5" />}
              onClick={() => void loadEnquiries()}
            >
              Refresh
            </Button>
          }
        >
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Status">
              <Select
                value={enquiryStatusFilter}
                onChange={(event) => setEnquiryStatusFilter(event.target.value)}
                options={[{ value: '', label: 'All statuses' }, ...ENQUIRY_STATUS_OPTIONS]}
              />
            </Field>
            <Field label="Crop">
              <Select
                value={enquiryCropFilter}
                onChange={(event) => setEnquiryCropFilter(event.target.value)}
                options={[{ value: '', label: 'All crops' }, ...cropOptions]}
              />
            </Field>
          </div>

          <div className="mt-4 flex flex-wrap gap-2">
            {ENQUIRY_STATUS_OPTIONS.map((option) => (
              <Chip key={option.value} tone={enquiryStatusTone(option.value)}>
                {option.label}: {enquiryCounts[option.value] ?? 0}
              </Chip>
            ))}
          </div>

          <div className="mt-5">
            {enquiryLoading ? (
              <LoadingState label="Loading enquiries…" />
            ) : enquiryError ? (
              <ErrorState title="Could not load enquiries" message={enquiryError} onRetry={() => void loadEnquiries()} />
            ) : enquiries.length === 0 ? (
              <EmptyState
                title={role === 'farmer' ? 'No enquiries sent yet' : 'No incoming enquiries yet'}
                message={
                  role === 'farmer'
                    ? 'Run a match for one of your published listings. Eligible opportunities offer a Send enquiry action.'
                    : 'Real farmer enquiries appear here after they are submitted. Nothing is simulated or invented.'
                }
                icon={<MessageSquare className="h-6 w-6" />}
              />
            ) : (
              <div className="space-y-3">
                {enquiries.map((item) => {
                  const counterparty =
                    role === 'farmer'
                      ? item.industry_name ?? `Industry #${item.industry_id}`
                      : `${item.farmer_name ?? 'Farmer'}${item.farmer_code ? ` · ${item.farmer_code}` : ''}`;
                  return (
                    <Card key={item.id} className="border-[#DFEBE3]">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="text-sm font-extrabold text-[#0B3D23]">{counterparty}</h3>
                            <Chip tone={enquiryStatusTone(item.status)}>{enquiryStatusLabel(item.status)}</Chip>
                            <span className="text-[11px] font-semibold text-[#4F7360]">
                              {item.enquiry_code}
                            </span>
                            {role === 'admin' && item.industry_name && (
                              <span className="text-[11px] text-[#64806F]">
                                Industry: {item.industry_name}
                              </span>
                            )}
                          </div>
                          <p className="mt-1 text-[11px] text-[#64806F]">
                            Listing {item.listing_code} · {item.listing.title ?? item.crop_id}
                            {item.listing.quantity_kg != null
                              ? ` · ${Number(item.listing.quantity_kg).toLocaleString('en-IN')} ${item.listing.unit}`
                              : ''}
                          </p>
                          <p className="text-[11px] text-[#64806F]">
                            Requirement #{item.requirement_id}
                            {item.requirement.title ? ` · ${item.requirement.title}` : ''}
                            {item.requirement.status ? ` · ${item.requirement.status}` : ''}
                          </p>
                          <p className="mt-1 text-[10.5px] text-[#7C9588]">
                            Submitted {item.submitted_at?.replace('T', ' ') ?? 'unknown time'}
                          </p>
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                          {role === 'buyer' && (
                            <>
                              {canReviewEnquiry(item) && (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => openEnquiryAction('review', { enquiry: item })}
                                >
                                  Start review
                                </Button>
                              )}
                              {canRespondToEnquiry(item) && (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => openEnquiryAction('respond', { enquiry: item })}
                                >
                                  Respond
                                </Button>
                              )}
                              {canRequestEnquiryInformation(item) && (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => openEnquiryAction('request-information', { enquiry: item })}
                                >
                                  Request information
                                </Button>
                              )}
                              {canAcceptEnquiry(item) && (
                                <Button
                                  size="sm"
                                  icon={<CheckCircle2 className="h-3.5 w-3.5" />}
                                  onClick={() => openEnquiryAction('accept', { enquiry: item })}
                                >
                                  Accept
                                </Button>
                              )}
                              {canRejectEnquiry(item) && (
                                <Button
                                  size="sm"
                                  variant="danger"
                                  icon={<XCircle className="h-3.5 w-3.5" />}
                                  onClick={() => openEnquiryAction('reject', { enquiry: item })}
                                >
                                  Reject
                                </Button>
                              )}
                            </>
                          )}
                          {role === 'farmer' && canProvideEnquiryInformation(item) && (
                            <Button
                              size="sm"
                              onClick={() => openEnquiryAction('information', { enquiry: item })}
                            >
                              Provide information
                            </Button>
                          )}
                          {role === 'farmer' && canWithdrawEnquiry(item, role) && (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => openEnquiryAction('withdraw', { enquiry: item })}
                            >
                              Withdraw
                            </Button>
                          )}
                          <Button size="sm" variant="ghost" onClick={() => void openEnquiryHistory(item)}>
                            View history
                          </Button>
                        </div>
                      </div>

                      <div className="mt-3 space-y-2 border-t border-[#EEF5F0] pt-3 text-[11px] text-[#204836]">
                        {item.message && (
                          <p>
                            <span className="font-bold">Farmer message:</span> {item.message}
                          </p>
                        )}
                        {item.last_farmer_message && (
                          <p>
                            <span className="font-bold">Information supplied:</span>{' '}
                            {item.last_farmer_message}
                          </p>
                        )}
                        {item.last_response && (
                          <p>
                            <span className="font-bold">Industry response:</span>{' '}
                            {item.last_response}
                          </p>
                        )}
                        {item.awaits_farmer_response && (
                          <p className="text-[#92400E]">
                            The industry requested more information. The enquiry is waiting for the farmer.
                          </p>
                        )}
                        {item.status === 'accepted' && <Notice tone="success">{ENQUIRY_DISCLAIMER}</Notice>}
                        {item.status === 'rejected' && isEnquiryTerminal(item) && (
                          <p className="text-[#8A3B3B]">
                            This enquiry is closed. It cannot be reopened; an eligible farmer may send a
                            new enquiry later.
                          </p>
                        )}
                        {item.status === 'withdrawn' && (
                          <p className="text-[#64806F]">
                            The farmer withdrew this enquiry. It cannot be reopened.
                          </p>
                        )}
                      </div>
                    </Card>
                  );
                })}
              </div>
            )}
          </div>
        </SectionCard>
      )}

      {/* Industry profile edit */}
      <Modal
        isOpen={Boolean(industryForm)}
        onClose={() => setIndustryForm(null)}
        title="Edit industry profile"
        subtitle="Only verified facilities can publish active requirements."
        maxWidth="max-w-2xl"
      >
        {industryForm && (
          <div className="max-h-[70vh] space-y-3 overflow-y-auto px-6 py-4">
            {formError && <Notice tone="warning">{formError}</Notice>}
            <Field label="Industry name" required>
              <Input
                value={industryForm.industry_name}
                onChange={(event) => setIndustryForm({ ...industryForm, industry_name: event.target.value })}
              />
            </Field>
            <Field label="Category">
              <Select
                value={industryForm.category}
                onChange={(event) => setIndustryForm({ ...industryForm, category: event.target.value })}
                options={INDUSTRY_CATEGORY_OPTIONS}
              />
            </Field>
            <Field label="Description">
              <Textarea
                rows={3}
                value={industryForm.description}
                onChange={(event) => setIndustryForm({ ...industryForm, description: event.target.value })}
              />
            </Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Address">
                <Input value={industryForm.address_line} onChange={(event) => setIndustryForm({ ...industryForm, address_line: event.target.value })} />
              </Field>
              <Field label="City">
                <Input value={industryForm.city} onChange={(event) => setIndustryForm({ ...industryForm, city: event.target.value })} />
              </Field>
              <Field label="District">
                <Input value={industryForm.district} onChange={(event) => setIndustryForm({ ...industryForm, district: event.target.value })} />
              </Field>
              <Field label="State">
                <Input value={industryForm.state} onChange={(event) => setIndustryForm({ ...industryForm, state: event.target.value })} />
              </Field>
              <Field label="PIN code">
                <Input value={industryForm.pin_code} onChange={(event) => setIndustryForm({ ...industryForm, pin_code: event.target.value })} />
              </Field>
              <Field label="Annual capacity (MT)">
                <Input type="number" min="0" value={industryForm.annual_capacity_mt} onChange={(event) => setIndustryForm({ ...industryForm, annual_capacity_mt: event.target.value })} />
              </Field>
              <Field label="Latitude" hint="Optional; enables distance matching.">
                <Input type="number" step="0.0001" value={industryForm.latitude} onChange={(event) => setIndustryForm({ ...industryForm, latitude: event.target.value })} />
              </Field>
              <Field label="Longitude" hint="Optional; enables distance matching.">
                <Input type="number" step="0.0001" value={industryForm.longitude} onChange={(event) => setIndustryForm({ ...industryForm, longitude: event.target.value })} />
              </Field>
              <Field label="Contact person">
                <Input value={industryForm.contact_person} onChange={(event) => setIndustryForm({ ...industryForm, contact_person: event.target.value })} />
              </Field>
              <Field label="Contact phone">
                <Input value={industryForm.contact_phone} onChange={(event) => setIndustryForm({ ...industryForm, contact_phone: event.target.value })} />
              </Field>
              <Field label="Contact email">
                <Input type="email" value={industryForm.contact_email} onChange={(event) => setIndustryForm({ ...industryForm, contact_email: event.target.value })} />
              </Field>
              <Field label="Website">
                <Input value={industryForm.website} onChange={(event) => setIndustryForm({ ...industryForm, website: event.target.value })} />
              </Field>
              <Field label="Processing purpose">
                <Input value={industryForm.processing_purpose} onChange={(event) => setIndustryForm({ ...industryForm, processing_purpose: event.target.value })} />
              </Field>
              <Field label="Acceptable defects" hint="Free text, e.g. <=10%">
                <Input value={industryForm.acceptable_defects} onChange={(event) => setIndustryForm({ ...industryForm, acceptable_defects: event.target.value })} />
              </Field>
              <Field label="Pickup available">
                <Select
                  value={industryForm.pickup_available}
                  onChange={(event) => setIndustryForm({ ...industryForm, pickup_available: event.target.value })}
                  options={[
                    { value: '', label: 'Not specified' },
                    { value: 'yes', label: 'Yes' },
                    { value: 'no', label: 'No' },
                  ]}
                />
              </Field>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setIndustryForm(null)}>
                Cancel
              </Button>
              <Button loading={savingIndustry} onClick={() => void saveIndustry()}>
                Save profile
              </Button>
            </div>
          </div>
        )}
      </Modal>

      {/* Requirement editor */}
      <Modal
        isOpen={Boolean(requirementForm)}
        onClose={() => setRequirementForm(null)}
        title={editingRequirement ? 'Edit requirement' : 'New procurement requirement'}
        subtitle={requirementTarget?.industry_name}
        maxWidth="max-w-2xl"
      >
        {requirementForm && (
          <div className="max-h-[70vh] space-y-3 overflow-y-auto px-6 py-4">
            {formError && <Notice tone="warning">{formError}</Notice>}
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Requirement title" hint="Defaults to the crop name when left blank.">
                <Input value={requirementForm.title} onChange={(event) => setRequirementForm({ ...requirementForm, title: event.target.value })} />
              </Field>
              <Field label="Crop" required>
                <Select
                  value={requirementForm.crop_id}
                  onChange={(event) => setRequirementForm({ ...requirementForm, crop_id: event.target.value })}
                  placeholder="Select crop"
                  options={cropOptions}
                />
              </Field>
              <Field label="Variety" hint="Leave blank for any variety.">
                <Input value={requirementForm.variety} onChange={(event) => setRequirementForm({ ...requirementForm, variety: event.target.value })} />
              </Field>
              <Field label="Accepted grades" hint="Comma separated, e.g. A,B">
                <Input value={requirementForm.required_grades} onChange={(event) => setRequirementForm({ ...requirementForm, required_grades: event.target.value })} />
              </Field>
              <Field label="Total required quantity" hint="Kilograms. Defaults to the maximum delivery quantity.">
                <Input type="number" min="0" value={requirementForm.total_quantity_kg} onChange={(event) => setRequirementForm({ ...requirementForm, total_quantity_kg: event.target.value })} />
              </Field>
              <Field label="Minimum quantity per delivery (kg)" required>
                <Input type="number" min="0" value={requirementForm.min_quantity_kg} onChange={(event) => setRequirementForm({ ...requirementForm, min_quantity_kg: event.target.value })} />
              </Field>
              <Field label="Maximum quantity per delivery (kg)" required>
                <Input type="number" min="0" value={requirementForm.max_quantity_kg} onChange={(event) => setRequirementForm({ ...requirementForm, max_quantity_kg: event.target.value })} />
              </Field>
              <Field label="Minimum freshness (%)">
                <Input type="number" min="0" max="100" value={requirementForm.min_freshness_pct} onChange={(event) => setRequirementForm({ ...requirementForm, min_freshness_pct: event.target.value })} />
              </Field>
              <Field label="Offered price (₹/kg)" hint="Expected or confirmed price.">
                <Input type="number" min="0" step="0.01" value={requirementForm.offered_price_per_kg} onChange={(event) => setRequirementForm({ ...requirementForm, offered_price_per_kg: event.target.value })} />
              </Field>
              <Field label="Minimum price (₹/kg)">
                <Input type="number" min="0" step="0.01" value={requirementForm.min_price_per_kg} onChange={(event) => setRequirementForm({ ...requirementForm, min_price_per_kg: event.target.value })} />
              </Field>
              <Field label="Maximum price (₹/kg)">
                <Input type="number" min="0" step="0.01" value={requirementForm.max_price_per_kg} onChange={(event) => setRequirementForm({ ...requirementForm, max_price_per_kg: event.target.value })} />
              </Field>
              <Field label="Price basis">
                <Select
                  value={requirementForm.price_type}
                  onChange={(event) =>
                    setRequirementForm({
                      ...requirementForm,
                      price_type: event.target.value as 'indicative' | 'confirmed',
                    })
                  }
                  options={[
                    { value: 'indicative', label: 'Indicative expectation' },
                    { value: 'confirmed', label: 'Confirmed procurement offer' },
                  ]}
                />
              </Field>
              <Field label="Collection / procurement location">
                <Input value={requirementForm.collection_location} onChange={(event) => setRequirementForm({ ...requirementForm, collection_location: event.target.value })} />
              </Field>
              <Field label="Maximum moisture (%)" hint="Leave blank when not applicable.">
                <Input type="number" min="0" max="100" value={requirementForm.moisture_max_pct} onChange={(event) => setRequirementForm({ ...requirementForm, moisture_max_pct: event.target.value })} />
              </Field>
              <Field label="Preferred state">
                <Input value={requirementForm.preferred_state} onChange={(event) => setRequirementForm({ ...requirementForm, preferred_state: event.target.value })} />
              </Field>
              <Field label="Preferred district">
                <Input value={requirementForm.preferred_district} onChange={(event) => setRequirementForm({ ...requirementForm, preferred_district: event.target.value })} />
              </Field>
              <Field label="Maximum distance (km)">
                <Input type="number" min="0" value={requirementForm.max_distance_km} onChange={(event) => setRequirementForm({ ...requirementForm, max_distance_km: event.target.value })} />
              </Field>
              <Field label="Processing purpose">
                <Input value={requirementForm.processing_purpose} onChange={(event) => setRequirementForm({ ...requirementForm, processing_purpose: event.target.value })} />
              </Field>
              <Field label="Quality requirements" hint="Grade, defects or handling expectations.">
                <Input value={requirementForm.quality_requirements} onChange={(event) => setRequirementForm({ ...requirementForm, quality_requirements: event.target.value })} />
              </Field>
              <Field label="Valid from">
                <Input type="date" value={requirementForm.valid_from} onChange={(event) => setRequirementForm({ ...requirementForm, valid_from: event.target.value })} />
              </Field>
              <Field label="Procurement deadline" hint="Required before publishing. Defaults to 90 days.">
                <Input type="date" value={requirementForm.valid_to} onChange={(event) => setRequirementForm({ ...requirementForm, valid_to: event.target.value })} />
              </Field>
              {!editingRequirement && (
                <Field label="Save as">
                  <Select
                    value={requirementForm.status}
                    onChange={(event) =>
                      setRequirementForm({
                        ...requirementForm,
                        status: event.target.value as 'draft' | 'published',
                      })
                    }
                    options={[
                      { value: 'published', label: 'Publish now' },
                      { value: 'draft', label: 'Save as draft' },
                    ]}
                  />
                </Field>
              )}
            </div>
            <p className="text-[11px] text-[#64806F]">
              Quantities are recorded in kilograms and prices in INR per kilogram. Publishing
              requires a verified, active industry and a future procurement deadline.
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setRequirementForm(null)}>
                Cancel
              </Button>
              <Button loading={savingRequirement} onClick={() => void saveRequirement()}>
                {editingRequirement
                  ? 'Save changes'
                  : requirementForm.status === 'draft'
                    ? 'Save draft'
                    : 'Publish requirement'}
              </Button>
            </div>
          </div>
        )}
      </Modal>

      {/* Requirement history */}
      <Modal
        isOpen={Boolean(requirementHistoryTarget)}
        onClose={() => setRequirementHistoryTarget(null)}
        title="Requirement history"
        subtitle={requirementHistoryTarget?.title ?? undefined}
        maxWidth="max-w-2xl"
      >
        <div className="max-h-[70vh] space-y-3 overflow-y-auto px-6 py-4">
          {requirementHistoryError && <Notice tone="warning">{requirementHistoryError}</Notice>}
          {requirementHistoryLoading ? (
            <LoadingState label="Loading requirement history…" />
          ) : requirementHistory.length === 0 ? (
            <p className="text-[12px] text-[#64806F]">No history has been recorded yet.</p>
          ) : (
            <ol className="space-y-2">
              {requirementHistory.map((event) => (
                <li key={event.id} className="rounded-xl border border-[#DFEBE3] bg-[#FAFCFB] p-3 text-[12px] text-[#3D6450]">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold uppercase tracking-wide text-[#0B3D23]">
                      {event.action.replace(/_/g, ' ')}
                    </span>
                    <span className="text-[11px] text-[#64806F]">
                      {event.created_at.slice(0, 19).replace('T', ' ')}
                    </span>
                  </div>
                  <p>
                    {event.from_status ? requirementStatusLabel(event.from_status) : 'New'} →{' '}
                    {event.to_status ? requirementStatusLabel(event.to_status) : '—'}
                    {event.actor_role ? ` · ${event.actor_role}` : ''}
                  </p>
                  {event.reason && <p className="text-[#64806F]">{event.reason}</p>}
                  {event.changes && (
                    <pre className="mt-1 overflow-x-auto whitespace-pre-wrap break-words rounded bg-[#F3F7F4] p-2 text-[10.5px] text-[#4B6B58]">
                      {event.changes}
                    </pre>
                  )}
                </li>
              ))}
            </ol>
          )}
        </div>
      </Modal>

      {/* Administrator verification decision */}
      <Modal
        isOpen={Boolean(decisionTarget)}
        onClose={() => setDecisionTarget(null)}
        title={decisionApproved ? 'Approve industry' : 'Reject industry'}
        subtitle={decisionTarget?.industry_name}
        maxWidth="max-w-xl"
      >
        {decisionTarget && (
          <div className="space-y-3 px-6 py-4">
            <Notice tone={decisionApproved ? 'success' : 'warning'}>
              {decisionApproved
                ? 'Approval requires a real evidence reference that you have actually checked. It is stored in the approval history.'
                : 'Rejection requires a reason. The owner will see it as the review note.'}
            </Notice>
            {decisionApproved && (
              <>
                <Field label="Evidence type">
                  <Select
                    value={decisionForm.evidence_type}
                    onChange={(event) => setDecisionForm({ ...decisionForm, evidence_type: event.target.value })}
                    options={[
                      { value: 'registry_certificate', label: 'Business registration certificate' },
                      { value: 'gst_certificate', label: 'GST registration certificate' },
                      { value: 'site_visit', label: 'Documented site visit' },
                      { value: 'official_registry_lookup', label: 'Official registry lookup' },
                      { value: 'other', label: 'Other checked evidence' },
                    ]}
                  />
                </Field>
                <Field label="Evidence reference" required hint="Certificate number, registry reference or visit report id.">
                  <Input
                    value={decisionForm.evidence_reference}
                    onChange={(event) => setDecisionForm({ ...decisionForm, evidence_reference: event.target.value })}
                  />
                </Field>
              </>
            )}
            {!decisionApproved && (
              <Field label="Rejection reason" required>
                <Textarea
                  rows={3}
                  value={decisionForm.reason}
                  onChange={(event) => setDecisionForm({ ...decisionForm, reason: event.target.value })}
                />
              </Field>
            )}
            <Field label="Internal notes">
              <Textarea
                rows={2}
                value={decisionForm.notes}
                onChange={(event) => setDecisionForm({ ...decisionForm, notes: event.target.value })}
              />
            </Field>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setDecisionTarget(null)}>
                Cancel
              </Button>
              <Button
                variant={decisionApproved ? 'primary' : 'danger'}
                loading={savingDecision}
                onClick={() => void submitDecision()}
              >
                {decisionApproved ? 'Approve industry' : 'Reject industry'}
              </Button>
            </div>
          </div>
        )}
      </Modal>

      {/* Verification history */}
      <Modal
        isOpen={Boolean(historyTarget)}
        onClose={() => setHistoryTarget(null)}
        title="Verification history"
        subtitle={historyTarget?.industry_name}
        maxWidth="max-w-2xl"
      >
        <div className="max-h-[70vh] space-y-3 overflow-y-auto px-6 py-4">
          {historyLoading && <LoadingState label="Loading approval history…" />}
          {historyError && <ErrorState title="Could not load history" message={historyError} />}
          {!historyLoading && !historyError && historyItems.length === 0 && (
            <EmptyState
              title="No verification events"
              message="This facility has not been submitted for review yet."
              icon={<BadgeCheck className="h-6 w-6" />}
            />
          )}
          {historyItems.map((event) => (
            <div key={event.id} className="rounded-xl border border-[#DFEBE3] bg-[#FAFCFB] p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-[12px] font-extrabold capitalize text-[#0B3D23]">
                  {event.action.replace(/_/g, ' ')}
                </p>
                <span className="text-[10.5px] text-[#64806F]">
                  {new Date(event.created_at).toLocaleString()}
                </span>
              </div>
              <p className="mt-1 text-[11px] text-[#3D6450]">
                {event.from_state ? `${event.from_state.replace(/_/g, ' ')} → ` : ''}
                {(event.to_state ?? 'unknown').replace(/_/g, ' ')} · actor {event.actor_role ?? 'system'}
              </p>
              {event.reason && <p className="mt-1 text-[11px] text-[#8A3B3B]">Reason: {event.reason}</p>}
              {event.evidence_reference && (
                <p className="mt-1 text-[11px] text-[#204836]">
                  Evidence: {event.evidence_type ?? 'recorded'} · {event.evidence_reference}
                </p>
              )}
              {event.notes && <p className="mt-1 text-[11px] text-[#64806F]">{event.notes}</p>}
            </div>
          ))}
        </div>
      </Modal>

      {/* Requirement -> matching farmer listings */}
      <Modal
        isOpen={Boolean(listingMatchTarget)}
        onClose={() => {
          setListingMatchTarget(null);
          setListingMatchItems([]);
          setExpandedListingMatch(null);
        }}
        title="Matching farmer listings"
        subtitle={listingMatchTarget?.title ?? undefined}
        maxWidth="max-w-3xl"
      >
        <div className="max-h-[75vh] space-y-4 overflow-y-auto px-6 py-4">
          <p className="text-[11px] text-[#64806F]">
            Published listings are compared with this requirement. Farmer identity and contact
            details are never shown here. A match is not a purchase agreement.
          </p>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <Field label="State">
              <Input
                value={listingMatchFilters.state}
                onChange={(event) =>
                  setListingMatchFilters((current) => ({ ...current, state: event.target.value }))
                }
                placeholder="Any state"
              />
            </Field>
            <Field label="District">
              <Input
                value={listingMatchFilters.district}
                onChange={(event) =>
                  setListingMatchFilters((current) => ({
                    ...current,
                    district: event.target.value,
                  }))
                }
                placeholder="Any district"
              />
            </Field>
            <Field label="Grade">
              <Select
                value={listingMatchFilters.grade}
                onChange={(event) =>
                  setListingMatchFilters((current) => ({ ...current, grade: event.target.value }))
                }
                options={[
                  { value: '', label: 'Any grade' },
                  { value: 'A', label: 'Grade A' },
                  { value: 'B', label: 'Grade B' },
                  { value: 'C', label: 'Grade C' },
                ]}
              />
            </Field>
            <Field label="Minimum quantity (kg)">
              <Input
                type="number"
                min="0"
                value={listingMatchFilters.minQuantityKg}
                onChange={(event) =>
                  setListingMatchFilters((current) => ({
                    ...current,
                    minQuantityKg: event.target.value,
                  }))
                }
                placeholder="Any quantity"
              />
            </Field>
            <Field label="Minimum score">
              <Input
                type="number"
                min="0"
                max="100"
                value={listingMatchFilters.minScore}
                onChange={(event) =>
                  setListingMatchFilters((current) => ({
                    ...current,
                    minScore: event.target.value,
                  }))
                }
                placeholder="Any score"
              />
            </Field>
            <Field label="Sort by">
              <Select
                value={listingMatchSort}
                onChange={(event) => setListingMatchSort(event.target.value as MatchSort)}
                options={[
                  { value: 'score', label: 'Best score first' },
                  { value: 'distance', label: 'Nearest first' },
                ]}
              />
            </Field>
          </div>

          {listingMatchLoading && <LoadingState label="Matching published listings…" />}
          {listingMatchError && <ErrorState title="Could not load matching listings" message={listingMatchError} />}

          {!listingMatchLoading && !listingMatchError && visibleListingMatches.length === 0 && (
            <EmptyState
              title={
                listingMatchItems.length === 0
                  ? 'No published listing matches this requirement yet'
                  : 'No listings match the selected filters'
              }
              message={
                listingMatchItems.length === 0
                  ? 'Only currently published, unexpired listings are compared. Nothing is invented to fill the list.'
                  : 'Clear a filter to see the evaluated listings again.'
              }
              icon={<Building2 className="h-6 w-6" />}
            />
          )}

          {visibleListingMatches.map((item) => (
            <Card key={item.listing_code} className="border-[#DFEBE3]">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-extrabold text-[#0B3D23]">
                      {item.title || `${cropLabel(item.crop_id)} listing`}
                    </h3>
                    <Chip tone={matchStatusTone(item.match_status)}>
                      {matchStatusLabel(item.match_status)}
                    </Chip>
                    {item.match_score != null && (
                      <span className="text-[11px] font-bold text-[#4F7360]">
                        Score {item.match_score}
                      </span>
                    )}
                    <Chip tone={item.eligible ? 'success' : 'neutral'}>
                      {item.eligible ? 'Eligible' : 'Not eligible'}
                    </Chip>
                  </div>
                  <p className="mt-1 text-[11px] text-[#64806F]">
                    {item.listing_code} · {cropLabel(item.crop_id)}
                    {item.variety ? ` · ${item.variety}` : ''} · grade {item.grade ?? 'ungraded'} ·{' '}
                    {Number(item.quantity_kg).toLocaleString('en-IN')} kg
                    {item.unit !== 'kg' ? ` (entered as ${item.unit})` : ''}
                  </p>
                  <p className="text-[11px] text-[#64806F]">
                    {item.district ?? 'District not published'}
                    {item.state ? `, ${item.state}` : ''}
                    {item.village ? ` · ${item.village}` : ''}
                    {item.collection_location ? ` · ${item.collection_location}` : ''}
                  </p>
                  <p className="text-[11px] text-[#64806F]">
                    Price {formatPricePerKg(item.asking_price_per_kg)} · freshness{' '}
                    {item.freshness_label ?? 'not declared'} ·{' '}
                    {formatDistanceKm(item.distance_km)}
                  </p>
                  <p className="text-[11px] text-[#64806F]">
                    Quality: {qualitySourceLabel(item.quality_source)}
                    {item.quality_certified ? ' · independently certified' : ' · not laboratory-certified'}
                  </p>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    setExpandedListingMatch(
                      expandedListingMatch === item.listing_id ? null : item.listing_id,
                    )
                  }
                >
                  {expandedListingMatch === item.listing_id ? 'Hide details' : 'Why this listing'}
                </Button>
              </div>

              {expandedListingMatch === item.listing_id && (
                <div className="mt-4 space-y-3 border-t border-[#EEF5F0] pt-3">
                  <p className="text-[11px] text-[#204836]">{item.explanation}</p>
                  {item.score_breakdown.length > 0 && (
                    <ul className="space-y-1">
                      {item.score_breakdown.map((factor) => (
                        <li key={factor.factor} className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#3D6450]">
                          <span>
                            <span className="font-bold">{factor.label}</span> · {factor.detail}
                          </span>
                          <Chip tone={factorStatusTone(factor.status)}>
                            {factorStatusLabel(factor.status)} ({factor.weight})
                          </Chip>
                        </li>
                      ))}
                    </ul>
                  )}
                  {item.unmet_requirements.length > 0 && (
                    <p className="text-[11px] text-[#8A3B3B]">
                      Unmet requirements: {item.unmet_requirements.join(', ')}
                    </p>
                  )}
                  {item.missing_information.length > 0 && (
                    <p className="text-[11px] text-[#92400E]">
                      Missing information: {item.missing_information.join(', ')} (treated as
                      unknown, not as a pass)
                    </p>
                  )}
                  <p className="text-[10.5px] italic text-[#64806F]">{item.disclaimer}</p>
                </div>
              )}
            </Card>
          ))}
        </div>
      </Modal>

      {/* Enquiry action */}
      <Modal
        isOpen={Boolean(enquiryAction)}
        onClose={() => {
          if (enquirySaving) return;
          setEnquiryAction(null);
          setEnquiryFormError(null);
        }}
        title={enquiryAction ? ENQUIRY_ACTION_COPY[enquiryAction.mode].title : 'Enquiry'}
        subtitle={
          enquiryAction?.enquiry
            ? enquiryAction.enquiry.enquiry_code + ' · ' + enquiryStatusLabel(enquiryAction.enquiry.status)
            : enquiryAction?.industryName
        }
        maxWidth="max-w-xl"
      >
        {enquiryAction && (
          <div className="space-y-4">
            <p className="text-[11px] leading-relaxed text-[#3D6450]">
              {ENQUIRY_ACTION_COPY[enquiryAction.mode].description}
            </p>

            {enquiryAction.mode === 'create' && (
              <div className="rounded-xl bg-[#F7FBF8] p-3 text-[11px] text-[#3D6450]">
                <p>
                  <span className="font-bold">Listing:</span> {enquiryAction.listingCode}
                </p>
                <p>
                  <span className="font-bold">Requirement:</span> #{enquiryAction.requirementId}
                  {enquiryAction.industryName ? ' · ' + enquiryAction.industryName : ''}
                </p>
              </div>
            )}

            {enquiryAction.enquiry && (
              <div className="rounded-xl bg-[#F7FBF8] p-3 text-[11px] text-[#3D6450]">
                <p>
                  <span className="font-bold">
                    {role === 'farmer' ? 'Industry:' : 'Farmer:'}
                  </span>{' '}
                  {role === 'farmer'
                    ? enquiryAction.enquiry.industry_name
                    : enquiryAction.enquiry.farmer_name ?? 'Farmer' +
                      (enquiryAction.enquiry.farmer_code
                        ? ' · ' + enquiryAction.enquiry.farmer_code
                        : '')}
                </p>
                <p>
                  <span className="font-bold">Listing:</span> {enquiryAction.enquiry.listing_code}
                </p>
                {enquiryAction.enquiry.last_response && (
                  <p>
                    <span className="font-bold">Last industry response:</span>{' '}
                    {enquiryAction.enquiry.last_response}
                  </p>
                )}
              </div>
            )}

            {ENQUIRY_ACTION_COPY[enquiryAction.mode].reason && (
              <Field
                label={
                  enquiryAction.mode === 'reject'
                    ? 'Reason for rejection'
                    : 'Information needed'
                }
                required
                hint="Maximum 2,000 characters. This is shown to the other party."
              >
                <Textarea
                  value={enquiryReason}
                  onChange={(event) => setEnquiryReason(event.target.value)}
                  maxLength={2000}
                  rows={4}
                  placeholder={
                    enquiryAction.mode === 'reject'
                      ? 'Explain why this enquiry cannot proceed.'
                      : 'Describe exactly what information the farmer should provide.'
                  }
                />
              </Field>
            )}

            {!ENQUIRY_ACTION_COPY[enquiryAction.mode].reason &&
              ENQUIRY_ACTION_COPY[enquiryAction.mode].message && (
                <Field
                  label={
                    enquiryAction.mode === 'accept' || enquiryAction.mode === 'withdraw'
                      ? 'Message (optional)'
                      : 'Message'
                  }
                  required={
                    !['create', 'accept', 'withdraw'].includes(enquiryAction.mode)
                  }
                  hint="Maximum 2,000 characters."
                >
                  <Textarea
                    value={enquiryMessage}
                    onChange={(event) => setEnquiryMessage(event.target.value)}
                    maxLength={2000}
                    rows={4}
                    placeholder={
                      enquiryAction.mode === 'information'
                        ? 'Provide the information the industry requested.'
                        : 'Write a message about this enquiry.'
                    }
                  />
                </Field>
              )}

            {ENQUIRY_ACTION_COPY[enquiryAction.mode].important && (
              <Checkbox
                checked={enquiryConfirmed}
                onChange={(event) => setEnquiryConfirmed(event.target.checked)}
                label={
                  enquiryAction.mode === 'accept'
                    ? 'I understand that acceptance records interest only, not a purchase, contract or committed quantity.'
                    : enquiryAction.mode === 'reject'
                      ? 'I understand that rejection is final and cannot be undone.'
                      : 'I understand that withdrawal is final and this enquiry cannot be reopened.'
                }
              />
            )}

            {enquiryFormError && <Notice tone="warning">{enquiryFormError}</Notice>}

            <div className="flex flex-wrap items-center justify-end gap-2">
              <Button
                variant="outline"
                onClick={() => {
                  setEnquiryAction(null);
                  setEnquiryFormError(null);
                }}
                disabled={enquirySaving}
              >
                Cancel
              </Button>
              <Button
                loading={enquirySaving}
                variant={enquiryAction.mode === 'reject' ? 'danger' : 'primary'}
                onClick={() => void submitEnquiryAction()}
              >
                {ENQUIRY_ACTION_COPY[enquiryAction.mode].submitLabel}
              </Button>
            </div>
          </div>
        )}
      </Modal>

      {/* Enquiry history */}
      <Modal
        isOpen={Boolean(enquiryHistoryTarget)}
        onClose={() => setEnquiryHistoryTarget(null)}
        title="Enquiry history"
        subtitle={
          enquiryHistoryTarget
            ? enquiryHistoryTarget.enquiry_code + ' · ' + enquiryStatusLabel(enquiryHistoryTarget.status)
            : undefined
        }
        maxWidth="max-w-2xl"
      >
        <div className="max-h-[70vh] space-y-3 overflow-y-auto px-1 py-1">
          {enquiryHistoryLoading && <LoadingState label="Loading enquiry history…" />}
          {enquiryHistoryError && <ErrorState title="Could not load history" message={enquiryHistoryError} />}
          {!enquiryHistoryLoading && !enquiryHistoryError && enquiryHistory.length === 0 && (
            <EmptyState
              title="No history events"
              message="Nothing has been recorded for this enquiry yet."
              icon={<MessageSquare className="h-6 w-6" />}
            />
          )}
          {enquiryHistory.map((event) => (
            <div
              key={event.id}
              className="rounded-xl border border-[#E3EDE6] bg-[#FAFDFB] p-3 text-[11px] text-[#3D6450]"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-extrabold text-[#204836]">
                  {enquiryEventLabel(event.action)}
                </p>
                <span className="text-[10.5px] text-[#7C9588]">
                  {event.created_at?.replace('T', ' ') ?? ''}
                </span>
              </div>
              <p className="mt-1 text-[10.5px] text-[#64806F]">
                {enquiryActorLabel(event.actor_role)}
                {event.from_status || event.to_status
                  ? ` · ${event.from_status ?? 'new'} → ${event.to_status ?? 'unchanged'}`
                  : ''}
              </p>
              {event.reason && (
                <p className="mt-1">
                  <span className="font-bold">Reason:</span> {event.reason}
                </p>
              )}
              {event.message && (
                <p className="mt-1">
                  <span className="font-bold">Message:</span> {event.message}
                </p>
              )}
            </div>
          ))}
        </div>
      </Modal>
    </div>
  );
};
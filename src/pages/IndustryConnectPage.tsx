import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  BadgeCheck,
  Building2,
  CheckCircle2,
  Compass,
  Handshake,
  MapPin,
  Phone,
  RefreshCw,
  Search,
  SlidersHorizontal,
  Sparkles,
  Store,
  XCircle,
} from 'lucide-react';
import { useAuth } from '../lib/auth';
import { ProvenanceInfo } from '../components/common/ProvenanceInfo';
import { api } from '../lib/apiClient';
import {
  INDUSTRY_CATEGORY_OPTIONS,
  Industry,
  IndustryRequirement,
  MatchResult,
  categoryLabel,
  formatDistance,
  formatPricePerKg,
  formatQuantityRange,
  formatValidity,
  gradeList,
  isVerified,
  matchStatusLabel,
  matchStatusTone,
  requirementIsLive,
  sortMatches,
  verificationLabel,
  verificationTone,
} from '../lib/industries';
import {
  adminDeactivateIndustry,
  createRequirement,
  deactivateRequirement,
  listIndustries,
  listMyIndustries,
  listPendingIndustries,
  matchListing,
  updateIndustry,
  updateRequirement,
  verifyIndustry,
} from '../services/industriesApi';
import { getCrops, CropSummary } from '../services/api';
import { ProduceListing } from '../data/types';
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Input,
  LoadingState,
  Notice,
  PageHeader,
  SectionCard,
  Select,
  StatCard,
  Tabs,
  Textarea,
} from '../components/ui';
import { Modal } from '../components/common/Modal';
import { ROUTES } from '../app/paths';

type TabId = 'discover' | 'mine' | 'verify';

const STATUS_CLASSES: Record<string, string> = {
  success: 'bg-[#DCFCE7] text-[#15803D] border-[#C2ECCF]',
  warning: 'bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]',
  danger: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
  info: 'bg-[#E0F2FE] text-[#075985] border-[#BAE6FD]',
  neutral: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]',
};

const Chip: React.FC<{ tone: string; children: React.ReactNode }> = ({ tone, children }) => (
  <span
    className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-bold ${
      STATUS_CLASSES[tone] ?? STATUS_CLASSES.neutral
    }`}
  >
    {children}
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
  pickup_available:
    industry?.pickup_available == null ? '' : industry.pickup_available ? 'yes' : 'no',
});

interface RequirementFormState {
  crop_id: string;
  variety: string;
  required_grades: string;
  min_freshness_pct: string;
  min_quantity_kg: string;
  max_quantity_kg: string;
  offered_price_per_kg: string;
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
  min_quantity_kg: requirement?.min_quantity_kg != null ? String(requirement.min_quantity_kg) : '',
  max_quantity_kg: requirement?.max_quantity_kg != null ? String(requirement.max_quantity_kg) : '',
  offered_price_per_kg:
    requirement?.offered_price_per_kg != null ? String(requirement.offered_price_per_kg) : '',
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
  const { user } = useAuth();
  const navigate = useNavigate();
  const role = user?.role;

  const tabs = useMemo(() => {
    const items = [{ id: 'discover', label: 'Discover industries', badge: undefined as React.ReactNode }];
    if (role === 'buyer' || role === 'admin') {
      items.push({ id: 'mine', label: 'My industry', badge: undefined });
    }
    if (role === 'admin') {
      items.push({ id: 'verify', label: 'Verification queue', badge: undefined });
    }
    return items;
  }, [role]);

  const [tab, setTab] = useState<TabId>('discover');
  const [crops, setCrops] = useState<CropSummary[]>([]);
  const [notice, setNotice] = useState<{ kind: 'success' | 'error'; text: string } | null>(null);

  // Directory state
  const [industries, setIndustries] = useState<Industry[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [cropFilter, setCropFilter] = useState('');
  const [stateFilter, setStateFilter] = useState('');
  const [districtFilter, setDistrictFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [verifiedOnly, setVerifiedOnly] = useState(false);

  // Matching state
  const [listings, setListings] = useState<ProduceListing[]>([]);
  const [listingCode, setListingCode] = useState('');
  const [matches, setMatches] = useState<MatchResult[]>([]);
  const [matchLoading, setMatchLoading] = useState(false);
  const [matchError, setMatchError] = useState<string | null>(null);
  const [matchRan, setMatchRan] = useState(false);
  const [expandedMatch, setExpandedMatch] = useState<number | null>(null);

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

  // Admin state
  const [pending, setPending] = useState<Industry[]>([]);
  const [pendingLoading, setPendingLoading] = useState(false);
  const [pendingError, setPendingError] = useState<string | null>(null);
  const [verifyingId, setVerifyingId] = useState<number | null>(null);

  const cropLabel = useCallback(
    (cropId: string) => crops.find((crop) => crop.crop_id === cropId)?.common_name ?? cropId,
    [crops],
  );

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
        search: search || undefined,
        page_size: 50,
      });
      setIndustries(response.items ?? []);
      setTotal(response.total ?? 0);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [cropFilter, stateFilter, districtFilter, categoryFilter, verifiedOnly, search]);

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
      min_quantity_kg: numberOrNull(requirementForm.min_quantity_kg) ?? 0,
      max_quantity_kg: numberOrNull(requirementForm.max_quantity_kg),
      offered_price_per_kg: numberOrNull(requirementForm.offered_price_per_kg),
      preferred_state: textOrNull(requirementForm.preferred_state),
      preferred_district: textOrNull(requirementForm.preferred_district),
      max_distance_km: numberOrNull(requirementForm.max_distance_km),
      processing_purpose: textOrNull(requirementForm.processing_purpose),
      valid_from: textOrNull(requirementForm.valid_from),
      valid_to: textOrNull(requirementForm.valid_to),
    };
    try {
      if (!payload.crop_id) throw new Error('Select a crop for the requirement.');
      if (editingRequirement) {
        await updateRequirement(editingRequirement.id, payload);
      } else {
        await createRequirement(requirementTarget.id, payload);
      }
      setRequirementForm(null);
      setEditingRequirement(null);
      setRequirementTarget(null);
      setNotice({ kind: 'success', text: 'Procurement requirement saved.' });
      await loadMine();
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSavingRequirement(false);
    }
  };

  const retireRequirement = async (requirement: IndustryRequirement) => {
    setNotice(null);
    try {
      await deactivateRequirement(requirement.id);
      setNotice({ kind: 'success', text: 'Requirement deactivated.' });
      await loadMine();
    } catch (err) {
      setNotice({ kind: 'error', text: errorMessage(err) });
    }
  };

  const review = async (industry: Industry, approved: boolean) => {
    setVerifyingId(industry.id);
    setNotice(null);
    try {
      await verifyIndustry(industry.id, approved);
      setNotice({
        kind: 'success',
        text: approved ? 'Industry verified.' : 'Industry rejected.',
      });
      await loadPending();
      await loadDirectory();
    } catch (err) {
      setNotice({ kind: 'error', text: errorMessage(err) });
    } finally {
      setVerifyingId(null);
    }
  };

  const suspend = async (industry: Industry) => {
    setVerifyingId(industry.id);
    setNotice(null);
    try {
      await adminDeactivateIndustry(industry.id);
      setNotice({ kind: 'success', text: 'Industry deactivated by administrator.' });
      await loadPending();
      await loadDirectory();
    } catch (err) {
      setNotice({ kind: 'error', text: errorMessage(err) });
    } finally {
      setVerifyingId(null);
    }
  };

  const cropOptions = useMemo(
    () => crops.map((crop) => ({ value: crop.crop_id, label: crop.common_name })),
    [crops],
  );

  const matchedCount = matches.filter((item) => item.match_status === 'matched').length;
  const partialCount = matches.filter((item) => item.match_status === 'partial').length;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Buyer ecosystem"
        title="Industry Connect"
        icon={<Handshake className="h-6 w-6" />}
        subtitle="Verified processing units and bulk buyers publish real procurement requirements. Matching compares your declared lot against those requirements and explains every outcome."
        actions={
          <Button variant="outline" icon={<RefreshCw className="h-3.5 w-3.5" />} onClick={() => void loadDirectory()}>
            Refresh
          </Button>
        }
        meta={
          <>
            <Chip tone="info">{total} listed facilities</Chip>
            <Chip tone="neutral">Demonstration records are labelled and never verified</Chip>
          </>
        }
      />

      {notice && (
        <Notice tone={notice.kind === 'error' ? 'warning' : 'success'}>
          <div className="flex items-start justify-between gap-3">
            <span>{notice.text}</span>
            <button
              type="button"
              onClick={() => setNotice(null)}
              className="shrink-0 text-[11px] font-bold underline"
            >
              Dismiss
            </button>
          </div>
        </Notice>
      )}

      <Tabs items={tabs} active={tab} onChange={(id) => setTab(id as TabId)} />

      {tab === 'discover' && (
        <div className="space-y-6">
          {role === 'farmer' && (
            <SectionCard
              title="Match one of your listings"
              subtitle="Matching is a comparison against published requirements, not a purchase offer."
              icon={<Sparkles className="h-5 w-5" />}
            >
              <div className="grid gap-4 sm:grid-cols-[1fr_auto] sm:items-end">
                <Field label="Produce listing" hint="Only your own saved listings are available.">
                  <Select
                    value={listingCode}
                    onChange={(event) => setListingCode(event.target.value)}
                    placeholder="Select a listing"
                    options={listings.map((listing) => ({
                      value: listing.listing_code,
                      label: `${cropLabel(listing.crop_id)} · ${Number(listing.quantity_kg).toLocaleString(
                        'en-IN',
                      )} kg · ${listing.grade ?? 'ungraded'}`,
                    }))}
                  />
                </Field>
                <Button onClick={() => void runMatch()} loading={matchLoading} disabled={!listingCode}>
                  Run match
                </Button>
              </div>

              {matchError && <ErrorState title="Matching failed" message={matchError} className="mt-4" />}

              {matchRan && !matchLoading && (
                <>
                  <div className="mt-5 grid gap-3 sm:grid-cols-3">
                    <StatCard label="Full matches" value={matchedCount} tone="positive" icon={<CheckCircle2 className="h-4 w-4" />} />
                    <StatCard label="Need more information" value={partialCount} tone="warning" icon={<SlidersHorizontal className="h-4 w-4" />} />
                    <StatCard label="Evaluated requirements" value={matches.length} icon={<Compass className="h-4 w-4" />} />
                  </div>

                  {matches.length === 0 ? (
                    <EmptyState
                      className="mt-4"
                      title="No verified industry requirement covers this lot"
                      message="No active requirement published by a verified facility matches this crop. This is an honest empty result — nothing is invented to fill the list."
                      icon={<Building2 className="h-6 w-6" />}
                    />
                  ) : (
                    <div className="mt-4 space-y-3">
                      {matches.map((result) => (
                        <Card key={`${result.industry_id}-${result.requirement_id}`} className="border-[#DFEBE3]">
                          <div className="flex flex-wrap items-start justify-between gap-3">
                            <div className="min-w-0">
                              <div className="flex flex-wrap items-center gap-2">
                                <h3 className="text-sm font-extrabold text-[#0B3D23]">{result.industry_name}</h3>
                                <Chip tone={matchStatusTone(result.match_status)}>{matchStatusLabel(result.match_status)}</Chip>
                                {result.match_score != null && (
                                  <span className="text-[11px] font-bold text-[#4F7360]">Score {result.match_score}</span>
                                )}
                              </div>
                              <p className="mt-1 text-[11px] text-[#64806F]">
                                {categoryLabel(result.industry_category)}
                                {result.district ? ` · ${result.district}` : ''}
                                {result.state ? `, ${result.state}` : ''}
                              </p>
                            </div>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() =>
                                setExpandedMatch(
                                  expandedMatch === result.requirement_id ? null : result.requirement_id,
                                )
                              }
                            >
                              {expandedMatch === result.requirement_id ? 'Hide reasons' : 'Why this result'}
                            </Button>
                          </div>

                          {expandedMatch === result.requirement_id && (
                            <div className="mt-4 space-y-3 border-t border-[#EEF5F0] pt-3">
                              {result.matched_criteria.length > 0 && (
                                <div>
                                  <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#15803D]">
                                    Matched ({result.matched_criteria.length})
                                  </p>
                                  <ul className="mt-1 space-y-0.5">
                                    {result.matched_criteria.map((criterion) => (
                                      <li key={criterion.criterion} className="text-[11px] text-[#3D6450]">
                                        <span className="font-bold capitalize">{criterion.criterion}</span> · {criterion.detail}
                                      </li>
                                    ))}
                                  </ul>
                                </div>
                              )}
                              {result.unmatched_criteria.length > 0 && (
                                <div>
                                  <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#B91C1C]">
                                    Not satisfied ({result.unmatched_criteria.length})
                                  </p>
                                  <ul className="mt-1 space-y-0.5">
                                    {result.unmatched_criteria.map((criterion) => (
                                      <li key={criterion.criterion} className="text-[11px] text-[#8A3B3B]">
                                        <span className="font-bold capitalize">{criterion.criterion}</span> · {criterion.detail}
                                      </li>
                                    ))}
                                  </ul>
                                </div>
                              )}
                              {result.missing_information.length > 0 && (
                                <p className="text-[11px] text-[#92400E]">
                                  Missing information: {result.missing_information.join(', ')}
                                </p>
                              )}
                              {result.contact_available && (
                                <p className="flex flex-wrap items-center gap-3 text-[11px] text-[#204836]">
                                  {result.contact_phone && (
                                    <span className="inline-flex items-center gap-1">
                                      <Phone className="h-3 w-3" /> {result.contact_phone}
                                    </span>
                                  )}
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
                </>
              )}
            </SectionCard>
          )}

          <SectionCard
            title="Industry directory"
            subtitle="Filter by crop, location and processing category. Contact details appear only for verified facilities."
            icon={<Building2 className="h-5 w-5" />}
            actions={
              <span className="text-[11px] font-semibold text-[#4F7360]">
                Showing {industries.length} of {total}
              </span>
            }
          >
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              <Field label="Search">
                <Input
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Industry name"
                  leadingIcon={<Search className="h-4 w-4" />}
                />
              </Field>
              <Field label="Crop">
                <Select
                  value={cropFilter}
                  onChange={(event) => setCropFilter(event.target.value)}
                  options={[{ value: '', label: 'All crops' }, ...cropOptions]}
                />
              </Field>
              <Field label="Processing category">
                <Select
                  value={categoryFilter}
                  onChange={(event) => setCategoryFilter(event.target.value)}
                  options={[{ value: '', label: 'All categories' }, ...INDUSTRY_CATEGORY_OPTIONS]}
                />
              </Field>
              <Field label="State">
                <Input value={stateFilter} onChange={(event) => setStateFilter(event.target.value)} placeholder="e.g. Karnataka" />
              </Field>
              <Field label="District">
                <Input value={districtFilter} onChange={(event) => setDistrictFilter(event.target.value)} placeholder="e.g. Kolar" />
              </Field>
              <Field label="Verification" hint="Only administrator-verified facilities.">
                <Select
                  value={verifiedOnly ? 'yes' : 'all'}
                  onChange={(event) => setVerifiedOnly(event.target.value === 'yes')}
                  options={[
                    { value: 'all', label: 'All listed records' },
                    { value: 'yes', label: 'Verified only' },
                  ]}
                />
              </Field>
            </div>

            <div className="mt-5">
              {loading ? (
                <LoadingState label="Loading industry directory…" />
              ) : error ? (
                <ErrorState title="Could not load industries" message={error} onRetry={() => void loadDirectory()} />
              ) : industries.length === 0 ? (
                <EmptyState
                  title="No industry matches these filters"
                  message="The directory only shows real buyer registrations. Try clearing filters or removing the verified-only restriction."
                  icon={<Store className="h-6 w-6" />}
                />
              ) : (
                <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                  {industries.map((industry) => (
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
              )}
            </div>
          </SectionCard>
        </div>
      )}

      {tab === 'mine' && (
        <div className="space-y-6">
          {mineError && <ErrorState title="Could not load your industries" message={mineError} onRetry={() => void loadMine()} />}
          {mineLoading ? (
            <LoadingState label="Loading your facilities…" />
          ) : myIndustries.length === 0 ? (
            <EmptyState
              title="No industry linked to this account"
              message="A buyer account is created with one facility. If it is missing, contact an administrator."
              icon={<Building2 className="h-6 w-6" />}
            />
          ) : (
            myIndustries.map((industry) => (
              <SectionCard
                key={industry.id}
                title={industry.industry_name}
                subtitle={`${categoryLabel(industry.category)} · ${[industry.district, industry.state].filter(Boolean).join(', ') || 'Location not set'}`}
                icon={<Building2 className="h-5 w-5" />}
                actions={
                  <>
                    <Chip tone={verificationTone(industry.verification)}>{verificationLabel(industry.verification)}</Chip>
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
                  </>
                }
              >
                {industry.is_demonstration && (
                  <Notice tone="warning">
                    This is a demonstration record. It is never shown as a real facility and cannot be verified.
                  </Notice>
                )}

                <div className="grid gap-3 text-[12px] text-[#3D6450] sm:grid-cols-2">
                  <p><span className="font-bold">Processing purpose:</span> {industry.processing_purpose ?? 'Not published'}</p>
                  <p><span className="font-bold">Pickup:</span> {industry.pickup_available == null ? 'Not specified' : industry.pickup_available ? 'Available' : 'Not available'}</p>
                  <p><span className="font-bold">Defect tolerance:</span> {industry.acceptable_defects ?? 'Not published'}</p>
                  <p><span className="font-bold">Annual capacity:</span> {industry.annual_capacity_mt != null ? `${industry.annual_capacity_mt} MT` : 'Not published'}</p>
                  <p><span className="font-bold">Contact:</span> {industry.contact_phone ?? industry.contact_email ?? 'Not published'}</p>
                  <p><span className="font-bold">Coordinates:</span> {industry.latitude != null && industry.longitude != null ? `${industry.latitude}, ${industry.longitude}` : 'Not published'}</p>
                </div>

                <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-[#EEF5F0] pt-4">
                  <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#204836]">
                    Procurement requirements
                  </h3>
                  <Button
                    size="sm"
                    disabled={!isVerified(industry)}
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
                    Requirements can only be published after an administrator verifies this facility.
                  </p>
                )}

                {industry.requirements.length === 0 ? (
                  <p className="mt-3 text-[12px] text-[#7C9588]">No active requirements yet.</p>
                ) : (
                  <div className="mt-3 space-y-2">
                    {industry.requirements.map((requirement) => (
                      <div
                        key={requirement.id}
                        className="rounded-xl border border-[#DFEBE3] bg-[#FAFCFB] p-3"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="text-[11.5px] text-[#3D6450]">
                            <p className="font-bold text-[#0B3D23]">
                              {cropLabel(requirement.crop_id)} · {requirement.variety ?? 'any variety'} · grades{' '}
                              {gradeList(requirement.required_grades).join('/') || '—'}
                            </p>
                            <p>
                              {formatQuantityRange(requirement.min_quantity_kg, requirement.max_quantity_kg)} ·{' '}
                              {formatPricePerKg(requirement.offered_price_per_kg)} ·{' '}
                              {formatDistance(requirement.max_distance_km)}
                            </p>
                            <p className="text-[#64806F]">
                              Freshness ≥ {requirement.min_freshness_pct ?? '—'}% · {formatValidity(requirement.valid_from, requirement.valid_to)}
                            </p>
                          </div>
                          <div className="flex shrink-0 flex-wrap items-center gap-2">
                            {requirementIsLive(requirement) ? (
                              <Chip tone="success">Live</Chip>
                            ) : (
                              <Chip tone="neutral">Not currently valid</Chip>
                            )}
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
                            <Button size="sm" variant="ghost" onClick={() => void retireRequirement(requirement)}>
                              Deactivate
                            </Button>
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
                      <h3 className="text-sm font-extrabold text-[#0B3D23]">{industry.industry_name}</h3>
                      <p className="text-[11px] text-[#64806F]">
                        {categoryLabel(industry.category)} · {[industry.district, industry.state].filter(Boolean).join(', ') || 'Location not set'}
                      </p>
                      <p className="mt-1 text-[11px] text-[#3D6450]">
                        Registration data only — no supporting documents are attached to this record.
                      </p>
                    </div>
                    <div className="flex shrink-0 flex-wrap gap-2">
                      <Button
                        size="sm"
                        loading={verifyingId === industry.id}
                        icon={<CheckCircle2 className="h-3.5 w-3.5" />}
                        onClick={() => void review(industry, true)}
                      >
                        Approve
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        loading={verifyingId === industry.id}
                        icon={<XCircle className="h-3.5 w-3.5" />}
                        onClick={() => void review(industry, false)}
                      >
                        Reject
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => void suspend(industry)}>
                        Deactivate
                      </Button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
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
              <Field label="Minimum freshness (%)">
                <Input type="number" min="0" max="100" value={requirementForm.min_freshness_pct} onChange={(event) => setRequirementForm({ ...requirementForm, min_freshness_pct: event.target.value })} />
              </Field>
              <Field label="Minimum quantity (kg)" required>
                <Input type="number" min="0" value={requirementForm.min_quantity_kg} onChange={(event) => setRequirementForm({ ...requirementForm, min_quantity_kg: event.target.value })} />
              </Field>
              <Field label="Maximum quantity (kg)">
                <Input type="number" min="0" value={requirementForm.max_quantity_kg} onChange={(event) => setRequirementForm({ ...requirementForm, max_quantity_kg: event.target.value })} />
              </Field>
              <Field label="Offered price (₹/kg)" hint="Leave blank when no price is published.">
                <Input type="number" min="0" step="0.01" value={requirementForm.offered_price_per_kg} onChange={(event) => setRequirementForm({ ...requirementForm, offered_price_per_kg: event.target.value })} />
              </Field>
              <Field label="Maximum distance (km)">
                <Input type="number" min="0" value={requirementForm.max_distance_km} onChange={(event) => setRequirementForm({ ...requirementForm, max_distance_km: event.target.value })} />
              </Field>
              <Field label="Preferred state">
                <Input value={requirementForm.preferred_state} onChange={(event) => setRequirementForm({ ...requirementForm, preferred_state: event.target.value })} />
              </Field>
              <Field label="Preferred district">
                <Input value={requirementForm.preferred_district} onChange={(event) => setRequirementForm({ ...requirementForm, preferred_district: event.target.value })} />
              </Field>
              <Field label="Processing purpose">
                <Input value={requirementForm.processing_purpose} onChange={(event) => setRequirementForm({ ...requirementForm, processing_purpose: event.target.value })} />
              </Field>
              <Field label="Valid from">
                <Input type="date" value={requirementForm.valid_from} onChange={(event) => setRequirementForm({ ...requirementForm, valid_from: event.target.value })} />
              </Field>
              <Field label="Valid to">
                <Input type="date" value={requirementForm.valid_to} onChange={(event) => setRequirementForm({ ...requirementForm, valid_to: event.target.value })} />
              </Field>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setRequirementForm(null)}>
                Cancel
              </Button>
              <Button loading={savingRequirement} onClick={() => void saveRequirement()}>
                {editingRequirement ? 'Save requirement' : 'Publish requirement'}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};

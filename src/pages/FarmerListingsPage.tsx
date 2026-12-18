import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  Building2,
  Calendar,
  History,
  ImagePlus,
  Package,
  Pencil,
  Plus,
  RefreshCw,
  Send,
  Sparkles,
  Store,
  Trash2,
  Undo2,
  X,
} from 'lucide-react';
import { ListingHistory, PageId, ProduceListing, ProcurementRequest } from '../data/types';
import { api } from '../lib/apiClient';
import { useAuth } from '../lib/auth';
import {
  getCrops,
  getIncomingProcurementRequests,
  getQualityAnalyses,
  declineProcurementRequest,
  CropSummary,
  QualityAnalysisOption,
} from '../services/api';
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
  ProvenanceBadge,
  Select,
  StatCard,
  StatusBadge,
  Textarea,
} from '../components/ui';
import { Modal } from '../components/common/Modal';
import { OffersPanel } from '../components/procurement/OffersPanel';

interface FarmerListingsProps {
  onNavigate: (page: PageId) => void;
}

interface ListingFormState {
  title: string;
  crop_id: string;
  variety: string;
  quantity: string;
  unit: string;
  grade: string;
  freshness: string;
  harvest_date: string;
  available_from: string;
  available_until: string;
  expected_price: string;
  price_unit: string;
  description: string;
  status: string;
  state?: string;
  district?: string;
  village: string;
  collection_location: string;
  quality_analysis_id: string;
}

const EMPTY_FORM: ListingFormState = {
  title: '',
  crop_id: '',
  variety: '',
  quantity: '',
  unit: 'kg',
  grade: '',
  freshness: '',
  harvest_date: '',
  available_from: '',
  available_until: '',
  expected_price: '',
  price_unit: 'INR_per_kg',
  description: '',
  status: 'published',
  state: '',
  district: '',
  village: '',
  collection_location: '',
  quality_analysis_id: '',
};

const UNITS = [
  { value: 'kg', label: 'kg (kilograms)' },
  { value: 'quintal', label: 'Quintal (100 kg)' },
  { value: 'tonne', label: 'Tonne (1000 kg)' },
];

const PRICE_UNITS = [
  { value: 'INR_per_kg', label: '₹ per kg' },
  { value: 'INR_per_quintal', label: '₹ per quintal' },
  { value: 'INR_per_tonne', label: '₹ per tonne' },
];

const FRESHNESS_OPTIONS = [
  { value: '', label: 'Not supplied' },
  { value: 'Fresh', label: 'Fresh' },
  { value: 'Moderate', label: 'Moderate' },
  { value: 'Poor', label: 'Poor' },
  { value: 'Unavailable', label: 'Unavailable' },
];

const GRADE_OPTIONS = [
  { value: 'A', label: 'Grade A' },
  { value: 'B', label: 'Grade B' },
  { value: 'C', label: 'Grade C' },
  { value: '', label: 'Not graded' },
];

const STATUS_OPTIONS = [
  { value: 'published', label: 'Publish now' },
  { value: 'draft', label: 'Save as draft' },
];

const STATUS_META: Record<string, { label: string; tone: 'success' | 'warning' | 'info' | 'danger' | 'neutral' }> = {
  draft: { label: 'Draft', tone: 'warning' },
  published: { label: 'Published', tone: 'success' },
  active: { label: 'Active', tone: 'success' },
  partially_available: { label: 'Partially available', tone: 'info' },
  sold: { label: 'Sold', tone: 'danger' },
  withdrawn: { label: 'Withdrawn', tone: 'neutral' },
  inactive: { label: 'Inactive', tone: 'neutral' },
  expired: { label: 'Expired', tone: 'neutral' },
};

const formatQuantity = (listing: ProduceListing): string => {
  const original = listing.quantity ?? listing.quantity_kg;
  const unit = listing.unit || 'kg';
  const value = original && original !== listing.quantity_kg ? original : listing.quantity_kg;
  return `${Number(value).toLocaleString()} ${unit}`;
};

const formatDate = (value: string | null): string => {
  if (!value) return '—';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString();
};

export const FarmerListingsPage: React.FC<FarmerListingsProps> = ({ onNavigate }) => {
  const { farmerProfile } = useAuth();
  const [crops, setCrops] = useState<CropSummary[]>([]);
  const [listings, setListings] = useState<ProduceListing[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);

  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editingVersion, setEditingVersion] = useState<number | null>(null);
  const [form, setForm] = useState<ListingFormState>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [actionMessage, setActionMessage] = useState<{ kind: 'success' | 'error'; text: string } | null>(null);

  const [qualityAnalyses, setQualityAnalyses] = useState<QualityAnalysisOption[]>([]);
  const [pendingImages, setPendingImages] = useState<File[]>([]);
  const [uploadingImage, setUploadingImage] = useState(false);

  const [historyFor, setHistoryFor] = useState<ProduceListing | null>(null);
  const [history, setHistory] = useState<ListingHistory | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);

  const [incomingRequests, setIncomingRequests] = useState<ProcurementRequest[]>([]);
  const [incomingLoading, setIncomingLoading] = useState(false);
  const [incomingError, setIncomingError] = useState<string | null>(null);
  const [declineFor, setDeclineFor] = useState<ProcurementRequest | null>(null);
  const [declineReason, setDeclineReason] = useState('');
  const [submittingDecline, setSubmittingDecline] = useState(false);

  const LISTING_PAGE_SIZE = 50;

  const loadListings = useCallback(async (page = 1) => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.get<{ total: number; items: ProduceListing[] }>('/listings/mine', {
        page,
        page_size: LISTING_PAGE_SIZE,
      });
      setListings(res.items ?? []);
      setTotalItems(res.total ?? 0);
      setTotalPages(Math.ceil((res.total ?? 0) / LISTING_PAGE_SIZE));
      setCurrentPage(page);
    } catch (e: any) {
      setError(e?.message || 'Could not load your produce listings.');
    } finally {
      setLoading(false);
    }
  }, []);

  const loadIncoming = useCallback(async () => {
    setIncomingLoading(true);
    setIncomingError(null);
    try {
      const res = await getIncomingProcurementRequests();
      setIncomingRequests(res.items ?? []);
    } catch (e: any) {
      setIncomingError(e?.message || 'Could not load incoming procurement requests.');
    } finally {
      setIncomingLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadIncoming();
  }, [loadIncoming]);

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const cropsRes = await getCrops();
        if (mounted) setCrops(cropsRes.crops ?? []);
      } catch {
        /* listing form falls back to an empty crop registry */
      }
      try {
        const analysesRes = await getQualityAnalyses();
        if (mounted) setQualityAnalyses(analysesRes.items ?? []);
      } catch {
        /* quality attachment stays optional when no saved scan exists */
      }
      if (mounted) await loadListings(1);
    })();
    return () => {
      mounted = false;
    };
  }, [loadListings]);

  const openCreate = () => {
    setEditingId(null);
    setEditingVersion(null);
    setForm(EMPTY_FORM);
    setPendingImages([]);
    setFormError(null);
    setActionMessage(null);
    setFormOpen(true);
  };

  const openEdit = (listing: ProduceListing) => {
    const factor = listing.unit === 'quintal' ? 100 : listing.unit === 'tonne' ? 1000 : 1;
    setEditingId(listing.id);
    setEditingVersion(listing.version ?? null);
    setPendingImages([]);
    setForm({
      title: listing.title ?? '',
      crop_id: listing.crop_id,
      variety: listing.variety ?? '',
      quantity: listing.quantity != null ? String(listing.quantity) : String(listing.quantity_kg / factor),
      unit: listing.unit || 'kg',
      grade: listing.grade ?? '',
      freshness: listing.freshness_label ?? '',
      harvest_date: listing.harvest_date ?? '',
      available_from: listing.available_from ?? '',
      available_until: listing.available_until ?? '',
      expected_price:
        listing.price_original != null
          ? String(listing.price_original)
          : listing.asking_price_per_kg != null
            ? String(listing.asking_price_per_kg)
            : '',
      price_unit: listing.price_unit || 'INR_per_kg',
      description: listing.notes ?? '',
      status: listing.status ?? 'published',
      state: listing.state ?? '',
      district: listing.district ?? '',
      village: listing.village ?? '',
      collection_location: listing.collection_location ?? '',
      quality_analysis_id: listing.quality_analysis_id != null ? String(listing.quality_analysis_id) : '',
    });
    setFormError(null);
    setActionMessage(null);
    setFormOpen(true);
  };

  const closeForm = () => {
    setFormOpen(false);
    setEditingId(null);
    setEditingVersion(null);
    setForm(EMPTY_FORM);
    setPendingImages([]);
    setFormError(null);
  };

  const setField = (key: keyof ListingFormState, value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const buildPayload = (): Record<string, unknown> | null => {
    setFormError(null);
    const quantity = Number(form.quantity);
    const price = form.expected_price ? Number(form.expected_price) : null;
    if (!form.crop_id) {
      setFormError('Please choose a crop.');
      return null;
    }
    if (!Number.isFinite(quantity) || quantity <= 0) {
      setFormError('Quantity must be greater than zero.');
      return null;
    }
    if (price != null && (!Number.isFinite(price) || price < 0)) {
      setFormError('Price cannot be negative.');
      return null;
    }
    if (price != null && Math.abs(Math.round(price * 100) - price * 100) > 1e-6) {
      setFormError('Price may have at most two decimal places (INR paise).');
      return null;
    }
    const today = new Date().toISOString().slice(0, 10);
    if (form.harvest_date && form.harvest_date > today) {
      setFormError('Harvest date cannot be in the future.');
      return null;
    }
    if (form.available_from && form.available_until && form.available_until < form.available_from) {
      setFormError('Availability end date cannot be before the start date.');
      return null;
    }
    if (form.status === 'published' && form.available_until && form.available_until < today) {
      setFormError('A published listing cannot end availability in the past.');
      return null;
    }

    const payload: Record<string, unknown> = {
      title: form.title.trim() || null,
      variety: form.variety.trim() || null,
      quantity,
      unit: form.unit,
      grade: form.grade || null,
      freshness: form.freshness || null,
      harvest_date: form.harvest_date || null,
      available_from: form.available_from || null,
      available_until: form.available_until || null,
      price_original: price,
      price_unit: form.price_unit,
      description: form.description.trim() || null,
      state: (form.state || farmerProfile?.state || '').trim() || null,
      district: (form.district || farmerProfile?.district || '').trim() || null,
      village: form.village.trim() || null,
      collection_location: form.collection_location.trim() || null,
      quality_analysis_id: form.quality_analysis_id ? Number(form.quality_analysis_id) : null,
    };
    if (!editingId || form.status === 'draft') {
      payload.crop_id = form.crop_id;
    }
    return payload;
  };

  const uploadPendingImages = async (listingId: number) => {
    if (pendingImages.length === 0) return;
    setUploadingImage(true);
    try {
      for (const file of pendingImages) {
        const data = new FormData();
        data.append('file', file);
        await api.upload<ProduceListing>(`/listings/mine/${listingId}/images`, data);
      }
    } finally {
      setUploadingImage(false);
    }
  };

  const submitCreate = async () => {
    const payload = buildPayload();
    if (!payload) return;
    setSaving(true);
    setActionMessage(null);
    try {
      const created = await api.post<ProduceListing>('/listings', {
        ...payload,
        status: form.status || 'published',
      });
      await uploadPendingImages(created.id);
      setFormOpen(false);
      setEditingId(null);
      setEditingVersion(null);
      setForm(EMPTY_FORM);
      setPendingImages([]);
      setActionMessage({
        kind: 'success',
        text: `Listing ${created.listing_code} saved as ${form.status === 'draft' ? 'a draft' : 'published'}.`,
      });
      await loadListings();
    } catch (e: any) {
      setActionMessage({ kind: 'error', text: e?.message || 'Could not create the listing.' });
    } finally {
      setSaving(false);
    }
  };

  const submitUpdate = async () => {
    if (editingId == null) return;
    const payload = buildPayload();
    if (!payload) return;
    setSaving(true);
    setActionMessage(null);
    try {
      const updated = await api.patch<ProduceListing>(`/listings/mine/${editingId}`, {
        ...payload,
        version: editingVersion ?? undefined,
      });
      await uploadPendingImages(updated.id);
      setFormOpen(false);
      setEditingId(null);
      setEditingVersion(null);
      setForm(EMPTY_FORM);
      setPendingImages([]);
      setActionMessage({ kind: 'success', text: `Listing ${updated.listing_code} updated.` });
      await loadListings();
    } catch (e: any) {
      setActionMessage({ kind: 'error', text: e?.message || 'Could not update the listing.' });
    } finally {
      setSaving(false);
    }
  };

  const runListingAction = async (
    listingId: number,
    path: string,
    successText: string,
    body?: Record<string, unknown>,
  ) => {
    setActionMessage(null);
    try {
      const updated = await api.post<ProduceListing>(`/listings/mine/${listingId}${path}`, body ?? {});
      setActionMessage({ kind: 'success', text: successText });
      await loadListings();
      return updated;
    } catch (e: any) {
      setActionMessage({ kind: 'error', text: e?.message || 'The action could not be completed.' });
      return null;
    }
  };

  const removeImage = async (listing: ProduceListing, index: number) => {
    setActionMessage(null);
    try {
      await api.del<ProduceListing>(`/listings/mine/${listing.id}/images/${index}`);
      setActionMessage({ kind: 'success', text: 'Image removed.' });
      await loadListings();
    } catch (e: any) {
      setActionMessage({ kind: 'error', text: e?.message || 'Could not remove the image.' });
    }
  };

  const openHistory = async (listing: ProduceListing) => {
    setHistoryFor(listing);
    setHistory(null);
    setHistoryError(null);
    setHistoryLoading(true);
    try {
      const data = await api.get<ListingHistory>(`/listings/mine/${listing.id}/history`);
      setHistory(data);
    } catch (e: any) {
      setHistoryError(e?.message || 'Could not load the listing history.');
    } finally {
      setHistoryLoading(false);
    }
  };

  const submitDecline = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!declineFor) return;
    setSubmittingDecline(true);
    try {
      const updated = await declineProcurementRequest(declineFor.id, declineReason.trim() || undefined);
      setDeclineFor(null);
      setDeclineReason('');
      setActionMessage({ kind: 'success', text: `Procurement request ${updated.request_code} declined.` });
      await loadIncoming();
    } catch (err: any) {
      setActionMessage({ kind: 'error', text: err?.message || 'Could not decline the request.' });
    } finally {
      setSubmittingDecline(false);
    }
  };

  const handleCreateSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void submitCreate();
  };

  const handleUpdateSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void submitUpdate();
  };

  const cropName = (cropId: string): string => {
    const crop = crops.find((c) => c.crop_id === cropId);
    return crop ? crop.common_name : cropId;
  };

  const qualityOptions = useMemo(() => {
    const options = [{ value: '', label: 'No quality analysis attached' }];
    for (const analysis of qualityAnalyses) {
      if (form.crop_id && analysis.crop_id !== form.crop_id) continue;
      const grade = analysis.grade_a_count + analysis.grade_b_count + analysis.grade_c_count > 0 ? 'graded' : 'ungraded';
      options.push({
        value: String(analysis.id),
        label: `${analysis.analysis_code} · ${new Date(analysis.created_at).toLocaleDateString()} · ${grade}`,
      });
    }
    return options;
  }, [qualityAnalyses, form.crop_id]);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Farmer workspace"
        title="My produce listings"
        subtitle="Tell the platform what you have for sale. You choose the quantity, grade and price — nothing is invented for you."
        icon={<Package className="h-6 w-6" />}
        actions={
          <Button
            onClick={openCreate}
            disabled={formOpen}
            icon={<Plus className="h-4 w-4" />}
          >
            Create listing
          </Button>
        }
      />

      {actionMessage && (
        <Notice
          tone={actionMessage.kind === 'success' ? 'success' : 'warning'}
          title={actionMessage.kind === 'success' ? 'Saved' : 'Not saved'}
        >
          <span className="flex items-start gap-2">
            {actionMessage.kind === 'error' && <AlertCircle className="mt-px h-3.5 w-3.5 shrink-0" />}
            <span>{actionMessage.text}</span>
          </span>
        </Notice>
      )}

      {/* Create / edit form */}
      {formOpen && (
        <Card>
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 className="text-sm font-extrabold text-slate-900">
                {editingId ? 'Edit produce listing' : 'Create a produce listing'}
              </h2>
              <p className="mt-0.5 text-[11px] text-slate-500">
                Grades and freshness come from your own observation or a saved quality scan. They are never
                invented here.
              </p>
            </div>
            <button
              type="button"
              onClick={closeForm}
              className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
              aria-label="Close form"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {formError && (
            <Notice tone="warning" className="mt-3">
              {formError}
            </Notice>
          )}

          <form onSubmit={editingId ? handleUpdateSubmit : handleCreateSubmit} className="mt-4 grid gap-4 sm:grid-cols-2">
            <Field label="Listing title" className="sm:col-span-2" hint="Optional — a clear title helps buyers. One is generated from the crop if left blank.">
              <Input
                id="listing-title"
                value={form.title}
                onChange={(e) => setField('title', e.target.value)}
                placeholder="e.g. Farm-graded Roma tomato, 200 kg"
              />
            </Field>
            <Field label="Crop" required>
              <Select
                id="listing-crop"
                value={form.crop_id}
                onChange={(e) => setField('crop_id', e.target.value)}
                options={crops.map((c) => ({ value: c.crop_id, label: c.common_name }))}
                placeholder="Choose a crop"
                disabled={Boolean(editingId) && form.status !== 'draft'}
              />
            </Field>
            <Field label="Variety" hint="Optional — only fill what matches your crop.">
              <Input
                id="listing-variety"
                value={form.variety}
                onChange={(e) => setField('variety', e.target.value)}
                placeholder="e.g. Desi Tomato"
              />
            </Field>
            <Field label="Quantity available" required>
              <div className="flex gap-2">
                <Input
                  id="listing-quantity"
                  type="number"
                  min="0"
                  step="any"
                  value={form.quantity}
                  onChange={(e) => setField('quantity', e.target.value)}
                  placeholder="e.g. 25"
                />
                <Select
                  aria-label="Unit"
                  value={form.unit}
                  onChange={(e) => setField('unit', e.target.value)}
                  options={UNITS}
                />
              </div>
            </Field>
            <Field label="Grade" hint="Optional — A, B, C or not graded.">
              <Select
                id="listing-grade"
                value={form.grade}
                onChange={(e) => setField('grade', e.target.value)}
                options={GRADE_OPTIONS}
                placeholder="Not graded"
              />
            </Field>
            <Field label="Freshness" hint="Optional — Fresh, Moderate, Poor or Unavailable.">
              <Select
                id="listing-freshness"
                value={form.freshness}
                onChange={(e) => setField('freshness', e.target.value)}
                options={FRESHNESS_OPTIONS}
              />
            </Field>
            <Field label="Harvest date">
              <Input
                id="listing-harvest"
                type="date"
                value={form.harvest_date}
                onChange={(e) => setField('harvest_date', e.target.value)}
              />
            </Field>
            <Field label="Available from">
              <Input
                id="listing-available-from"
                type="date"
                value={form.available_from}
                onChange={(e) => setField('available_from', e.target.value)}
              />
            </Field>
            <Field label="Available until" hint="Expired listings stop appearing in discovery automatically.">
              <Input
                id="listing-available-until"
                type="date"
                value={form.available_until}
                onChange={(e) => setField('available_until', e.target.value)}
              />
            </Field>
            <Field label="Price" hint="Two decimal places. Choose the unit the price is quoted in.">
              <div className="flex gap-2">
                <Input
                  id="listing-price"
                  type="number"
                  min="0"
                  step="0.01"
                  value={form.expected_price}
                  onChange={(e) => setField('expected_price', e.target.value)}
                  placeholder="e.g. 28"
                />
                <Select
                  aria-label="Price unit"
                  value={form.price_unit}
                  onChange={(e) => setField('price_unit', e.target.value)}
                  options={PRICE_UNITS}
                />
              </div>
            </Field>
            <Field label="Village">
              <Input
                id="listing-village"
                value={form.village}
                onChange={(e) => setField('village', e.target.value)}
                placeholder="e.g. Vemgal"
              />
            </Field>
            <Field label="Collection location" hint="Where the buyer can collect the lot.">
              <Input
                id="listing-collection"
                value={form.collection_location}
                onChange={(e) => setField('collection_location', e.target.value)}
                placeholder="e.g. Farm gate, Vemgal village"
              />
            </Field>
            <Field label="Quality analysis" className="sm:col-span-2" hint="Optional — only your completed analyses for this crop are shown. AI grades are not a laboratory certificate.">
              <Select
                id="listing-quality"
                value={form.quality_analysis_id}
                onChange={(e) => setField('quality_analysis_id', e.target.value)}
                options={qualityOptions}
              />
            </Field>
            {!editingId && (
              <Field label="Availability status">
                <Select
                  id="listing-status"
                  value={form.status}
                  onChange={(e) => setField('status', e.target.value)}
                  options={STATUS_OPTIONS}
                />
              </Field>
            )}
            <Field label="Produce photos" className="sm:col-span-2" hint="JPEG, PNG or WebP. Up to 8 images; uploaded after you save.">
              <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-dashed border-slate-200 bg-white px-3 py-2.5 text-xs font-semibold text-slate-600 hover:border-slate-300">
                <ImagePlus className="h-4 w-4 text-slate-500" />
                <span>{pendingImages.length > 0 ? `${pendingImages.length} photo(s) selected` : 'Choose photos'}</span>
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  multiple
                  className="sr-only"
                  onChange={(e) => {
                    const files = Array.from(e.target.files ?? []).slice(0, 8);
                    setPendingImages(files);
                    e.target.value = '';
                  }}
                />
              </label>
              {pendingImages.length > 0 && (
                <ul className="mt-2 space-y-1 text-[11px] text-slate-500">
                  {pendingImages.map((file, index) => (
                    <li key={`${file.name}-${index}`} className="flex items-center justify-between gap-2">
                      <span className="truncate">{file.name}</span>
                      <button
                        type="button"
                        className="text-rose-600"
                        onClick={() => setPendingImages((prev) => prev.filter((_, i) => i !== index))}
                      >
                        Remove
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </Field>
            {editingId != null &&
              (() => {
                const current = listings.find((item) => item.id === editingId);
                if (!current || current.image_paths.length === 0) return null;
                return (
                  <div className="sm:col-span-2">
                    <p className="text-[11px] font-bold uppercase tracking-wide text-slate-500">Attached photos</p>
                    <div className="mt-2 flex flex-wrap gap-2">
                      {current.image_paths.map((path, index) => (
                        <span
                          key={`${path}-${index}`}
                          className="flex max-w-full items-center gap-2 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] text-slate-600"
                        >
                          <span className="max-w-[180px] truncate">{path.split(/[\\/]/).pop()}</span>
                          <button
                            type="button"
                            aria-label="Remove image"
                            className="text-rose-600"
                            onClick={() => void removeImage(current, index)}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </span>
                      ))}
                    </div>
                  </div>
                );
              })()}
            <Field label="Notes" className="sm:col-span-2">
              <Textarea
                id="listing-notes"
                value={form.description}
                onChange={(e) => setField('description', e.target.value)}
                placeholder="Anything the buyer should know (storage, packaging…)."
              />
            </Field>

            <div className="flex flex-col gap-2 sm:col-span-2 sm:flex-row">
              <Button type="submit" loading={saving || uploadingImage}>
                {editingId ? 'Save changes' : 'Save listing'}
              </Button>
              <Button type="button" variant="outline" onClick={closeForm}>
                Cancel
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* Listings list */}
      {(() => {
        let listingsContent: React.ReactNode;
        if (error) {
          listingsContent = <ErrorState title="Could not load listings" message={error} onRetry={() => void loadListings()} />;
        } else if (loading) {
          listingsContent = <LoadingState />;
        } else if (listings.length === 0) {
          listingsContent = (
            <EmptyState
              title="No produce listings yet"
              message="Create your first listing and an approved buyer may discover it."
              action={
                <Button size="sm" icon={<Plus className="h-3.5 h-3.5" />} onClick={openCreate}>
                  Create listing
                </Button>
              }
            />
          );
        } else {
          listingsContent = (
            <div>
              <div className="mt-4 space-y-3">
                {listings.map((listing) => (
                  <div
                    key={listing.id}
                    className="rounded-lg border border-slate-200 bg-slate-50/50 p-4"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-[11px] font-bold text-slate-600">{listing.listing_code}</span>
                          <StatusBadge tone={STATUS_META[listing.status]?.tone ?? 'neutral'} size="sm">{STATUS_META[listing.status]?.label ?? listing.status}</StatusBadge>
                        </div>
                        <p className="mt-1 text-sm font-extrabold text-slate-900">
                          {listing.title || cropName(listing.crop_id)}
                          {listing.variety ? <span className="font-bold text-slate-600"> · {listing.variety}</span> : null}
                        </p>
                        {listing.title && (
                          <p className="mt-0.5 text-[11px] text-slate-500">{cropName(listing.crop_id)}</p>
                        )}
                        <p className="mt-0.5 text-[11px] text-slate-500">
                          Available: <strong className="text-slate-900">{formatQuantity(listing)}</strong>
                          {listing.harvest_date && (
                            <>
                              {' · '}
                              <Calendar className="inline h-3 w-3" /> Harvested{' '}
                              {formatDate(listing.harvest_date)}
                            </>
                          )}
                        </p>
                        {(listing.available_from || listing.available_until) && (
                          <p className="mt-0.5 text-[11px] text-slate-500">
                            Window: {listing.available_from ? formatDate(listing.available_from) : 'now'} →{' '}
                            {listing.available_until ? formatDate(listing.available_until) : 'open ended'}
                          </p>
                        )}
                        {(listing.village || listing.collection_location || listing.state) && (
                          <p className="mt-0.5 text-[11px] text-slate-500">
                            {[listing.village, listing.district, listing.state].filter(Boolean).join(', ')}
                            {listing.collection_location ? ` · Collection: ${listing.collection_location}` : ''}
                          </p>
                        )}
                        <p className="mt-0.5 text-[11px] text-slate-500">
                          Grade: {listing.grade ?? 'Not graded'} · Freshness:{' '}
                          {listing.freshness_label ?? 'Not supplied'}
                          {(listing.price_original != null || listing.asking_price_per_kg != null) && (
                            <>
                              {' · '}
                              Price:{' '}
                              <strong className="text-slate-900">
                                ₹{listing.price_original ?? listing.asking_price_per_kg}{' '}
                                {listing.price_unit === 'INR_per_quintal'
                                  ? '/ quintal'
                                  : listing.price_unit === 'INR_per_tonne'
                                    ? '/ tonne'
                                    : '/ kg'}
                              </strong>
                              {listing.price_original != null && listing.asking_price_per_kg != null && (
                                <span className="text-slate-500"> (₹{listing.asking_price_per_kg}/kg equivalent)</span>
                              )}
                            </>
                          )}
                        </p>
                        {listing.quality && (
                          <p className="mt-0.5 text-[11px] text-slate-500">
                            <Sparkles className="inline h-3 w-3 text-emerald-600" /> AI quality scan{' '}
                            {listing.quality.analysis_code} · {listing.quality.grade ?? 'ungraded'} ·{' '}
                            {listing.quality.freshness ?? 'freshness unavailable'}
                            <ProvenanceBadge provenance="DEMONSTRATION" size="xs" label="not lab verified" />
                          </p>
                        )}
                        {listing.image_paths.length > 0 && (
                          <p className="mt-0.5 text-[11px] text-slate-500">
                            {listing.image_paths.length} photo{listing.image_paths.length === 1 ? '' : 's'} attached
                          </p>
                        )}
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        {(listing.status === 'draft' ||
                          listing.status === 'published' ||
                          listing.status === 'active' ||
                          listing.status === 'partially_available') && (
                          <Button size="sm" variant="outline" icon={<Pencil className="h-3.5 w-3.5" />} onClick={() => openEdit(listing)}>
                            Edit
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="outline"
                          icon={<History className="h-3.5 w-3.5" />}
                          onClick={() => void openHistory(listing)}
                        >
                          History
                        </Button>
                        {listing.status === 'draft' && (
                          <Button
                            size="sm"
                            icon={<Send className="h-3.5 w-3.5" />}
                            onClick={() =>
                              void runListingAction(
                                listing.id,
                                '/publish',
                                `Listing ${listing.listing_code} published.`,
                                { version: listing.version },
                              )
                            }
                          >
                            Publish
                          </Button>
                        )}
                        {(listing.status === 'published' ||
                          listing.status === 'active' ||
                          listing.status === 'partially_available') && (
                          <>
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() =>
                                void runListingAction(listing.id, '/mark-sold', `Listing ${listing.listing_code} marked as sold.`)
                              }
                            >
                              Mark sold
                            </Button>
                            <Button
                              size="sm"
                              variant="danger"
                              onClick={() =>
                                void runListingAction(
                                  listing.id,
                                  '/withdraw',
                                  `Listing ${listing.listing_code} withdrawn.`,
                                  { version: listing.version },
                                )
                              }
                            >
                              Withdraw
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                void runListingAction(listing.id, '/deactivate', `Listing ${listing.listing_code} deactivated.`)
                              }
                            >
                              Deactivate
                            </Button>
                          </>
                        )}
                        {['withdrawn', 'inactive'].includes(listing.status) && (
                          <Button
                            size="sm"
                            variant="secondary"
                            icon={<Undo2 className="h-3.5 w-3.5" />}
                            onClick={() =>
                              void runListingAction(listing.id, '/activate', `Listing ${listing.listing_code} reactivated.`)
                            }
                          >
                            Reactivate
                          </Button>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
              {totalPages > 1 && (
                <div className="flex items-center justify-between px-1 py-3 text-xs">
                  <span className="text-slate-500">
                    Showing {(currentPage - 1) * LISTING_PAGE_SIZE + 1}–{Math.min(currentPage * LISTING_PAGE_SIZE, totalItems)} of {totalItems}
                  </span>
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => void loadListings(currentPage - 1)}
                      disabled={currentPage <= 1 || loading}
                    >
                      Previous
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => void loadListings(currentPage + 1)}
                      disabled={currentPage >= totalPages || loading}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              )}
            </div>
          );
        }
        return (
          <Card>
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-sm font-extrabold text-slate-900">Your listings</h2>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  Active listings are visible to approved buyers. Deactivate or mark sold when the lot leaves your
                  farm.
                </p>
              </div>
              <Button variant="outline" size="sm" icon={<RefreshCw className="h-3.5 w-3.5" />} onClick={() => void loadListings()}>
                Refresh
              </Button>
            </div>
            {listingsContent}
          </Card>
        );
      })()}

      {/* Incoming procurement requests */}
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-sm font-extrabold text-slate-900">Incoming procurement requests</h2>
            <p className="mt-0.5 text-[11px] text-slate-500">
              Requests from approved buyers that are interested in your listings. Declining keeps your listing active.
            </p>
          </div>
          <Button variant="outline" size="sm" icon={<RefreshCw className="h-3.5 w-3.5" />} onClick={() => void loadIncoming()}>
            Refresh
          </Button>
        </div>

        {incomingError ? (
          <ErrorState title="Could not load requests" message={incomingError} onRetry={() => void loadIncoming()} />
        ) : incomingLoading ? (
          <LoadingState />
        ) : incomingRequests.length === 0 ? (
          <EmptyState title="No incoming procurement requests" message="When an approved buyer requests your produce, it will appear here." />
        ) : (
          <div className="mt-4 space-y-3">
            {incomingRequests.map((r) => (
              <div key={r.id} className="rounded-lg border border-slate-200 bg-slate-50/50 p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-[11px] font-bold text-slate-600">{r.request_code}</span>
                      <StatusBadge tone={STATUS_META[r.status]?.tone ?? 'neutral'} size="sm">{STATUS_META[r.status]?.label ?? r.status}</StatusBadge>
                    </div>
                    <p className="mt-1 text-sm font-extrabold text-slate-900">
                      <Building2 className="mr-1 inline h-3.5 w-3.5 text-emerald-600" />
                      {r.buyer_organization || 'Approved buyer'}
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      Requested crop: <strong className="text-slate-900">{cropName(r.crop_id)}</strong>
                      {r.required_grade ? ` · Grade ${r.required_grade}` : ''} ·{' '}
                      <strong className="text-slate-900">{Number(r.quantity_kg).toLocaleString()} kg</strong>
                      {r.target_price_per_kg != null ? ` at ₹${r.target_price_per_kg}/kg` : ''}
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      Delivery: {r.delivery_location || 'Not specified'}
                      {r.delivery_date ? ` by ${new Date(r.delivery_date).toLocaleDateString()}` : ''}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {r.status === 'pending' && (
                      <Button size="sm" variant="outline" onClick={() => { setDeclineFor(r); setDeclineReason(''); }}>
                        Decline
                      </Button>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <OffersPanel
        role="farmer"
        requests={incomingRequests}
        listings={listings}
        crops={crops}
        onOpenContracts={() => onNavigate('contracts')}
      />

      {/* Listing history modal */}
      <Modal
        isOpen={historyFor != null}
        onClose={() => setHistoryFor(null)}
        title="Listing history"
        subtitle={historyFor ? `${historyFor.listing_code} · every lifecycle change is kept` : undefined}
      >
        {historyLoading ? (
          <LoadingState />
        ) : historyError ? (
          <ErrorState title="Could not load history" message={historyError} />
        ) : !history || history.events.length === 0 ? (
          <p className="text-xs text-slate-500">No history recorded yet.</p>
        ) : (
          <ol className="space-y-3">
            {history.events.map((event) => (
              <li key={event.id} className="rounded-lg border border-slate-200 bg-slate-50/50 p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-extrabold text-slate-900">{event.action.replace(/_/g, ' ')}</span>
                  <span className="text-[10px] text-slate-500">{formatDate(event.created_at)}</span>
                </div>
                <p className="mt-1 text-[11px] text-slate-500">
                  {event.from_status ? `${event.from_status} → ` : ''}
                  {event.to_status ?? 'updated'}
                  {event.actor_role ? ` · ${event.actor_role}` : ''}
                  {event.reason ? ` · ${event.reason}` : ''}
                </p>
                {event.changes && (
                  <p className="mt-1 break-words font-mono text-[10px] text-slate-500">{event.changes}</p>
                )}
              </li>
            ))}
          </ol>
        )}
      </Modal>

      {/* Decline request modal */}
      <Modal
        isOpen={declineFor != null}
        onClose={() => setDeclineFor(null)}
        title="Decline procurement request"
        subtitle="The buyer will see the request as declined."
      >
        <form onSubmit={submitDecline} className="space-y-4">
          <p className="text-xs text-slate-600">
            Decline the request for <strong>{declineFor ? Number(declineFor.quantity_kg).toLocaleString() : ''} kg</strong> of{' '}
            {declineFor ? cropName(declineFor.crop_id) : ''}? You can add a short reason for the buyer.
          </p>
          <Field label="Reason (optional)">
            <Textarea value={declineReason} onChange={(e) => setDeclineReason(e.target.value)} placeholder="e.g. Quality below requirement." />
          </Field>
          <div className="flex flex-wrap items-center gap-2">
            <Button type="submit" loading={submittingDecline}>Decline request</Button>
            <Button type="button" variant="outline" onClick={() => setDeclineFor(null)}>Cancel</Button>
          </div>
        </form>
      </Modal>

      {/* Honest note */}
      <Notice tone="neutral">
        <span className="flex items-start gap-2">
          <Sparkles className="mt-px h-3.5 w-3.5 shrink-0 text-emerald-600" />
          <span>
            Listings you create here are farmer-entered declarations. A quality scan is only attached when you
            explicitly select one of your own completed analyses; AI grades are not a laboratory certificate or a
            food-safety verification. Public discovery shows only published listings whose availability window is
            still open, and hides drafts, withdrawn, sold and expired lots.
          </span>
        </span>
      </Notice>

      {/* Navigation hint for the next step */}
      <div className="flex items-center gap-2 text-xs text-slate-500">
        <Store className="h-4 w-4" />
        <span>
          To see whether an approved buyer is interested, open{' '}
          <button type="button" onClick={() => onNavigate('industry-connect')} className="font-bold text-indigo-700 hover:underline">
            Find buyers
          </button>
          .
        </span>
      </div>
    </div>
  );
};
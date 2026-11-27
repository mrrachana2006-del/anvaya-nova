import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  Building2,
  Calendar,
  Package,
  Pencil,
  Plus,
  RefreshCw,
  Sparkles,
  Store,
  X,
} from 'lucide-react';
import { PageId, ProduceListing, ProcurementRequest } from '../data/types';
import { api } from '../lib/apiClient';
import { useAuth } from '../lib/auth';
import {
  getCrops,
  getIncomingProcurementRequests,
  declineProcurementRequest,
  CropSummary,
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
  Select,
  Textarea,
} from '../components/ui';
import { Modal } from '../components/common/Modal';
import { OffersPanel } from '../components/procurement/OffersPanel';

interface FarmerListingsProps {
  onNavigate: (page: PageId) => void;
}

interface ListingFormState {
  crop_id: string;
  variety: string;
  quantity: string;
  unit: string;
  grade: string;
  freshness: string;
  harvest_date: string;
  expected_price: string;
  description: string;
  status: string;
  state?: string;
  district?: string;
}

const EMPTY_FORM: ListingFormState = {
  crop_id: '',
  variety: '',
  quantity: '',
  unit: 'kg',
  grade: '',
  freshness: '',
  harvest_date: '',
  expected_price: '',
  description: '',
  status: 'active',
  state: '',
  district: '',
};

const UNITS = [
  { value: 'kg', label: 'kg (kilograms)' },
  { value: 'quintal', label: 'Quintal (100 kg)' },
  { value: 'tonne', label: 'Tonne (1000 kg)' },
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
  { value: 'active', label: 'Active now' },
  { value: 'draft', label: 'Draft' },
];

const STATUS_META: Record<string, { label: string; className: string }> = {
  draft: { label: 'Draft', className: 'bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]' },
  active: { label: 'Active', className: 'bg-[#DCFCE7] text-[#15803D] border-[#C2ECCF]' },
  partially_available: { label: 'Partially available', className: 'bg-[#E0F2FE] text-[#075985] border-[#BAE6FD]' },
  sold: { label: 'Sold', className: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]' },
  withdrawn: { label: 'Withdrawn', className: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]' },
  inactive: { label: 'Inactive', className: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]' },
  expired: { label: 'Expired', className: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]' },
};

const statusChip = (status: string) => {
  const meta = STATUS_META[status] ?? { label: status, className: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]' };
  return (
    <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${meta.className}`}>
      {meta.label}
    </span>
  );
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

  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState<ListingFormState>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [actionMessage, setActionMessage] = useState<{ kind: 'success' | 'error'; text: string } | null>(null);

  const [incomingRequests, setIncomingRequests] = useState<ProcurementRequest[]>([]);
  const [incomingLoading, setIncomingLoading] = useState(false);
  const [incomingError, setIncomingError] = useState<string | null>(null);
  const [declineFor, setDeclineFor] = useState<ProcurementRequest | null>(null);
  const [declineReason, setDeclineReason] = useState('');
  const [submittingDecline, setSubmittingDecline] = useState(false);

  const loadListings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.get<{ total: number; items: ProduceListing[] }>('/listings/mine', {
        page: 1,
        page_size: 50,
      });
      setListings(res.items ?? []);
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
      if (mounted) await loadListings();
    })();
    return () => {
      mounted = false;
    };
  }, [loadListings]);

  const openCreate = () => {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setFormError(null);
    setActionMessage(null);
    setFormOpen(true);
  };

  const openEdit = (listing: ProduceListing) => {
    const factor = listing.unit === 'quintal' ? 100 : listing.unit === 'tonne' ? 1000 : 1;
    setEditingId(listing.id);
    setForm({
      crop_id: listing.crop_id,
      variety: listing.variety ?? '',
      quantity: listing.quantity != null ? String(listing.quantity) : String(listing.quantity_kg / factor),
      unit: listing.unit || 'kg',
      grade: listing.grade ?? '',
      freshness: listing.freshness_label ?? '',
      harvest_date: listing.harvest_date ?? '',
      expected_price: listing.asking_price_per_kg != null ? String(listing.asking_price_per_kg) : '',
      description: listing.notes ?? '',
      status: listing.status ?? 'active',
    });
    setFormError(null);
    setActionMessage(null);
    setFormOpen(true);
  };

  const closeForm = () => {
    setFormOpen(false);
    setEditingId(null);
    setForm(EMPTY_FORM);
    setFormError(null);
  };

  const setField = (key: keyof ListingFormState, value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const submitCreate = async () => {
    setSaving(true);
    setFormError(null);
    setActionMessage(null);
    const quantity = Number(form.quantity);
    const expectedPrice = form.expected_price ? Number(form.expected_price) : null;
    if (!form.crop_id) {
      setFormError('Please choose a crop.');
      setSaving(false);
      return;
    }
    if (!Number.isFinite(quantity) || quantity <= 0) {
      setFormError('Quantity must be greater than zero.');
      setSaving(false);
      return;
    }
    if (expectedPrice != null && (!Number.isFinite(expectedPrice) || expectedPrice < 0)) {
      setFormError('Expected price cannot be negative.');
      setSaving(false);
      return;
    }
    try {
      const payload = {
        crop_id: form.crop_id,
        variety: form.variety.trim() || null,
        quantity,
        unit: form.unit,
        grade: form.grade || null,
        freshness: form.freshness || null,
        harvest_date: form.harvest_date || null,
        expected_price: expectedPrice,
        description: form.description.trim() || null,
        state: farmerProfile?.state ?? null,
        district: farmerProfile?.district ?? null,
        status: form.status || 'active',
      };
      const created = await api.post<ProduceListing>('/listings', payload);
      setFormOpen(false);
      setEditingId(null);
      setForm(EMPTY_FORM);
      setActionMessage({ kind: 'success', text: `Listing ${created.listing_code} created.` });
      await loadListings();
    } catch (e: any) {
      setActionMessage({ kind: 'error', text: e?.message || 'Could not create the listing.' });
    } finally {
      setSaving(false);
    }
  };

  const submitUpdate = async () => {
    if (editingId == null) return;
    setSaving(true);
    setFormError(null);
    setActionMessage(null);
    const quantity = Number(form.quantity);
    const expectedPrice = form.expected_price ? Number(form.expected_price) : null;
    if (!Number.isFinite(quantity) || quantity <= 0) {
      setFormError('Quantity must be greater than zero.');
      setSaving(false);
      return;
    }
    if (expectedPrice != null && (!Number.isFinite(expectedPrice) || expectedPrice < 0)) {
      setFormError('Expected price cannot be negative.');
      setSaving(false);
      return;
    }
    const payload: Record<string, unknown> = {
      variety: form.variety.trim() || null,
      quantity,
      unit: form.unit,
      grade: form.grade || null,
      freshness: form.freshness || null,
      harvest_date: form.harvest_date || null,
      expected_price: expectedPrice,
      description: form.description.trim() || null,
      state: form.state || farmerProfile?.state || null,
      district: form.district || farmerProfile?.district || null,
    };
    try {
      const updated = await api.patch<ProduceListing>(`/listings/mine/${editingId}`, payload);
      setFormOpen(false);
      setEditingId(null);
      setForm(EMPTY_FORM);
      setActionMessage({ kind: 'success', text: `Listing ${updated.listing_code} updated.` });
      await loadListings();
    } catch (e: any) {
      setActionMessage({ kind: 'error', text: e?.message || 'Could not update the listing.' });
    } finally {
      setSaving(false);
    }
  };

  const runListingAction = async (listingId: number, path: string, successText: string) => {
    setActionMessage(null);
    try {
      const updated = await api.post<ProduceListing>(`/listings/mine/${listingId}${path}`);
      setActionMessage({ kind: 'success', text: successText });
      await loadListings();
      return updated;
    } catch (e: any) {
      setActionMessage({ kind: 'error', text: e?.message || 'The action could not be completed.' });
      return null;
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
              <h2 className="text-sm font-extrabold text-[#0B3D23]">
                {editingId ? 'Edit produce listing' : 'Create a produce listing'}
              </h2>
              <p className="mt-0.5 text-[11px] text-[#527663]">
                Grades and freshness come from your own observation or a saved quality scan. They are never
                invented here.
              </p>
            </div>
            <button
              type="button"
              onClick={closeForm}
              className="rounded-lg p-1.5 text-[#527663] hover:bg-[#F0F7F2]"
              aria-label="Close form"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {formError && (
            <div className="mt-3 rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs font-semibold text-[#991B1B]">
              {formError}
            </div>
          )}

          <form onSubmit={editingId ? handleUpdateSubmit : handleCreateSubmit} className="mt-4 grid gap-4 sm:grid-cols-2">
            <Field label="Crop" required>
              <Select
                id="listing-crop"
                value={form.crop_id}
                onChange={(e) => setField('crop_id', e.target.value)}
                options={crops.map((c) => ({ value: c.crop_id, label: c.common_name }))}
                placeholder="Choose a crop"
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
            <Field label="Expected price per kg" hint="Your asking price. The buyer may negotiate.">
              <Input
                id="listing-price"
                type="number"
                min="0"
                step="any"
                value={form.expected_price}
                onChange={(e) => setField('expected_price', e.target.value)}
                placeholder="e.g. 28"
              />
            </Field>
            <Field label="Availability">
              <Select
                id="listing-status"
                value={form.status}
                onChange={(e) => setField('status', e.target.value)}
                options={STATUS_OPTIONS}
              />
            </Field>
            <Field label="Notes" className="sm:col-span-2">
              <Textarea
                id="listing-notes"
                value={form.description}
                onChange={(e) => setField('description', e.target.value)}
                placeholder="Anything the buyer should know (storage, packaging…)."
              />
            </Field>

            <div className="flex flex-col gap-2 sm:col-span-2 sm:flex-row">
              <Button type="submit" loading={saving}>
                {editingId ? 'Save changes' : 'Create listing'}
              </Button>
              <Button type="button" variant="outline" onClick={closeForm}>
                Cancel
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* Listings list */}
      <Card>
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-sm font-extrabold text-[#0B3D23]">Your listings</h2>
            <p className="mt-0.5 text-[11px] text-[#527663]">
              Active listings are visible to approved buyers. Deactivate or mark sold when the lot leaves your
              farm.
            </p>
          </div>
          <Button variant="outline" size="sm" icon={<RefreshCw className="h-3.5 w-3.5" />} onClick={() => void loadListings()}>
            Refresh
          </Button>
        </div>

        {error && <ErrorState title="Could not load listings" message={error} onRetry={() => void loadListings()} />}

        {!error && loading ? (
          <LoadingState />
        ) : !error && listings.length === 0 ? (
          <EmptyState
            title="No produce listings yet"
            message="Create your first listing and an approved buyer may discover it."
            action={
              <Button size="sm" icon={<Plus className="h-3.5 w-3.5" />} onClick={openCreate}>
                Create listing
              </Button>
            }
          />
        ) : (
          <div className="mt-4 space-y-3">
            {listings.map((listing) => (
              <div
                key={listing.id}
                className="rounded-2xl border border-[#DFEBE3] bg-[#FAFDFB] p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-[11px] font-bold text-[#527663]">{listing.listing_code}</span>
                      {statusChip(listing.status)}
                    </div>
                    <p className="mt-1 text-sm font-extrabold text-[#0B3D23]">
                      {cropName(listing.crop_id)}
                      {listing.variety ? <span className="font-bold text-[#527663]"> · {listing.variety}</span> : null}
                    </p>
                    <p className="mt-0.5 text-[11px] text-[#527663]">
                      Available: <strong className="text-[#0D3B23]">{formatQuantity(listing)}</strong>
                      {listing.harvest_date && (
                        <>
                          {' · '}
                          <Calendar className="inline h-3 w-3" /> Harvested{' '}
                          {formatDate(listing.harvest_date)}
                        </>
                      )}
                    </p>
                    <p className="mt-0.5 text-[11px] text-[#527663]">
                      Grade: {listing.grade ?? 'Not graded'} · Freshness:{' '}
                      {listing.freshness_label ?? 'Not supplied'}
                      {listing.asking_price_per_kg != null && (
                        <>
                          {' · '}
                          Expected price: <strong className="text-[#0D3B23]">₹{listing.asking_price_per_kg} / kg</strong>
                        </>
                      )}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {editingId !== listing.id && (
                      <Button size="sm" variant="outline" icon={<Pencil className="h-3.5 w-3.5" />} onClick={() => openEdit(listing)}>
                        Edit
                      </Button>
                    )}
                    {(listing.status === 'active' || listing.status === 'partially_available') && (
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
                            void runListingAction(listing.id, '/deactivate', `Listing ${listing.listing_code} deactivated.`)
                          }
                        >
                          Deactivate
                        </Button>
                      </>
                    )}
                    {['draft', 'withdrawn', 'inactive', 'expired'].includes(listing.status) && (
                      <Button
                        size="sm"
                        variant="secondary"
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
        )}
      </Card>

      {/* Incoming procurement requests */}
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-sm font-extrabold text-[#0B3D23]">Incoming procurement requests</h2>
            <p className="mt-0.5 text-[11px] text-[#527663]">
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
              <div key={r.id} className="rounded-2xl border border-[#DFEBE3] bg-[#FAFDFB] p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-[11px] font-bold text-[#527663]">{r.request_code}</span>
                      {statusChip(r.status)}
                    </div>
                    <p className="mt-1 text-sm font-extrabold text-[#0B3D23]">
                      <Building2 className="mr-1 inline h-3.5 w-3.5 text-[#4F8B68]" />
                      {r.buyer_organization || 'Approved buyer'}
                    </p>
                    <p className="mt-0.5 text-[11px] text-[#527663]">
                      Requested crop: <strong className="text-[#0D3B23]">{cropName(r.crop_id)}</strong>
                      {r.required_grade ? ` · Grade ${r.required_grade}` : ''} ·{' '}
                      <strong className="text-[#0D3B23]">{Number(r.quantity_kg).toLocaleString()} kg</strong>
                      {r.target_price_per_kg != null ? ` at ₹${r.target_price_per_kg}/kg` : ''}
                    </p>
                    <p className="mt-0.5 text-[11px] text-[#527663]">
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

      {/* Decline request modal */}
      <Modal
        isOpen={declineFor != null}
        onClose={() => setDeclineFor(null)}
        title="Decline procurement request"
        subtitle="The buyer will see the request as declined."
      >
        <form onSubmit={submitDecline} className="space-y-4">
          <p className="text-xs text-[#3D5B4B]">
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
          <Sparkles className="mt-px h-3.5 w-3.5 shrink-0 text-[#4F8B68]" />
          <span>
            Listings you create here are farmer-entered declarations. AI quality grades are only attached through a
            saved quality scan, never invented for a listing. Buyer discovery shows listings that are active or
            partially available, and hides sold, inactive or expired ones.
          </span>
        </span>
      </Notice>

      {/* Navigation hint for the next step */}
      <div className="flex items-center gap-2 text-xs text-[#527663]">
        <Store className="h-4 w-4" />
        <span>
          To see whether an approved buyer is interested, open{' '}
          <button type="button" onClick={() => onNavigate('industry-connect')} className="font-bold text-[#0D472B] hover:underline">
            Find buyers
          </button>
          .
        </span>
      </div>
    </div>
  );
};

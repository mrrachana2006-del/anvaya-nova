import React, { useCallback, useEffect, useState } from 'react';
import { Building2, Handshake, Package, RefreshCw, Search, X } from 'lucide-react';
import { PageId, ProduceListing, ProcurementRequest } from '../data/types';
import { api } from '../lib/apiClient';
import { useAuth } from '../lib/auth';
import {
  getCrops,
  getMyProcurementRequests,
  createProcurementRequest,
  withdrawProcurementRequest,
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
} from '../components/ui';
import { Modal } from '../components/common/Modal';
import { OffersPanel } from '../components/procurement/OffersPanel';

interface BuyerListingsProps {
  onNavigate: (page: PageId) => void;
}

const LISTING_PAGE_SIZE = 50;

export const BuyerListingsPage: React.FC<BuyerListingsProps> = ({ onNavigate }) => {
  const { user, buyerProfile } = useAuth();
  const buyerLocked = user?.role === 'buyer' && Boolean(buyerProfile) && !buyerProfile?.is_approved;
  const [listings, setListings] = useState<ProduceListing[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);

  const [cropId, setCropId] = useState('');
  const [variety, setVariety] = useState('');
  const [grade, setGrade] = useState('');
  const [freshness, setFreshness] = useState('');
  const [state, setState] = useState('');
  const [district, setDistrict] = useState('');
  const [minPrice, setMinPrice] = useState('');
  const [maxPrice, setMaxPrice] = useState('');
  const [minQty, setMinQty] = useState('');

  const [myRequests, setMyRequests] = useState<ProcurementRequest[]>([]);
  const [myRequestsLoading, setMyRequestsLoading] = useState(false);
  const [myRequestsError, setMyRequestsError] = useState<string | null>(null);

  const [requestModalOpen, setRequestModalOpen] = useState(false);
  const [requestListing, setRequestListing] = useState<ProduceListing | null>(null);
  const [requestQuantity, setRequestQuantity] = useState('');
  const [requestDeliveryLocation, setRequestDeliveryLocation] = useState('');
  const [requestDeliveryDate, setRequestDeliveryDate] = useState('');
  const [requestNotes, setRequestNotes] = useState('');
  const [requestError, setRequestError] = useState<string | null>(null);
  const [submittingRequest, setSubmittingRequest] = useState(false);
  const [actionMessage, setActionMessage] = useState<{ kind: 'success' | 'error'; text: string } | null>(null);

  const [crops, setCrops] = useState<CropSummary[]>([]);

  const load = useCallback(async (page = 1) => {
    setLoading(true);
    setError(null);
    const query: Record<string, string | number> = { page, page_size: LISTING_PAGE_SIZE };
    if (cropId) query.crop_id = cropId;
    if (variety.trim()) query.variety = variety.trim();
    if (grade) query.grade = grade;
    if (freshness) query.freshness = freshness;
    if (state.trim()) query.state = state.trim();
    if (district.trim()) query.district = district.trim();
    const min = Number(minPrice);
    const max = Number(maxPrice);
    if (Number.isFinite(min)) query.min_price = min;
    if (Number.isFinite(max)) query.max_price = max;
    const minQ = Number(minQty);
    if (Number.isFinite(minQ)) query.min_qty = minQ;

    try {
      const res = await api.get<{ total: number; items: ProduceListing[] }>('/listings', query);
      setListings(res.items ?? []);
      setTotalItems(res.total ?? 0);
      setTotalPages(Math.ceil((res.total ?? 0) / LISTING_PAGE_SIZE));
      setCurrentPage(page);
    } catch (e: any) {
      setError(e?.message || 'Could not load available produce listings.');
    } finally {
      setLoading(false);
    }
  }, [cropId, district, freshness, grade, minPrice, minQty, maxPrice, state, variety]);

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const cropsRes = await getCrops();
        if (mounted) setCrops(cropsRes.crops ?? []);
      } catch {
        /* crop names are optional in the listing rows */
      }
      if (mounted) await load(1);
    })();
    return () => {
      mounted = false;
    };
  }, [load]);

  const clearFilters = () => {
    setCropId('');
    setVariety('');
    setGrade('');
    setFreshness('');
    setState('');
    setDistrict('');
    setMinPrice('');
    setMaxPrice('');
    setMinQty('');
    setCurrentPage(1);
  };

  const loadMyRequests = useCallback(async () => {
    setMyRequestsLoading(true);
    setMyRequestsError(null);
    try {
      const res = await getMyProcurementRequests();
      setMyRequests(res.items ?? []);
    } catch (e: any) {
      setMyRequestsError(e?.message || 'Could not load your procurement requests.');
    } finally {
      setMyRequestsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (buyerLocked) return;
    void loadMyRequests();
  }, [buyerLocked, loadMyRequests]);

  const applyFilters = (e: React.FormEvent) => {
    e.preventDefault();
    void load(1);
  };

  const cropName = (cropId: string): string => {
    const crop = crops.find((c) => c.crop_id === cropId);
    return crop ? crop.common_name : cropId;
  };

  const formatQuantity = (listing: ProduceListing): string => {
    const value = listing.quantity ?? listing.quantity_kg;
    const unit = listing.unit || 'kg';
    return `${Number(value).toLocaleString()} ${unit}`;
  };

  const toLocalInput = (value: string | null): string => (value ? value.slice(0, 10) : '');

  const openRequestForm = (listing: ProduceListing) => {
    setRequestListing(listing);
    setRequestQuantity(String(listing.quantity_kg ?? listing.quantity ?? 1));
    setRequestDeliveryLocation('');
    setRequestDeliveryDate(new Date().toISOString().slice(0, 10));
    setRequestNotes('');
    setRequestError(null);
    setRequestModalOpen(true);
  };

  const closeRequestForm = () => {
    setRequestModalOpen(false);
    setRequestListing(null);
  };

  const submitRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!requestListing) return;
    const quantity = Number(requestQuantity);
    if (!Number.isFinite(quantity) || quantity <= 0) {
      setRequestError('Requested quantity must be greater than zero.');
      return;
    }
    if (!requestDeliveryDate) {
      setRequestError('Please choose a required delivery date.');
      return;
    }
    setSubmittingRequest(true);
    setRequestError(null);
    try {
      const created = await createProcurementRequest({
        listing_id: requestListing.id,
        quantity_kg: quantity,
        delivery_location: requestDeliveryLocation.trim() || null,
        delivery_date: requestDeliveryDate,
        notes: requestNotes.trim() || null,
      });
      setRequestModalOpen(false);
      setRequestListing(null);
      setActionMessage({ kind: 'success', text: `Procurement request ${created.request_code} sent to the farmer.` });
      await loadMyRequests();
    } catch (err: any) {
      setRequestError(err?.message || 'Could not send the procurement request.');
    } finally {
      setSubmittingRequest(false);
    }
  };

  const runWithdraw = async (requestId: number) => {
    try {
      await withdrawProcurementRequest(requestId);
      setActionMessage({ kind: 'success', text: 'Procurement request withdrawn. The farmer listing is unchanged.' });
      await loadMyRequests();
    } catch (e: any) {
      setActionMessage({ kind: 'error', text: e?.message || 'Could not withdraw the request.' });
    }
  };

  const statusChip = (status: string) => {
    const styles: Record<string, string> = {
      pending: 'bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]',
      withdrawn: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]',
      declined: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
      open: 'bg-[#EAF5EE] text-[#0E5E33] border-[#CEE5D7]',
      offers_received: 'bg-[#E0F2FE] text-[#075985] border-[#BAE6FD]',
      accepted: 'bg-[#DCFCE7] text-[#15803D] border-[#C2ECCF]',
      cancelled: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]',
      expired: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]',
    };
    const className = styles[status] ?? 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]';
    return (
      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${className}`}>{status}</span>
    );
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Buyer workspace"
        title="Explore produce"
        subtitle="Active listings from approved farmers. Prices and quantities come from farmer declarations only."
        icon={<Package className="h-6 w-6" />}
        actions={
          <Button variant="outline" onClick={() => onNavigate('buyer-dashboard')}>
            Buyer dashboard
          </Button>
        }
      />

      {error && <ErrorState title="Could not load listings" message={error} onRetry={() => void load()} />}

      <Card>
        <form onSubmit={applyFilters} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Crop">
            <Select
              value={cropId}
              onChange={(e) => setCropId(e.target.value)}
              options={crops.map((c) => ({ value: c.crop_id, label: c.common_name }))}
              placeholder="Any crop"
            />
          </Field>
          <Field label="Variety">
            <Input value={variety} onChange={(e) => setVariety(e.target.value)} placeholder="e.g. Desi" />
          </Field>
          <Field label="Grade">
            <Select value={grade} onChange={(e) => setGrade(e.target.value)} options={[
              { value: 'A', label: 'Grade A' },
              { value: 'B', label: 'Grade B' },
              { value: 'C', label: 'Grade C' },
            ]} placeholder="Any grade" />
          </Field>
          <Field label="Freshness">
            <Select value={freshness} onChange={(e) => setFreshness(e.target.value)} options={[
              { value: 'Fresh', label: 'Fresh' },
              { value: 'Moderate', label: 'Moderate' },
              { value: 'Poor', label: 'Poor' },
            ]} placeholder="Any" />
          </Field>
          <Field label="State">
            <Input value={state} onChange={(e) => setState(e.target.value)} placeholder="e.g. Karnataka" />
          </Field>
          <Field label="District">
            <Input value={district} onChange={(e) => setDistrict(e.target.value)} placeholder="e.g. Kolar" />
          </Field>
          <Field label="Min expected price (₹ / kg)">
            <Input type="number" min="0" step="any" value={minPrice} onChange={(e) => setMinPrice(e.target.value)} placeholder="0" />
          </Field>
          <Field label="Max expected price (₹ / kg)">
            <Input type="number" min="0" step="any" value={maxPrice} onChange={(e) => setMaxPrice(e.target.value)} placeholder="999" />
          </Field>
          <Field label="Min available quantity (kg)">
            <Input type="number" min="0" step="any" value={minQty} onChange={(e) => setMinQty(e.target.value)} placeholder="0" />
          </Field>
          <div className="flex items-end gap-2">
            <Button type="submit" icon={<Search className="h-4 w-4" />}>
              Search
            </Button>
            <Button type="button" variant="outline" onClick={clearFilters}>
              Clear
            </Button>
          </div>
        </form>
      </Card>

      {buyerLocked ? (
        <div className="rounded-2xl border border-[#FDE68A] bg-[#FFFBEB] p-5">
          <p className="text-sm font-extrabold text-[#92400E]">Buyer approval required</p>
          <p className="mt-1 text-xs leading-relaxed text-[#78350F]">
            Your organization{buyerProfile?.organization_name ? ` (${buyerProfile.organization_name})` : ''} is currently{' '}
            <strong>{buyerProfile?.verification?.replace(/_/g, ' ') ?? 'pending'}</strong>. Produce discovery opens only
            for approved buyers. An administrator reviews buyer registrations in “Buyer Approvals” — you will see active
            farmer listings here once your approval is complete.
          </p>
        </div>
      ) : !error && loading ? (
        <LoadingState />
      ) : !error && listings.length === 0 ? (
        <EmptyState
          title="No available listings right now"
          message="Check back later, or ask a farmer to create a listing. Sold, inactive and expired listings are never shown."
        />
      ) : (
        <>
          <div className="grid gap-4">
            {listings.map((listing) => (
            <Card key={listing.id}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-[11px] font-bold text-[#527663]">{listing.listing_code}</span>
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold border bg-[#DCFCE7] text-[#15803D] border-[#C2ECCF]">
                      AVAILABLE
                    </span>
                  </div>
                  <p className="mt-1 text-sm font-extrabold text-[#0B3D23]">
                    {cropName(listing.crop_id)}
                    {listing.variety ? <span className="font-bold text-[#527663]"> · {listing.variety}</span> : null}
                  </p>
                  <p className="mt-0.5 text-[11px] text-[#527663]">
                    Quantity: <strong className="text-[#0D3B23]">{formatQuantity(listing)}</strong>
                    {listing.harvest_date && (
                      <>
                        {' · '}
                        Harvested {new Date(listing.harvest_date).toLocaleDateString()}
                      </>
                    )}
                  </p>
                  <p className="mt-0.5 text-[11px] text-[#527663]">
                    Grade: {listing.grade ?? 'Not graded'} · Freshness: {listing.freshness_label ?? 'Not supplied'}
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-lg font-extrabold text-[#0B3A22]">
                    {listing.asking_price_per_kg != null ? `₹${listing.asking_price_per_kg} / kg` : 'Price on request'}
                  </p>
                  <p className="mt-0.5 text-[10px] text-[#6E907E]">
                    {listing.state ? `${listing.state}${listing.district ? ` · ${listing.district}` : ''}` : 'Location not shared'}
                  </p>
                </div>
              </div>
              <div className="mt-3 flex items-start gap-2 rounded-xl border border-[#DDE8E1] bg-[#F7FAF8] p-3">
                <Building2 className="mt-px h-4 w-4 shrink-0 text-[#4F8B68]" />
                <p className="text-[11px] leading-relaxed text-[#4F7360]">
                  Farmer-declared listing. An AI grade can only be linked through a saved quality scan, and it is
                  experimental — never an official AGMARK certificate. Buyers interact through the procurement
                  request flow.
                </p>
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <Button size="sm" variant="outline" onClick={() => openRequestForm(listing)} icon={<Handshake className="h-3.5 w-3.5" />}>
                  Request produce
                </Button>
                <span className="text-[11px] text-[#6E907E]">
                  {listing.asking_price_per_kg != null ? `Asking ₹${listing.asking_price_per_kg}/kg · ` : ''}
                  {Number(listing.quantity_kg ?? 0).toLocaleString()} kg available
                </span>
              </div>
            </Card>
          ))}
        </div>
        {totalPages > 1 && (
          <div className="flex items-center justify-between px-1 py-3 text-xs">
            <span className="text-[#527663]">
              Showing {(currentPage - 1) * LISTING_PAGE_SIZE + 1}–{Math.min(currentPage * LISTING_PAGE_SIZE, totalItems)} of {totalItems}
            </span>
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() => void load(currentPage - 1)}
                disabled={currentPage <= 1 || loading}
              >
                Previous
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => void load(currentPage + 1)}
                disabled={currentPage >= totalPages || loading}
              >
                Next
              </Button>
            </div>
          </div>
        )}
        </>
      )}

      {actionMessage && (
        <Notice tone={actionMessage.kind === 'success' ? 'success' : 'warning'} title={actionMessage.kind === 'success' ? 'Request updated' : 'Not updated'}>
          <span className="flex items-start gap-2">
            {actionMessage.kind === 'error' && <X className="mt-px h-4 w-4 shrink-0 text-[#4F8B68]" />}
            <span>{actionMessage.text}</span>
          </span>
        </Notice>
      )}

      {!buyerLocked && (
        <Card>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-sm font-extrabold text-[#0B3D23]">My procurement requests</h2>
              <p className="mt-0.5 text-[11px] text-[#527663]">
                Requests you sent to farmers. They are expressions of interest only — they never mark produce sold.
              </p>
            </div>
            <Button variant="outline" size="sm" onClick={() => void loadMyRequests()} icon={<RefreshCw className="h-3.5 w-3.5" />}>
              Refresh
            </Button>
          </div>

          {myRequestsError ? (
            <ErrorState title="Could not load requests" message={myRequestsError} onRetry={() => void loadMyRequests()} />
          ) : myRequestsLoading ? (
            <LoadingState />
          ) : myRequests.length === 0 ? (
            <EmptyState
              title="No procurement requests yet"
              message="Open an available listing and press “Request produce” to ask the farmer for a quantity."
            />
          ) : (
            <div className="space-y-3">
              {myRequests.map((r) => (
                <div key={r.id} className="rounded-xl border border-[#DDE8E1] bg-[#F7FAF8] p-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-[11px] font-bold text-[#527663]">{r.request_code}</span>
                        {statusChip(r.status)}
                      </div>
                      <p className="mt-1 text-sm font-extrabold text-[#0B3D23]">
                        {cropName(r.crop_id)}
                        {r.required_grade ? ` · Grade ${r.required_grade}` : ''}
                      </p>
                      <p className="mt-0.5 text-[11px] text-[#527663]">
                        You requested <strong className="text-[#0D3B23]">{Number(r.quantity_kg).toLocaleString()} kg</strong>
                        {r.target_price_per_kg != null ? ` at ₹${r.target_price_per_kg}/kg` : ''}
                        {r.delivery_date ? ` · Delivery by ${new Date(r.delivery_date).toLocaleDateString()}` : ''}
                      </p>
                      {r.status === 'declined' && r.decline_reason ? (
                        <p className="mt-1 text-[11px] text-[#B45309]">
                          Farmer note: {r.decline_reason}
                        </p>
                      ) : null}
                    </div>
                    <div className="text-right">
                      {r.status === 'pending' ? (
                        <Button size="sm" variant="outline" onClick={() => void runWithdraw(r.id)}>
                          Withdraw
                        </Button>
                      ) : (
                        <span className="text-[11px] text-[#6E907E]">Closed</span>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {!buyerLocked && (
        <OffersPanel role="buyer" requests={myRequests} listings={listings} crops={crops} />
      )}

      <Notice tone="neutral">
        <span className="flex items-start gap-2">
          <X className="mt-px h-4 w-4 shrink-0 text-[#4F8B68]" />
          <span>
            Availability filters only show listings whose status is active or partially available. Sold, inactive and
            expired listings are never listed as available. Procurement requests do not reserve or deduct stock.
          </span>
        </span>
      </Notice>

      {/* Procurement request form */}
      <Modal
        isOpen={requestModalOpen}
        onClose={closeRequestForm}
        title="Request produce"
        subtitle="Tell the farmer how much you would like. The farmer reviews it before deciding."
      >
        {requestListing && (
          <form onSubmit={submitRequest} className="space-y-4">
            <div className="rounded-xl border border-[#DDE8E1] bg-[#F7FAF8] p-3 text-xs text-[#3D5B4B]">
              <p className="font-extrabold text-[#0B3D23]">
                {cropName(requestListing.crop_id)}
                {requestListing.variety ? ` · ${requestListing.variety}` : ''}
              </p>
              <p className="mt-0.5">
                Available: <strong>{Number(requestListing.quantity_kg ?? 0).toLocaleString()} kg</strong>
                {requestListing.asking_price_per_kg != null ? ` · Asking ₹${requestListing.asking_price_per_kg}/kg` : ''}
              </p>
            </div>

            <Field label="Requested quantity (kg)" required error={requestError ?? undefined}>
              <Input
                type="number"
                min="0"
                step="any"
                value={requestQuantity}
                onChange={(e) => setRequestQuantity(e.target.value)}
                required
              />
            </Field>
            <Field label="Delivery location" hint="Optional — where the buyer would collect / deliver.">
              <Input value={requestDeliveryLocation} onChange={(e) => setRequestDeliveryLocation(e.target.value)} placeholder="e.g. Hosakote Hub" />
            </Field>
            <Field label="Required delivery date" required>
              <Input type="date" value={requestDeliveryDate} onChange={(e) => setRequestDeliveryDate(e.target.value)} required />
            </Field>
            <Field label="Remarks" hint="Optional — quality requirements, packaging, timing.">
              <textarea
                className="w-full rounded-xl border border-[#CFE0D5] bg-white px-3 py-2.5 text-sm text-[#12271D] placeholder:text-[#8AA79A] focus:outline-none focus:ring-2 focus:ring-[#10B981]/40"
                rows={3}
                value={requestNotes}
                onChange={(e) => setRequestNotes(e.target.value)}
              />
            </Field>

            {requestError && (
              <p className="text-[11px] font-semibold text-[#B91C1C]" role="alert">{requestError}</p>
            )}

            <div className="flex flex-wrap items-center gap-2">
              <Button type="submit" loading={submittingRequest}>Send request</Button>
              <Button type="button" variant="outline" onClick={closeRequestForm}>Cancel</Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
};

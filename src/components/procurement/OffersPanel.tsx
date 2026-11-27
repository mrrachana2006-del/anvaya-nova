import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ArrowLeftRight,
  Building2,
  Check,
  Handshake,
  History as HistoryIcon,
  RefreshCw,
  X,
} from 'lucide-react';
import { Offer, ProcurementRequest, ProduceListing, ContractRecord } from '../../data/types';
import {
  CropSummary,
  acceptIncomingOffer,
  acceptMyOffer,
  counterIncomingOffer,
  counterMyOffer,
  createOffer,
  declineIncomingOffer,
  declineMyOffer,
  generateContractFromIncomingOffer,
  generateContractFromOffer,
  getIncomingContracts,
  getIncomingOfferHistory,
  getIncomingOffers,
  getMyContracts,
  getMyOfferHistory,
  getMyOffers,
  withdrawOffer,
} from '../../services/api';
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Input,
  LoadingState,
  Notice,
  Select,
  Textarea,
} from '../ui';
import { Modal } from '../common/Modal';

type Role = 'buyer' | 'farmer';

interface OffersPanelProps {
  role: Role;
  requests: ProcurementRequest[];
  listings: ProduceListing[];
  crops: CropSummary[];
  /** Navigate to the role's contract register after generating a contract. */
  onOpenContracts?: () => void;
}

const STATUS_STYLES: Record<string, string> = {
  pending: 'bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]',
  countered: 'bg-[#E0F2FE] text-[#075985] border-[#BAE6FD]',
  accepted: 'bg-[#DCFCE7] text-[#15803D] border-[#C2ECCF]',
  declined: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
  withdrawn: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]',
  submitted: 'bg-[#E0F2FE] text-[#075985] border-[#BAE6FD]',
  shortlisted: 'bg-[#E0F2FE] text-[#075985] border-[#BAE6FD]',
  rejected: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
};

const statusChip = (status: string) => (
  <span
    className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${
      STATUS_STYLES[status] ?? 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]'
    }`}
  >
    {status}
  </span>
);

const money = (value: number) => `₹${Number(value).toLocaleString('en-IN')}`;
const kg = (value: number) => `${Number(value).toLocaleString('en-IN')} kg`;

const when = (value: string) => {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
};

export const OffersPanel: React.FC<OffersPanelProps> = ({
  role,
  requests,
  listings,
  crops,
  onOpenContracts,
}) => {
  const [offers, setOffers] = useState<Offer[]>([]);
  const [contractsByOffer, setContractsByOffer] = useState<Record<number, ContractRecord>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ kind: 'success' | 'error'; text: string } | null>(null);
  const [generatingOfferId, setGeneratingOfferId] = useState<number | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [selectedRequestId, setSelectedRequestId] = useState('');
  const [formPrice, setFormPrice] = useState('');
  const [formQuantity, setFormQuantity] = useState('');
  const [formTerms, setFormTerms] = useState('');
  const [formMessage, setFormMessage] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const [actionId, setActionId] = useState<number | null>(null);
  const [declineTarget, setDeclineTarget] = useState<Offer | null>(null);
  const [declineReason, setDeclineReason] = useState('');
  const [declining, setDeclining] = useState(false);

  const [counterTarget, setCounterTarget] = useState<Offer | null>(null);
  const [counterPrice, setCounterPrice] = useState('');
  const [counterQuantity, setCounterQuantity] = useState('');
  const [counterTerms, setCounterTerms] = useState('');
  const [counterMessage, setCounterMessage] = useState('');
  const [counterError, setCounterError] = useState<string | null>(null);
  const [countering, setCountering] = useState(false);

  const [historyOffer, setHistoryOffer] = useState<Offer | null>(null);
  const [historyItems, setHistoryItems] = useState<Offer[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);

  const cropName = useCallback(
    (cropId: string) => crops.find((crop) => crop.crop_id === cropId)?.common_name ?? cropId,
    [crops],
  );

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = role === 'buyer' ? await getMyOffers() : await getIncomingOffers();
      setOffers(res.items ?? []);
      // Contracts are loaded separately so a contract hiccup never hides the offer history.
      const contractRes =
        role === 'buyer'
          ? await getMyContracts().catch(() => ({ items: [] as ContractRecord[] }))
          : await getIncomingContracts().catch(() => ({ items: [] as ContractRecord[] }));
      const map: Record<number, ContractRecord> = {};
      (contractRes.items ?? []).forEach((contract) => {
        if (contract.offer_id != null) map[contract.offer_id] = contract;
      });
      setContractsByOffer(map);
    } catch (e: any) {
      setError(e?.message || 'Could not load offers.');
    } finally {
      setLoading(false);
    }
  }, [role]);

  useEffect(() => {
    void load();
  }, [load]);

  const requestById = useMemo(() => {
    const map = new Map<number, ProcurementRequest>();
    requests.forEach((request) => map.set(request.id, request));
    return map;
  }, [requests]);

  const listingById = useMemo(() => {
    const map = new Map<number, ProduceListing>();
    listings.forEach((listing) => map.set(listing.id, listing));
    return map;
  }, [listings]);

  const acceptedRequestIds = useMemo(
    () => new Set(offers.filter((offer) => offer.status === 'accepted').map((offer) => offer.request_id)),
    [offers],
  );
  const pendingRequestIds = useMemo(
    () => new Set(offers.filter((offer) => offer.status === 'pending').map((offer) => offer.request_id)),
    [offers],
  );

  const eligibleRequests = useMemo(
    () =>
      requests.filter(
        (request) =>
          request.status === 'pending' &&
          !acceptedRequestIds.has(request.id) &&
          !pendingRequestIds.has(request.id),
      ),
    [requests, acceptedRequestIds, pendingRequestIds],
  );

  const selectedRequest = requestById.get(Number(selectedRequestId)) ?? null;
  const selectedListing =
    selectedRequest?.listing_id != null ? listingById.get(selectedRequest.listing_id) ?? null : null;

  const requestOptions = eligibleRequests.map((request) => ({
    value: String(request.id),
    label: `${request.request_code} · ${cropName(request.crop_id)} · ${kg(Number(request.quantity_kg))}`,
  }));

  const fillOfferDefaults = (request: ProcurementRequest | null) => {
    if (!request) return;
    const listing = request.listing_id != null ? listingById.get(request.listing_id) : undefined;
    setFormPrice(String(request.target_price_per_kg ?? listing?.asking_price_per_kg ?? ''));
    setFormQuantity(String(request.quantity_kg));
    setFormTerms('');
    setFormMessage('');
    setFormError(null);
  };

  const openCreate = () => {
    const first = eligibleRequests[0];
    setSelectedRequestId(first ? String(first.id) : '');
    fillOfferDefaults(first ?? null);
    setCreateOpen(true);
  };

  const submitOffer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedRequest) {
      setFormError('Choose an eligible procurement request.');
      return;
    }
    const price = Number(formPrice);
    const quantity = Number(formQuantity);
    if (!Number.isFinite(price) || price <= 0) {
      setFormError('Offered price must be greater than zero.');
      return;
    }
    if (!Number.isFinite(quantity) || quantity <= 0) {
      setFormError('Offered quantity must be greater than zero.');
      return;
    }
    if (quantity > Number(selectedRequest.quantity_kg)) {
      setFormError('Offered quantity cannot exceed the procurement request quantity.');
      return;
    }
    if (selectedListing && quantity > Number(selectedListing.quantity_kg)) {
      setFormError('Offered quantity cannot exceed the available listing quantity.');
      return;
    }

    setSaving(true);
    setFormError(null);
    try {
      const created = await createOffer(selectedRequest.id, {
        offered_price_per_kg: price,
        quantity_kg: quantity,
        delivery_terms: formTerms.trim() || null,
        message: formMessage.trim() || null,
      });
      setCreateOpen(false);
      setNotice({ kind: 'success', text: `Offer ${created.offer_code} sent to the farmer.` });
      await load();
    } catch (err: any) {
      setFormError(err?.message || 'Could not send the offer.');
    } finally {
      setSaving(false);
    }
  };

  const runAccept = async (offer: Offer) => {
    setActionId(offer.id);
    setNotice(null);
    try {
      const updated =
        role === 'buyer' ? await acceptMyOffer(offer.id) : await acceptIncomingOffer(offer.id);
      setNotice({
        kind: 'success',
        text: `Offer ${updated.offer_code} accepted at ${money(updated.offered_price_per_kg)}/kg. This records agreement only — no stock is reserved.`,
      });
      await load();
    } catch (err: any) {
      setNotice({ kind: 'error', text: err?.message || 'Could not accept the offer.' });
    } finally {
      setActionId(null);
    }
  };

  const runGenerateContract = async (offer: Offer) => {
    setGeneratingOfferId(offer.id);
    setNotice(null);
    try {
      const contract =
        role === 'buyer'
          ? await generateContractFromOffer(offer.id)
          : await generateContractFromIncomingOffer(offer.id);
      setNotice({
        kind: 'success',
        text: `Contract ${contract.contract_code} generated from accepted offer ${offer.offer_code}. Both parties must now confirm it in Contracts.`,
      });
      await load();
    } catch (err: any) {
      setNotice({ kind: 'error', text: err?.message || 'Could not generate the contract.' });
    } finally {
      setGeneratingOfferId(null);
    }
  };

  const runWithdraw = async (offer: Offer) => {
    setActionId(offer.id);
    setNotice(null);
    try {
      const updated = await withdrawOffer(offer.id);
      setNotice({ kind: 'success', text: `Offer ${updated.offer_code} withdrawn.` });
      await load();
    } catch (err: any) {
      setNotice({ kind: 'error', text: err?.message || 'Could not withdraw the offer.' });
    } finally {
      setActionId(null);
    }
  };

  const openDecline = (offer: Offer) => {
    setDeclineTarget(offer);
    setDeclineReason('');
  };

  const submitDecline = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!declineTarget) return;
    setDeclining(true);
    setNotice(null);
    try {
      const updated =
        role === 'buyer'
          ? await declineMyOffer(declineTarget.id, declineReason.trim() || undefined)
          : await declineIncomingOffer(declineTarget.id, declineReason.trim() || undefined);
      setDeclineTarget(null);
      setDeclineReason('');
      setNotice({ kind: 'success', text: `Offer ${updated.offer_code} declined.` });
      await load();
    } catch (err: any) {
      setNotice({ kind: 'error', text: err?.message || 'Could not decline the offer.' });
    } finally {
      setDeclining(false);
    }
  };

  const openCounter = (offer: Offer) => {
    setCounterTarget(offer);
    setCounterPrice(String(offer.offered_price_per_kg));
    setCounterQuantity(String(offer.quantity_kg));
    setCounterTerms(offer.delivery_terms ?? '');
    setCounterMessage('');
    setCounterError(null);
  };

  const submitCounter = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!counterTarget) return;
    const price = Number(counterPrice);
    const quantity = Number(counterQuantity);
    if (!Number.isFinite(price) || price <= 0) {
      setCounterError('Counter price must be greater than zero.');
      return;
    }
    if (!Number.isFinite(quantity) || quantity <= 0) {
      setCounterError('Counter quantity must be greater than zero.');
      return;
    }
    setCountering(true);
    setCounterError(null);
    try {
      const payload = {
        offered_price_per_kg: price,
        quantity_kg: quantity,
        delivery_terms: counterTerms.trim() || null,
        message: counterMessage.trim() || null,
      };
      const updated =
        role === 'buyer'
          ? await counterMyOffer(counterTarget.id, payload)
          : await counterIncomingOffer(counterTarget.id, payload);
      setCounterTarget(null);
      setNotice({ kind: 'success', text: `Counteroffer ${updated.offer_code} sent.` });
      await load();
    } catch (err: any) {
      setCounterError(err?.message || 'Could not send the counteroffer.');
    } finally {
      setCountering(false);
    }
  };

  const openHistory = async (offer: Offer) => {
    setHistoryOffer(offer);
    setHistoryItems([]);
    setHistoryError(null);
    setHistoryLoading(true);
    try {
      const res =
        role === 'buyer' ? await getMyOfferHistory(offer.id) : await getIncomingOfferHistory(offer.id);
      setHistoryItems(res.items ?? []);
    } catch (err: any) {
      setHistoryError(err?.message || 'Could not load negotiation history.');
    } finally {
      setHistoryLoading(false);
    }
  };

  const actorLabel = (offer: Offer) => {
    if (role === 'buyer') return offer.actor_role === 'buyer' ? 'Your offer' : 'Farmer counteroffer';
    return offer.actor_role === 'farmer' ? 'Your counteroffer' : 'Buyer offer';
  };

  const canAct = (offer: Offer) =>
    offer.status === 'pending' &&
    ((role === 'buyer' && offer.actor_role === 'farmer') ||
      (role === 'farmer' && offer.actor_role === 'buyer'));

  return (
    <>
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-sm font-extrabold text-[#0B3D23]">
              {role === 'buyer' ? 'Offers & farmer responses' : 'Incoming offers'}
            </h2>
            <p className="mt-0.5 text-[11px] text-[#527663]">
              {role === 'buyer'
                ? 'Every offer and counteroffer is preserved. Accepting records agreement only. A contract is generated separately from an accepted offer — stock is never reserved or deducted.'
                : 'Buyer offers for your listings. Accepting records agreement only. Either party can turn an accepted offer into a contract, which both sides must confirm.'}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {role === 'buyer' && (
              <Button
                size="sm"
                onClick={openCreate}
                disabled={loading || eligibleRequests.length === 0}
                icon={<Handshake className="h-3.5 w-3.5" />}
              >
                Make offer
              </Button>
            )}
            <Button
              variant="outline"
              size="sm"
              onClick={() => void load()}
              icon={<RefreshCw className="h-3.5 w-3.5" />}
            >
              Refresh
            </Button>
          </div>
        </div>

        {notice && (
          <div className="mt-3">
            <Notice
              tone={notice.kind === 'success' ? 'success' : 'warning'}
              title={notice.kind === 'success' ? 'Offer updated' : 'Not updated'}
            >
              <span>{notice.text}</span>
            </Notice>
          </div>
        )}

        {error ? (
          <ErrorState title="Could not load offers" message={error} onRetry={() => void load()} />
        ) : loading ? (
          <LoadingState />
        ) : offers.length === 0 ? (
          <EmptyState
            title={role === 'buyer' ? 'No offers yet' : 'No incoming offers'}
            message={
              role === 'buyer'
                ? eligibleRequests.length === 0
                  ? 'Create a procurement request first, then make an offer from here.'
                  : 'Use “Make offer” to propose a price and quantity to the farmer.'
                : 'When an approved buyer offers on one of your listings, it will appear here.'
            }
          />
        ) : (
          <div className="mt-4 space-y-3">
            {offers.map((offer) => (
              <div key={offer.id} className="rounded-2xl border border-[#DFEBE3] bg-[#FAFDFB] p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-[11px] font-bold text-[#527663]">{offer.offer_code}</span>
                      {statusChip(offer.status)}
                      <span className="text-[10px] font-bold uppercase tracking-wide text-[#6E907E]">
                        {actorLabel(offer)}
                      </span>
                    </div>
                    <p className="mt-1 text-sm font-extrabold text-[#0B3D23]">
                      {cropName(offer.crop_id)} · {kg(Number(offer.quantity_kg))}
                    </p>
                    <p className="mt-0.5 text-[11px] text-[#527663]">
                      Request <strong className="text-[#0D3B23]">{offer.request_code}</strong>
                      {offer.buyer_organization ? (
                        <>
                          {' · '}
                          <Building2 className="inline h-3 w-3" /> {offer.buyer_organization}
                        </>
                      ) : null}
                    </p>
                    <p className="mt-1 text-[11px] text-[#527663]">
                      Offered <strong className="text-[#0D3B23]">{money(offer.offered_price_per_kg)}/kg</strong>
                      {offer.delivery_terms ? ` · ${offer.delivery_terms}` : ''}
                      {' · '}
                      {when(offer.created_at)}
                    </p>
                    {offer.message ? (
                      <p className="mt-1 text-[11px] italic text-[#4F7360]">“{offer.message}”</p>
                    ) : null}
                    {offer.response_note ? (
                      <p className="mt-1 text-[11px] text-[#B45309]">Response note: {offer.response_note}</p>
                    ) : null}
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {canAct(offer) && (
                      <>
                        <Button
                          size="sm"
                          onClick={() => void runAccept(offer)}
                          loading={actionId === offer.id}
                          icon={<Check className="h-3.5 w-3.5" />}
                        >
                          Accept
                        </Button>
                        <Button size="sm" variant="outline" onClick={() => openDecline(offer)}>
                          Decline
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => openCounter(offer)}
                          icon={<ArrowLeftRight className="h-3.5 w-3.5" />}
                        >
                          Counter
                        </Button>
                      </>
                    )}
                    {role === 'buyer' && offer.status === 'pending' && offer.actor_role === 'buyer' && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => void runWithdraw(offer)}
                        loading={actionId === offer.id}
                      >
                        Withdraw
                      </Button>
                    )}
                    {role === 'farmer' && offer.status === 'pending' && offer.actor_role === 'farmer' && (
                      <span className="text-[11px] text-[#6E907E]">Waiting for buyer</span>
                    )}
                    {offer.status === 'pending' && canAct(offer) && (
                      <span className="text-[11px] font-semibold text-[#0F6E38]">Action needed</span>
                    )}
                    {offer.status === 'accepted' && (
                      contractsByOffer[offer.id] ? (
                        <>
                          <span className="text-[10px] font-bold uppercase tracking-wide text-[#15803D]">
                            Contract {contractsByOffer[offer.id].contract_code}
                          </span>
                          {onOpenContracts && (
                            <Button size="sm" variant="outline" onClick={onOpenContracts}>
                              View contract
                            </Button>
                          )}
                        </>
                      ) : (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => void runGenerateContract(offer)}
                          loading={generatingOfferId === offer.id}
                        >
                          Generate contract
                        </Button>
                      )
                    )}
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => void openHistory(offer)}
                      icon={<HistoryIcon className="h-3.5 w-3.5" />}
                    >
                      History
                    </Button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Initial offer form */}
      <Modal
        isOpen={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Make an offer"
        subtitle="Offer a price and quantity against one of your pending procurement requests."
      >
        <form onSubmit={submitOffer} className="space-y-4">
          {eligibleRequests.length === 0 ? (
            <p className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-3 text-xs text-[#78350F]">
              No pending request is currently eligible for a new offer. Create a procurement request, or wait for an
              existing negotiation to close.
            </p>
          ) : (
            <>
              <Field label="Procurement request" required>
                <Select
                  value={selectedRequestId}
                  onChange={(e) => {
                    setSelectedRequestId(e.target.value);
                    fillOfferDefaults(requestById.get(Number(e.target.value)) ?? null);
                  }}
                  options={requestOptions}
                  placeholder="Choose a request"
                />
              </Field>

              {selectedRequest && (
                <div className="rounded-xl border border-[#DDE8E1] bg-[#F7FAF8] p-3 text-xs text-[#3D5B4B]">
                  <p className="font-extrabold text-[#0B3D23]">
                    {cropName(selectedRequest.crop_id)}
                    {selectedRequest.required_grade ? ` · Grade ${selectedRequest.required_grade}` : ''}
                  </p>
                  <p className="mt-0.5">
                    Requested: <strong>{kg(Number(selectedRequest.quantity_kg))}</strong>
                    {selectedRequest.target_price_per_kg != null
                      ? ` · Target ${money(selectedRequest.target_price_per_kg)}/kg`
                      : ''}
                  </p>
                  {selectedListing && (
                    <p className="mt-0.5">
                      Listing available: <strong>{kg(Number(selectedListing.quantity_kg))}</strong>
                      {selectedListing.asking_price_per_kg != null
                        ? ` · Asking ${money(selectedListing.asking_price_per_kg)}/kg`
                        : ''}
                    </p>
                  )}
                </div>
              )}

              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Your price (₹ / kg)" required>
                  <Input
                    type="number"
                    min="0"
                    step="any"
                    value={formPrice}
                    onChange={(e) => setFormPrice(e.target.value)}
                    placeholder="e.g. 24"
                  />
                </Field>
                <Field label="Quantity (kg)" required>
                  <Input
                    type="number"
                    min="0"
                    step="any"
                    value={formQuantity}
                    onChange={(e) => setFormQuantity(e.target.value)}
                    placeholder="e.g. 300"
                  />
                </Field>
              </div>
              <Field label="Delivery terms" hint="Optional — collection point or timing.">
                <Input
                  value={formTerms}
                  onChange={(e) => setFormTerms(e.target.value)}
                  placeholder="e.g. Ex-farm, buyer arranges pickup"
                />
              </Field>
              <Field label="Remarks" hint="Optional — packaging, quality or scheduling.">
                <Textarea
                  rows={3}
                  value={formMessage}
                  onChange={(e) => setFormMessage(e.target.value)}
                  placeholder="Anything the farmer should know about this offer."
                />
              </Field>

              {formError && (
                <p className="text-[11px] font-semibold text-[#B91C1C]" role="alert">
                  {formError}
                </p>
              )}

              <div className="flex flex-wrap items-center gap-2">
                <Button type="submit" loading={saving}>Send offer</Button>
                <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
                  Cancel
                </Button>
              </div>
            </>
          )}
        </form>
      </Modal>

      {/* Decline response */}
      <Modal
        isOpen={declineTarget != null}
        onClose={() => setDeclineTarget(null)}
        title="Decline offer"
        subtitle="The other party will see this offer as declined."
      >
        <form onSubmit={submitDecline} className="space-y-4">
          <p className="text-xs text-[#3D5B4B]">
            Decline {declineTarget ? `${money(declineTarget.offered_price_per_kg)}/kg for ${kg(Number(declineTarget.quantity_kg))}` : ''}?
            You may add a short reason.
          </p>
          <Field label="Reason (optional)">
            <Textarea
              rows={3}
              value={declineReason}
              onChange={(e) => setDeclineReason(e.target.value)}
              placeholder="e.g. Price below my target."
            />
          </Field>
          <div className="flex flex-wrap items-center gap-2">
            <Button type="submit" variant="danger" loading={declining}>Decline offer</Button>
            <Button type="button" variant="outline" onClick={() => setDeclineTarget(null)}>
              Cancel
            </Button>
          </div>
        </form>
      </Modal>

      {/* Counteroffer response */}
      <Modal
        isOpen={counterTarget != null}
        onClose={() => setCounterTarget(null)}
        title="Send a counteroffer"
        subtitle="The previous offer is kept in the negotiation history."
      >
        <form onSubmit={submitCounter} className="space-y-4">
          {counterTarget && (
            <p className="rounded-xl border border-[#DDE8E1] bg-[#F7FAF8] p-3 text-xs text-[#3D5B4B]">
              Responding to <strong>{money(counterTarget.offered_price_per_kg)}/kg</strong> for{' '}
              <strong>{kg(Number(counterTarget.quantity_kg))}</strong> on request{' '}
              <strong>{counterTarget.request_code}</strong>.
            </p>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Counter price (₹ / kg)" required>
              <Input
                type="number"
                min="0"
                step="any"
                value={counterPrice}
                onChange={(e) => setCounterPrice(e.target.value)}
              />
            </Field>
            <Field label="Quantity (kg)" required>
              <Input
                type="number"
                min="0"
                step="any"
                value={counterQuantity}
                onChange={(e) => setCounterQuantity(e.target.value)}
              />
            </Field>
          </div>
          <Field label="Delivery terms" hint="Optional.">
            <Input
              value={counterTerms}
              onChange={(e) => setCounterTerms(e.target.value)}
              placeholder="e.g. Ex-farm"
            />
          </Field>
          <Field label="Remarks" hint="Optional.">
            <Textarea
              rows={3}
              value={counterMessage}
              onChange={(e) => setCounterMessage(e.target.value)}
              placeholder="Explain your counteroffer."
            />
          </Field>
          {counterError && (
            <p className="text-[11px] font-semibold text-[#B91C1C]" role="alert">{counterError}</p>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <Button type="submit" loading={countering}>Send counteroffer</Button>
            <Button type="button" variant="outline" onClick={() => setCounterTarget(null)}>
              Cancel
            </Button>
          </div>
        </form>
      </Modal>

      {/* Negotiation timeline */}
      <Modal
        isOpen={historyOffer != null}
        onClose={() => setHistoryOffer(null)}
        title="Negotiation history"
        subtitle="Every price and response is preserved in chronological order."
      >
        {historyError ? (
          <ErrorState
            title="Could not load history"
            message={historyError}
            onRetry={() => historyOffer && void openHistory(historyOffer)}
          />
        ) : historyLoading ? (
          <LoadingState />
        ) : historyItems.length === 0 ? (
          <EmptyState title="No history" message="This negotiation has no recorded events yet." />
        ) : (
          <ol className="relative space-y-4 border-l border-[#CFE0D5] pl-4">
            {historyItems.map((item) => (
              <li key={item.id} className="relative">
                <span className="absolute -left-[22px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-white bg-[#2F7A52]" />
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-extrabold text-[#0B3D23]">
                    {item.actor_role === 'buyer' ? 'Buyer offer' : 'Farmer counteroffer'}
                  </span>
                  {statusChip(item.status)}
                  <span className="text-[10px] text-[#6E907E]">{when(item.created_at)}</span>
                </div>
                <p className="mt-1 text-sm font-extrabold text-[#0D472B]">
                  {money(item.offered_price_per_kg)}/kg · {kg(Number(item.quantity_kg))}
                </p>
                <p className="text-[11px] text-[#527663]">
                  {item.offer_code}
                  {item.delivery_terms ? ` · ${item.delivery_terms}` : ''}
                </p>
                {item.message ? (
                  <p className="mt-1 text-[11px] italic text-[#4F7360]">“{item.message}”</p>
                ) : null}
                {item.response_note ? (
                  <p className="mt-1 text-[11px] text-[#B45309]">Response: {item.response_note}</p>
                ) : null}
              </li>
            ))}
          </ol>
        )}
      </Modal>
    </>
  );
};

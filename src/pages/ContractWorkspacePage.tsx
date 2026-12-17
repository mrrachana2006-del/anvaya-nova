import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Check,
  ClipboardList,
  Download,
  FileText,
  RefreshCw,
  ShieldCheck,
  X,
} from 'lucide-react';
import { ContractRecord, PageId } from '../data/types';
import { api } from '../lib/apiClient';
import {
  ContractRole,
  canCancelContract,
  canConfirmContract,
  contractNextAction,
  contractStatusLabel,
  contractStatusTone,
} from '../lib/contracts';
import {
  cancelIncomingContract,
  cancelMyContract,
  confirmIncomingContract,
  confirmMyContract,
  contractDocumentPath,
  getIncomingContracts,
  getMyContracts,
} from '../services/api';
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  LoadingState,
  Notice,
  PageHeader,
  Select,
  Textarea,
} from '../components/ui';
import { Modal } from '../components/common/Modal';

interface ContractWorkspaceProps {
  role: ContractRole;
  onNavigate?: (page: PageId) => void;
}

const STATUS_CLASSES: Record<string, string> = {
  success: 'bg-[#DCFCE7] text-[#15803D] border-[#C2ECCF]',
  warning: 'bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]',
  info: 'bg-[#E0F2FE] text-[#075985] border-[#BAE6FD]',
  danger: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
  neutral: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]',
};

const money = (value: number) => `₹${Number(value).toLocaleString('en-IN')}`;
const kg = (value: number, unit?: string | null) =>
  `${Number(value).toLocaleString('en-IN')} ${unit || 'kg'}`;
const when = (value: string | null) => {
  if (!value) return '—';
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
};

const statusChip = (status: string) => {
  const tone = contractStatusTone(status);
  return (
    <span
      className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${
        STATUS_CLASSES[tone] ?? STATUS_CLASSES.neutral
      }`}
    >
      {contractStatusLabel(status)}
    </span>
  );
};

/**
 * Contract workspace shared by both roles (Phase 3.2.2.3).
 *
 * Every figure comes from the frozen snapshot returned by the API. Confirmation buttons only ever
 * act on the signed-in party's own record: the UI never offers a way to confirm for the other side.
 */
export const ContractWorkspacePage: React.FC<ContractWorkspaceProps> = ({ role, onNavigate }) => {
  const [contracts, setContracts] = useState<ContractRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ kind: 'success' | 'error'; text: string } | null>(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [actionId, setActionId] = useState<number | null>(null);
  const [detail, setDetail] = useState<ContractRecord | null>(null);
  const [cancelTarget, setCancelTarget] = useState<ContractRecord | null>(null);
  const [cancelReason, setCancelReason] = useState('');
  const [cancelError, setCancelError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res =
        role === 'buyer'
          ? await getMyContracts(statusFilter || undefined)
          : await getIncomingContracts(statusFilter || undefined);
      setContracts(res.items ?? []);
    } catch (e: any) {
      setError(e?.message || 'Could not load contracts.');
    } finally {
      setLoading(false);
    }
  }, [role, statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const counts = useMemo(
    () => ({
      total: contracts.length,
      awaitingYou: contracts.filter((contract) => canConfirmContract(contract, role)).length,
      confirmed: contracts.filter((contract) => contract.status === 'confirmed').length,
      cancelled: contracts.filter((contract) => contract.status === 'cancelled').length,
    }),
    [contracts, role],
  );

  const runConfirm = async (contract: ContractRecord) => {
    setActionId(contract.id);
    setNotice(null);
    try {
      const updated =
        role === 'buyer'
          ? await confirmMyContract(contract.id)
          : await confirmIncomingContract(contract.id);
      setNotice({
        kind: 'success',
        text:
          updated.status === 'confirmed'
            ? `${updated.contract_code} is now confirmed by both parties.`
            : `Your confirmation is recorded on ${updated.contract_code}. The other party must still confirm.`,
      });
      await load();
    } catch (e: any) {
      setNotice({ kind: 'error', text: e?.message || 'Could not confirm the contract.' });
    } finally {
      setActionId(null);
    }
  };

  const openCancel = (contract: ContractRecord) => {
    setCancelTarget(contract);
    setCancelReason('');
    setCancelError(null);
  };

  const submitCancel = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cancelTarget) return;
    const reason = cancelReason.trim();
    if (!reason) {
      setCancelError('A cancellation reason is required.');
      return;
    }
    setCancelling(true);
    setCancelError(null);
    try {
      const updated =
        role === 'buyer'
          ? await cancelMyContract(cancelTarget.id, reason)
          : await cancelIncomingContract(cancelTarget.id, reason);
      setCancelTarget(null);
      setNotice({ kind: 'success', text: `${updated.contract_code} was cancelled and attributed to you.` });
      await load();
    } catch (err: any) {
      setCancelError(err?.message || 'Could not cancel the contract.');
    } finally {
      setCancelling(false);
    }
  };

  const download = async (contract: ContractRecord) => {
    try {
      await api.download(
        contractDocumentPath(role, contract.id),
        `${contract.contract_code}.pdf`,
        undefined,
        60000, // 60s for PDF generation
      );
    } catch (e: any) {
      setNotice({ kind: 'error', text: e?.message || 'Could not download the contract PDF.' });
    }
  };

  const copy = {
    eyebrow: role === 'buyer' ? 'Buyer workspace' : 'Farmer workspace',
    title: role === 'buyer' ? 'Contracts' : 'Contracts',
    subtitle:
      'A contract is generated from one accepted offer. Its crop, quantity, price and delivery terms are frozen at generation, and both parties must confirm independently.',
    offersPage: (role === 'buyer' ? 'buyer-offers' : 'farmer-listings') as PageId,
    offersLabel: role === 'buyer' ? 'Review offers' : 'Review incoming offers',
  };

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow={copy.eyebrow}
        title={copy.title}
        subtitle={copy.subtitle}
        actions={
          <>
            {onNavigate && (
              <Button
                variant="outline"
                onClick={() => onNavigate(copy.offersPage)}
                icon={<ClipboardList className="h-4 w-4" />}
              >
                {copy.offersLabel}
              </Button>
            )}
            <Button variant="outline" onClick={() => void load()} icon={<RefreshCw className="h-4 w-4" />}>
              Refresh
            </Button>
          </>
        }
      />

      {notice && (
        <Notice tone={notice.kind === 'success' ? 'success' : 'warning'} title={notice.kind === 'success' ? 'Contract updated' : 'Not updated'}>
          <span>{notice.text}</span>
        </Notice>
      )}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: 'In this view', value: counts.total, hint: statusFilter ? 'Matching filter' : 'Most recent' },
          { label: 'Needs your confirmation', value: counts.awaitingYou, hint: 'Your side only' },
          { label: 'Fully confirmed', value: counts.confirmed, hint: 'Both parties signed' },
          { label: 'Cancelled', value: counts.cancelled, hint: 'Reason recorded' },
        ].map((stat) => (
          <div key={stat.label} className="rounded-2xl border border-[#DFEBE3] bg-white p-4 shadow-soft">
            <p className="text-[10.5px] font-bold uppercase tracking-wide text-[#557866]">{stat.label}</p>
            <p className="mt-1 text-2xl font-black text-[#0B3A22]">{stat.value}</p>
            <p className="mt-0.5 text-[11px] text-[#6E907E]">{stat.hint}</p>
          </div>
        ))}
      </div>

      <Card>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-sm font-extrabold text-[#0B3D23]">Contract register</h2>
            <p className="mt-0.5 text-[11px] text-[#527663]">
              Showing the most recent page of contracts. Cancelled records stay visible with their attribution.
            </p>
          </div>
          <div className="w-full sm:w-56">
            <Field label="Filter by status">
              <Select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                options={[
                  { value: '', label: 'All statuses' },
                  { value: 'pending_confirmation', label: 'Pending confirmation' },
                  { value: 'partially_confirmed', label: 'Partially confirmed' },
                  { value: 'confirmed', label: 'Confirmed' },
                  { value: 'cancelled', label: 'Cancelled' },
                ]}
              />
            </Field>
          </div>
        </div>

        {error ? (
          <ErrorState title="Could not load contracts" message={error} onRetry={() => void load()} />
        ) : loading ? (
          <LoadingState />
        ) : contracts.length === 0 ? (
          <EmptyState
            title="No contracts here yet"
            message={
              role === 'buyer'
                ? 'Accept a farmer counteroffer, then use “Generate contract” on that accepted offer. Only accepted offers can become contracts.'
                : 'When a buyer’s offer on your listing is accepted, either party can generate the contract from the offers panel.'
            }
          />
        ) : (
          <div className="mt-4 space-y-3">
            {contracts.map((contract) => {
              const next = contractNextAction(contract, role);
              return (
                <div key={contract.id} className="rounded-2xl border border-[#DFEBE3] bg-[#FAFDFB] p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-[11px] font-bold text-[#527663]">
                          {contract.contract_code}
                        </span>
                        {statusChip(contract.status)}
                        {contract.status === 'confirmed' && (
                          <span className="inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-wide text-[#15803D]">
                            <ShieldCheck className="h-3 w-3" /> Signed
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-sm font-extrabold text-[#0B3D23]">
                        {contract.crop_name || contract.crop_id}
                        {contract.variety ? ` · ${contract.variety}` : ''}
                        {contract.grade ? ` · Grade ${contract.grade}` : ''}
                      </p>
                      <p className="mt-0.5 text-[11px] text-[#527663]">
                        Request <strong className="text-[#0D3B23]">{contract.request_code || contract.request_id}</strong>
                        {contract.offer_code ? ` · Offer ${contract.offer_code}` : ''}
                        {' · '}
                        {role === 'buyer' ? contract.farmer_name || 'Farmer' : contract.buyer_organization || 'Buyer'}
                      </p>
                      <p className="mt-1 text-[11px] text-[#527663]">
                        {kg(contract.quantity_kg, contract.unit)} ·{' '}
                        <strong className="text-[#0D3B23]">{money(contract.agreed_price_per_kg)}/{contract.unit || 'kg'}</strong>
                        {' · '}
                        <strong className="text-[#0D3B23]">{money(contract.gross_amount)}</strong> total
                      </p>
                      <p className="mt-1 text-[11px] text-[#527663]">
                        {contract.delivery_location ? `Deliver to ${contract.delivery_location}` : 'Delivery location not set'}
                        {contract.delivery_date ? ` · by ${contract.delivery_date}` : ''}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      {canConfirmContract(contract, role) && (
                        <Button
                          size="sm"
                          onClick={() => void runConfirm(contract)}
                          loading={actionId === contract.id}
                          icon={<Check className="h-3.5 w-3.5" />}
                        >
                          Confirm my side
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => setDetail(contract)}
                        icon={<FileText className="h-3.5 w-3.5" />}
                      >
                        Details
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => void download(contract)}
                        icon={<Download className="h-3.5 w-3.5" />}
                      >
                        PDF
                      </Button>
                      {canCancelContract(contract) && (
                        <Button size="sm" variant="ghost" onClick={() => openCancel(contract)}>
                          Cancel
                        </Button>
                      )}
                    </div>
                  </div>

                  <div className="mt-3 grid gap-2 sm:grid-cols-2">
                    {(['buyer', 'farmer'] as const).map((party) => {
                      const done = party === 'buyer' ? contract.buyer_confirmed : contract.farmer_confirmed;
                      const at = party === 'buyer' ? contract.buyer_confirmed_at : contract.farmer_confirmed_at;
                      const name =
                        party === 'buyer'
                          ? contract.buyer_organization || 'Buyer'
                          : contract.farmer_name || 'Farmer';
                      return (
                        <div
                          key={party}
                          className={`rounded-xl border p-2.5 text-[11px] ${
                            done
                              ? 'border-[#C2ECCF] bg-[#F0FBF4] text-[#0B4F2C]'
                              : 'border-[#E5E7EB] bg-white text-[#4B5563]'
                          }`}
                        >
                          <p className="font-extrabold">
                            {party === 'buyer' ? 'Buyer' : 'Farmer'} confirmation
                          </p>
                          <p className="mt-0.5">{name}</p>
                          <p className="mt-0.5">
                            {done ? (
                              <>
                                <Check className="mr-1 inline h-3 w-3" />
                                Confirmed {when(at)}
                              </>
                            ) : (
                              'Not confirmed yet'
                            )}
                          </p>
                        </div>
                      );
                    })}
                  </div>

                  <p className="mt-2 text-[11px] font-semibold text-[#0F6E38]">{next}</p>
                  {contract.cancellation_reason && (
                    <p className="mt-1 text-[11px] text-[#B45309]">
                      Cancelled by {contract.cancelled_by_role || 'a party'} — {contract.cancellation_reason}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </Card>

      <Notice tone="neutral">
        <span className="flex items-start gap-2">
          <ShieldCheck className="mt-px h-4 w-4 shrink-0 text-[#4F8B68]" />
          <span>
            Generation freezes the accepted offer. Later listing, profile or price edits do not change this record, and
            neither party can confirm on behalf of the other. Amendments are not available in this phase; cancel and
            record the reason instead.
          </span>
        </span>
      </Notice>

      {/* Frozen snapshot detail */}
      <Modal
        isOpen={detail != null}
        onClose={() => setDetail(null)}
        title="Contract snapshot"
        subtitle="Every field below was frozen when the accepted offer was converted."
      >
        {detail && (
          <div className="space-y-3 text-xs text-[#3D5B4B]">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-[11px] font-bold text-[#527663]">{detail.contract_code}</span>
              {statusChip(detail.status)}
            </div>
            <dl className="grid gap-2 sm:grid-cols-2">
              {[
                ['Crop', `${detail.crop_name || detail.crop_id}${detail.variety ? ` · ${detail.variety}` : ''}`],
                ['Grade', detail.grade || '—'],
                [
                  'Freshness',
                  `${detail.freshness_label || '—'}${
                    detail.freshness_score != null ? ` (${detail.freshness_score}/100)` : ''
                  }`,
                ],
                ['Quantity', kg(detail.quantity_kg, detail.unit)],
                ['Agreed price', `${money(detail.agreed_price_per_kg)} / ${detail.unit || 'kg'}`],
                ['Total value', money(detail.gross_amount)],
                ['Delivery location', detail.delivery_location || '—'],
                ['Delivery window', detail.delivery_window || '—'],
                ['Delivery date', detail.delivery_date || '—'],
                ['Procurement request', detail.request_code || String(detail.request_id ?? '—')],
                ['Accepted offer', detail.offer_code || String(detail.offer_id ?? '—')],
                ['Buyer', detail.buyer_organization || `#${detail.buyer_id}`],
                ['Farmer', detail.farmer_name || `#${detail.farmer_id}`],
                ['Generated', when(detail.created_at)],
                ['Buyer confirmed', when(detail.buyer_confirmed_at)],
                ['Farmer confirmed', when(detail.farmer_confirmed_at)],
              ].map(([label, value]) => (
                <div key={label} className="rounded-xl border border-[#DDE8E1] bg-[#F7FAF8] p-2.5">
                  <dt className="text-[10px] font-bold uppercase tracking-wide text-[#6E907E]">{label}</dt>
                  <dd className="mt-0.5 font-semibold text-[#0D3B23]">{value}</dd>
                </div>
              ))}
            </dl>
            <div className="rounded-xl border border-[#DDE8E1] bg-[#F7FAF8] p-3">
              <p className="text-[10px] font-bold uppercase tracking-wide text-[#6E907E]">
                Additional agreed terms
              </p>
              <p className="mt-1 whitespace-pre-line">{detail.terms || 'None recorded.'}</p>
            </div>
            {detail.notes && (
              <div className="rounded-xl border border-[#DDE8E1] bg-[#F7FAF8] p-3">
                <p className="text-[10px] font-bold uppercase tracking-wide text-[#6E907E]">Generation note</p>
                <p className="mt-1 whitespace-pre-line">{detail.notes}</p>
              </div>
            )}
            {detail.status === 'cancelled' && (
              <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-3 text-[#78350F]">
                <p className="font-extrabold">Cancelled</p>
                <p className="mt-0.5">
                  By {detail.cancelled_by_role || 'a party'} on {when(detail.cancelled_at)}.
                </p>
                <p className="mt-0.5">Reason: {detail.cancellation_reason || '—'}</p>
              </div>
            )}
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="outline" onClick={() => void download(detail)} icon={<Download className="h-3.5 w-3.5" />}>
                Download PDF
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setDetail(null)}>
                Close
              </Button>
            </div>
          </div>
        )}
      </Modal>

      {/* Cancel with mandatory reason */}
      <Modal
        isOpen={cancelTarget != null}
        onClose={() => setCancelTarget(null)}
        title="Cancel contract"
        subtitle="Cancellation is attributed to you and kept in the audit trail. Confirmation stops immediately."
      >
        <form onSubmit={submitCancel} className="space-y-4">
          <p className="text-xs text-[#3D5B4B]">
            Cancel {cancelTarget ? `${cancelTarget.contract_code} for ${kg(cancelTarget.quantity_kg, cancelTarget.unit)}` : ''}?
          </p>
          <Field label="Reason" required hint="Buyer and farmer both see this reason.">
            <Textarea
              rows={3}
              value={cancelReason}
              onChange={(e) => setCancelReason(e.target.value)}
              placeholder="e.g. Delivery date can no longer be met."
            />
          </Field>
          {cancelError && (
            <p className="text-[11px] font-semibold text-[#B91C1C]" role="alert">
              {cancelError}
            </p>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <Button type="submit" variant="danger" loading={cancelling} icon={<X className="h-3.5 w-3.5" />}>
              Cancel contract
            </Button>
            <Button type="button" variant="outline" onClick={() => setCancelTarget(null)}>
              Keep contract
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

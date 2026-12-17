import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Truck, Download, RefreshCw } from 'lucide-react';
import { DeliveryRecord, PageId } from '../data/types';
import { api } from '../lib/apiClient';
import {
  DeliveryRole,
  DELIVERY_STATUS_LABELS,
  canAcknowledge,
  canCancelDelivery,
  canDispatch,
  canMarkReady,
  canScheduleDelivery,
  canTransit,
  deliveryNextAction,
  deliveryStatusLabel,
  deliveryStatusTone,
} from '../lib/deliveries';
import {
  acknowledgeDelivery,
  cancelMyDelivery,
  dispatchMyDelivery,
  deliveryReceiptPath,
  getIncomingDeliveries,
  getMyDeliveries,
  getMyDelivery,
  getIncomingDelivery,
  readyMyDelivery,
  scheduleMyDelivery,
  transitMyDelivery,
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
  Textarea,
} from '../components/ui';
import { Modal } from '../components/common/Modal';

interface DeliveryWorkspaceProps {
  role: DeliveryRole;
  onNavigate?: (page: PageId) => void;
}

const STATUS_CLASSES: Record<string, string> = {
  success: 'bg-[#DCFCE7] text-[#15803D] border-[#C2ECCF]',
  warning: 'bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]',
  info: 'bg-[#E0F2FE] text-[#075985] border-[#BAE6FD]',
  danger: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
  neutral: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]',
};

const money = (value: number | null) =>
  value == null ? '—' : `₹${Number(value).toLocaleString('en-IN')}`;
const kg = (value: number | null, unit?: string | null) =>
  value == null ? '—' : `${Number(value).toLocaleString('en-IN')} ${unit || 'kg'}`;
const when = (value: string | null) => {
  if (!value) return '—';
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
};

const statusChip = (status: string) => {
  const tone = deliveryStatusTone(status);
  return (
    <span
      className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${
        STATUS_CLASSES[tone] ?? STATUS_CLASSES.neutral
      }`}
    >
      {deliveryStatusLabel(status)}
    </span>
  );
};

export const DeliveryWorkspacePage: React.FC<DeliveryWorkspaceProps> = ({ role, onNavigate }) => {
  const [deliveries, setDeliveries] = useState<DeliveryRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ kind: 'success' | 'error'; text: string } | null>(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [actionId, setActionId] = useState<number | null>(null);
  const [detail, setDetail] = useState<DeliveryRecord | null>(null);
  const [cancelTarget, setCancelTarget] = useState<DeliveryRecord | null>(null);
  const [cancelReason, setCancelReason] = useState('');
  const [cancelError, setCancelError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [ackTarget, setAckTarget] = useState<DeliveryRecord | null>(null);
  const [receivedKg, setReceivedKg] = useState('');
  const [rejectedKg, setRejectedKg] = useState('0');
  const [buyerNotes, setBuyerNotes] = useState('');
  const [acking, setAcking] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res =
        role === 'buyer'
          ? await getIncomingDeliveries(statusFilter || undefined)
          : await getMyDeliveries(statusFilter || undefined);
      setDeliveries(res.items ?? []);
    } catch (e: any) {
      setError(e?.message || 'Could not load deliveries.');
    } finally {
      setLoading(false);
    }
  }, [role, statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const runFarmerAction = async (delivery: DeliveryRecord, action: () => Promise<DeliveryRecord>, successText: string) => {
    setActionId(delivery.id);
    setNotice(null);
    try {
      await action();
      setNotice({ kind: 'success', text: successText });
      await load();
    } catch (e: any) {
      setNotice({ kind: 'error', text: e?.message || 'Could not update the delivery.' });
    } finally {
      setActionId(null);
    }
  };

  const downloadReceipt = async (delivery: DeliveryRecord) => {
    try {
      await api.download(
        deliveryReceiptPath(role, delivery.id),
        `delivery_receipt_${delivery.delivery_code || delivery.id}.pdf`,
        undefined,
        60000, // 60s for PDF generation
      );
    } catch (e: any) {
      setNotice({ kind: 'error', text: e?.message || 'Could not download the receipt.' });
    }
  };

  const openDetail = async (delivery: DeliveryRecord) => {
    try {
      const full = role === 'buyer' ? await getIncomingDelivery(delivery.id) : await getMyDelivery(delivery.id);
      setDetail(full);
    } catch (e: any) {
      setNotice({ kind: 'error', text: e?.message || 'Could not load delivery details.' });
    }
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
      await cancelMyDelivery(cancelTarget.id, reason);
      setCancelTarget(null);
      setNotice({ kind: 'success', text: `${cancelTarget.delivery_code || cancelTarget.id} was cancelled.` });
      await load();
    } catch (err: any) {
      setCancelError(err?.message || 'Could not cancel the delivery.');
    } finally {
      setCancelling(false);
    }
  };

  const submitAcknowledge = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ackTarget) return;
    setAcking(true);
    setNotice(null);
    try {
      await acknowledgeDelivery(ackTarget.id, {
        received_kg: Number(receivedKg),
        rejected_kg: Number(rejectedKg || 0),
        buyer_notes: buyerNotes.trim() || undefined,
      });
      setAckTarget(null);
      setNotice({ kind: 'success', text: 'Receipt acknowledged.' });
      await load();
    } catch (err: any) {
      setNotice({ kind: 'error', text: err?.message || 'Could not acknowledge the delivery.' });
    } finally {
      setAcking(false);
    }
  };

  const openAck = (delivery: DeliveryRecord) => {
    setAckTarget(delivery);
    setReceivedKg(String(delivery.quantity_kg ?? ''));
    setRejectedKg('0');
    setBuyerNotes('');
  };

  const counts = useMemo(
    () => ({
      total: deliveries.length,
      inTransit: deliveries.filter((d) => d.status === 'in_transit').length,
      delivered: deliveries.filter((d) => d.status === 'delivered').length,
    }),
    [deliveries],
  );

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={role === 'buyer' ? 'Buyer workspace' : 'Farmer workspace'}
        title="Deliveries"
        subtitle="Deliveries are created from confirmed contracts. Track dispatch, transit and receipt here."
        icon={<Truck className="h-6 w-6" />}
        actions={
          <Button variant="outline" size="sm" icon={<RefreshCw className="h-4 w-4" />} onClick={() => void load()}>
            Refresh
          </Button>
        }
      />

      {notice && (
        <Notice tone={notice.kind === 'success' ? 'success' : 'warning'}>{notice.text}</Notice>
      )}

      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <Card>
          <p className="text-xs font-semibold text-[#4F7360]">Total</p>
          <p className="mt-1 text-2xl font-bold text-[#0B3D23]">{counts.total}</p>
        </Card>
        <Card>
          <p className="text-xs font-semibold text-[#4F7360]">In transit</p>
          <p className="mt-1 text-2xl font-bold text-[#0B3D23]">{counts.inTransit}</p>
        </Card>
        <Card>
          <p className="text-xs font-semibold text-[#4F7360]">Delivered</p>
          <p className="mt-1 text-2xl font-bold text-[#0B3D23]">{counts.delivered}</p>
        </Card>
      </div>

      <Card>
        <div className="mb-3 flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
          <select
            className="rounded-lg border border-[#CFE0D5] px-3 py-2 text-sm"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            {Object.keys(DELIVERY_STATUS_LABELS).map((s) => (
              <option key={s} value={s}>
                {deliveryStatusLabel(s)}
              </option>
            ))}
          </select>
        </div>

        {loading ? (
          <LoadingState />
        ) : error ? (
          <ErrorState message={error} onRetry={() => void load()} />
        ) : deliveries.length === 0 ? (
          <EmptyState title="No deliveries yet" message="Create a delivery from a confirmed contract to get started." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs font-semibold text-[#4F7360]">
                  <th className="py-2">Code</th>
                  <th className="py-2">Crop</th>
                  <th className="py-2">Qty</th>
                  <th className="py-2">Status</th>
                  <th className="py-2">Expected arrival</th>
                  <th className="py-2">Actions</th>
                </tr>
              </thead>
              <tbody>
                {deliveries.map((d) => (
                  <tr key={d.id} className="border-t border-[#E5EFE8]">
                    <td className="py-2 font-mono text-xs">{d.delivery_code || d.id}</td>
                    <td className="py-2">{d.crop_name || d.crop_id}</td>
                    <td className="py-2">{kg(d.quantity_kg, d.unit)}</td>
                    <td className="py-2">{statusChip(d.status)}</td>
                    <td className="py-2">{when(d.expected_arrival_date)}</td>
                    <td className="py-2">
                      <div className="flex flex-wrap gap-1">
                        <Button size="sm" variant="outline" onClick={() => void openDetail(d)}>
                          View
                        </Button>
                        {role === 'farmer' && canScheduleDelivery(d, role) && (
                          <Button
                            size="sm"
                            variant="outline"
                            loading={actionId === d.id}
                            onClick={() =>
                              void runFarmerAction(d, () => scheduleMyDelivery(d.id, {}), 'Delivery scheduled.')
                            }
                          >
                            Schedule
                          </Button>
                        )}
                        {role === 'farmer' && canMarkReady(d, role) && (
                          <Button
                            size="sm"
                            variant="outline"
                            loading={actionId === d.id}
                            onClick={() => void runFarmerAction(d, () => readyMyDelivery(d.id), 'Marked ready for dispatch.')}
                          >
                            Ready
                          </Button>
                        )}
                        {role === 'farmer' && canDispatch(d, role) && (
                          <Button
                            size="sm"
                            variant="outline"
                            loading={actionId === d.id}
                            onClick={() =>
                              void runFarmerAction(
                                d,
                                () => dispatchMyDelivery(d.id, { vehicle_number: d.vehicle_number || undefined }),
                                'Dispatch recorded.',
                              )
                            }
                          >
                            Dispatch
                          </Button>
                        )}
                        {role === 'farmer' && canTransit(d, role) && (
                          <Button
                            size="sm"
                            variant="outline"
                            loading={actionId === d.id}
                            onClick={() => void runFarmerAction(d, () => transitMyDelivery(d.id), 'Marked in transit.')}
                          >
                            Transit
                          </Button>
                        )}
                        {role === 'farmer' && canCancelDelivery(d, role) && (
                          <Button size="sm" variant="danger" onClick={() => { setCancelTarget(d); setCancelReason(''); setCancelError(null); }}>
                            Cancel
                          </Button>
                        )}
                        {role === 'buyer' && canAcknowledge(d, role) && (
                          <Button size="sm" variant="primary" onClick={() => openAck(d)}>
                            Acknowledge
                          </Button>
                        )}
                        <Button size="sm" variant="ghost" icon={<Download className="h-3.5 w-3.5" />} onClick={() => void downloadReceipt(d)} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal isOpen={!!detail} onClose={() => setDetail(null)} title="Delivery details">
        {detail && (
          <div className="space-y-2 text-sm">
            <p><strong>Code:</strong> {detail.delivery_code}</p>
            <p><strong>Status:</strong> {deliveryStatusLabel(detail.status)}</p>
            <p><strong>Contract:</strong> {detail.contract_code}</p>
            <p><strong>Crop:</strong> {detail.crop_name} {detail.variety}</p>
            <p><strong>Quantity:</strong> {kg(detail.quantity_kg, detail.unit)}</p>
            <p><strong>Agreed price:</strong> {money(detail.agreed_price_per_kg)}</p>
            <p><strong>Location:</strong> {detail.delivery_location}</p>
            <p><strong>Scheduled:</strong> {when(detail.scheduled_date)}</p>
            <p><strong>Expected arrival:</strong> {when(detail.expected_arrival_date)}</p>
            <p><strong>Dispatched:</strong> {when(detail.dispatched_at)}</p>
            <p><strong>Received:</strong> {kg(detail.net_received_kg, detail.unit)}</p>
            <p><strong>Buyer notes:</strong> {detail.buyer_notes || '—'}</p>
            <p><strong>Farmer notes:</strong> {detail.farmer_notes || '—'}</p>
            <p className="text-xs text-[#4F7360]">{deliveryNextAction(detail, role)}</p>
          </div>
        )}
      </Modal>

      <Modal isOpen={!!cancelTarget} onClose={() => setCancelTarget(null)} title="Cancel delivery">
        <form onSubmit={submitCancel} className="space-y-3">
          <Field label="Reason" required>
            <Textarea value={cancelReason} onChange={(e) => setCancelReason(e.target.value)} rows={3} />
          </Field>
          {cancelError && <p className="text-xs text-[#B91C1C]">{cancelError}</p>}
          <div className="flex justify-end gap-2">
            <Button variant="outline" type="button" onClick={() => setCancelTarget(null)}>Close</Button>
            <Button variant="danger" type="submit" loading={cancelling}>Cancel delivery</Button>
          </div>
        </form>
      </Modal>

      <Modal isOpen={!!ackTarget} onClose={() => setAckTarget(null)} title="Acknowledge receipt">
        <form onSubmit={submitAcknowledge} className="space-y-3">
          <Field label="Received (kg)" required>
            <input
              type="number"
              className="w-full rounded-lg border border-[#CFE0D5] px-3 py-2 text-sm"
              value={receivedKg}
              onChange={(e) => setReceivedKg(e.target.value)}
            />
          </Field>
          <Field label="Rejected (kg)">
            <input
              type="number"
              className="w-full rounded-lg border border-[#CFE0D5] px-3 py-2 text-sm"
              value={rejectedKg}
              onChange={(e) => setRejectedKg(e.target.value)}
            />
          </Field>
          <Field label="Buyer notes">
            <Textarea value={buyerNotes} onChange={(e) => setBuyerNotes(e.target.value)} rows={3} />
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="outline" type="button" onClick={() => setAckTarget(null)}>Close</Button>
            <Button variant="primary" type="submit" loading={acking}>Acknowledge</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

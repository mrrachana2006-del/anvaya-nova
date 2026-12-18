/**
 * SEC-02 settlement bookkeeping workspace.
 *
 * Buyers record payment details; farmers acknowledge receipt. The server is the
 * authority for both actions and for every financial value shown here.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, CreditCard, FileText, RefreshCw, Wallet } from 'lucide-react';

import { PageId } from '../data/types';
import { useAuth } from '../lib/auth';
import { ApiError } from '../lib/apiClient';
import { Button, ErrorState, LoadingState, Notice, PageHeader, SectionCard, Select, StatusBadge } from '../components/ui';
import {
  settlementApi,
  SettlementRecord,
  PaymentStatus,
} from '../services/settlementApi';

interface Props {
  onNavigate?: (page: PageId) => void;
}

const PAYMENT_OPTIONS: Array<{ value: PaymentStatus; label: string }> = [
  { value: 'pending', label: 'Pending' },
  { value: 'processing', label: 'Processing' },
  { value: 'paid', label: 'Paid' },
  { value: 'failed', label: 'Failed' },
];

const money = (value: number) =>
  new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 }).format(value || 0);

const displayDate = (value?: string | null) => {
  if (!value) return '—';
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleDateString('en-IN');
};

const errorMessage = (error: unknown, fallback: string) => {
  if (error instanceof ApiError) {
    const details = error.details as { message?: string } | undefined;
    return details?.message || fallback;
  }
  return error instanceof Error ? error.message : fallback;
};

const paymentStatusTone = (status: string): 'success' | 'warning' | 'info' | 'danger' | 'neutral' => {
  const toneMap: Record<string, 'success' | 'warning' | 'info' | 'danger' | 'neutral'> = {
    pending: 'warning',
    processing: 'info',
    paid: 'success',
    failed: 'danger',
  };
  return toneMap[status] ?? 'neutral';
};

export const SettlementWorkspacePage: React.FC<Props> = () => {
  const { user } = useAuth();
  const role = user?.role;

  const [items, setItems] = useState<SettlementRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyCode, setBusyCode] = useState<string | null>(null);
  const [editingCode, setEditingCode] = useState<string | null>(null);
  const [form, setForm] = useState<{ status: PaymentStatus; reference: string; date: string }>({
    status: 'pending', reference: '', date: new Date().toISOString().slice(0, 10),
  });

  const load = useCallback(async () => {
    if (role !== 'farmer' && role !== 'buyer') {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const response = role === 'buyer'
        ? await settlementApi.listIncoming()
        : await settlementApi.listMine();
      setItems(response.items ?? []);
    } catch (e) {
      setError(errorMessage(e, 'Could not load settlements.'));
    } finally {
      setLoading(false);
    }
  }, [role]);

  useEffect(() => { void load(); }, [load]);

  const openPaymentForm = (item: SettlementRecord) => {
    setForm({
      status: (PAYMENT_OPTIONS.some((o) => o.value === item.payment_status)
        ? item.payment_status : 'pending') as PaymentStatus,
      reference: item.payment_reference ?? '',
      date: item.payment_date ? item.payment_date.slice(0, 10) : new Date().toISOString().slice(0, 10),
    });
    setError(null);
    setEditingCode(item.settlement_code);
  };

  const savePayment = async (item: SettlementRecord) => {
    setBusyCode(item.settlement_code);
    setError(null);
    try {
      await settlementApi.recordPayment(item.settlement_code, {
        payment_status: form.status,
        payment_reference: form.reference.trim() || null,
        payment_date: form.date || null,
      });
      setEditingCode(null);
      await load();
    } catch (e) {
      setError(errorMessage(e, 'Could not record payment details.'));
    } finally {
      setBusyCode(null);
    }
  };

  const acknowledge = async (item: SettlementRecord) => {
    setBusyCode(item.settlement_code);
    setError(null);
    try {
      await settlementApi.acknowledgeReceipt(item.settlement_code);
      await load();
    } catch (e) {
      setError(errorMessage(e, 'Could not acknowledge receipt.'));
    } finally {
      setBusyCode(null);
    }
  };

  const download = async (item: SettlementRecord) => {
    if (role !== 'farmer' && role !== 'buyer') return;
    setBusyCode(item.settlement_code);
    setError(null);
    try {
      await settlementApi.downloadSlip(item.settlement_code, role);
    } catch (e) {
      setError(errorMessage(e, 'Could not download the settlement slip.'));
    } finally {
      setBusyCode(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={role === 'buyer' ? 'Buyer workspace' : 'Farmer workspace'}
        title="Settlements"
        subtitle="Payment bookkeeping is recorded by the buyer and acknowledged by the farmer. No money is moved by this application."
        icon={<Wallet className="h-6 w-6" aria-hidden />}
        actions={<Button variant="outline" icon={<RefreshCw className="h-3.5 w-3.5" />} onClick={() => void load()}>Refresh</Button>}
      />

      {role !== 'farmer' && role !== 'buyer' && (
        <Notice tone="warning" title="Not available for this account">
          Settlement payment bookkeeping is available to farmer and buyer accounts.
        </Notice>
      )}

      {error && <ErrorState title="Settlement update failed" message={error} onRetry={() => void load()} />}

      {loading ? (
        <SectionCard title="Loading settlements" subtitle="Reading server-side settlement records">
          <LoadingState />
        </SectionCard>
      ) : (
        <SectionCard
          title={role === 'buyer' ? 'Incoming settlements' : 'My settlements'}
          subtitle="Statuses and amounts come from stored settlement records."
          icon={<CreditCard className="h-5 w-5" aria-hidden />}
        >
          {items.length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-500">No settlements found.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-500 font-bold">
                  <tr>
                    <th className="py-2.5 px-3">Settlement</th>
                    <th className="py-2.5 px-3">Net payable</th>
                    <th className="py-2.5 px-3">Payment</th>
                    <th className="py-2.5 px-3">Receipt acknowledgement</th>
                    <th className="py-2.5 px-3">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {items.map((item) => (
                    <React.Fragment key={item.id}>
                      <tr>
                        <td className="py-2.5 px-3">
                          <div className="font-bold text-slate-900">{item.crop_name || 'Produce'} · {money(item.net_payable)}</div>
                          <div className="text-[10px] text-slate-500 font-mono">{item.settlement_code} · {item.delivery_code || '—'}</div>
                        </td>
                        <td className="py-2.5 px-3">{money(item.net_payable)}</td>
                        <td className="py-2.5 px-3">
                          <div className={`font-bold ${item.payment_status === 'paid' ? 'text-emerald-700' : 'text-amber-700'}`}>
                            <StatusBadge tone={paymentStatusTone(item.payment_status)} size="sm">{item.payment_status.toUpperCase()}</StatusBadge>
                          </div>
                          <div className="text-[10px] text-slate-500">
                            {item.payment_reference || 'No reference'} · {displayDate(item.payment_date)}
                          </div>
                        </td>
                        <td className="py-2.5 px-3">
                          {item.payment_verified ? (
                            <span className="inline-flex items-center gap-1 font-bold text-emerald-700">
                              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden /> Acknowledged {displayDate(item.verified_at)}
                            </span>
                          ) : (
                            <span className="text-amber-700">Not acknowledged</span>
                          )}
                        </td>
                        <td className="py-2.5 px-3">
                          <div className="flex flex-wrap gap-2">
                            {role === 'buyer' && (
                              <Button size="sm" variant="outline" onClick={() => openPaymentForm(item)}>Record payment</Button>
                            )}
                            {role === 'farmer' && (
                              <Button
                                size="sm"
                                disabled={item.payment_status !== 'paid' || item.payment_verified || busyCode === item.settlement_code}
                                onClick={() => void acknowledge(item)}
                              >
                                {item.payment_verified ? 'Acknowledged' : 'Acknowledge receipt'}
                              </Button>
                            )}
                            <Button size="sm" variant="ghost" icon={<FileText className="h-3.5 w-3.5" />} onClick={() => void download(item)}>
                              Slip PDF
                            </Button>
                          </div>
                        </td>
                      </tr>
                      {editingCode === item.settlement_code && role === 'buyer' && (
                        <tr>
                          <td colSpan={5} className="bg-slate-50 px-3 py-3">
                            <div className="flex flex-wrap items-end gap-3">
                              <div className="min-w-[140px]">
                                <label className="mb-1 block text-[10px] font-bold text-slate-500">Payment status</label>
                                <Select
                                  aria-label="Payment status"
                                  options={PAYMENT_OPTIONS}
                                  value={form.status}
                                  onChange={(e) => setForm((f) => ({ ...f, status: e.target.value as PaymentStatus }))}
                                />
                              </div>
                              <div className="min-w-[200px] flex-1">
                                <label className="mb-1 block text-[10px] font-bold text-slate-500">Reference / transaction ID</label>
                                <input
                                  aria-label="Payment reference"
                                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
                                  value={form.reference}
                                  maxLength={96}
                                  onChange={(e) => setForm((f) => ({ ...f, reference: e.target.value }))}
                                />
                              </div>
                              <div className="min-w-[150px]">
                                <label className="mb-1 block text-[10px] font-bold text-slate-500">Payment date</label>
                                <input
                                  type="date"
                                  aria-label="Payment date"
                                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
                                  value={form.date}
                                  onChange={(e) => setForm((f) => ({ ...f, date: e.target.value }))}
                                />
                              </div>
                              <Button size="sm" loading={busyCode === item.settlement_code} onClick={() => void savePayment(item)}>Save</Button>
                              <Button size="sm" variant="ghost" onClick={() => setEditingCode(null)}>Cancel</Button>
                            </div>
                            <p className="mt-2 text-[10px] text-slate-500">
                              Marking a payment as paid requires a reference and a date. The farmer acknowledges receipt separately.
                            </p>
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </SectionCard>
      )}
    </div>
  );
};
import React, { useEffect, useState } from 'react';
import { PageId } from '../data/types';
import { api } from '../lib/apiClient';
import {
  CheckCircle2,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { Modal } from '../components/common/Modal';
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  Notice,
  PageHeader,
  SectionCard,
  Select,
  StatusBadge,
} from '../components/ui';

interface Props { onNavigate?: (page: PageId) => void; }

const BUYER_PAGE_SIZE = 20;

function buyerStatusTone(status: string): 'success' | 'warning' | 'danger' | 'info' | 'neutral' {
  if (status === 'approved') return 'success';
  if (status === 'rejected') return 'danger';
  return 'warning';
}

export const AdminBuyersPage: React.FC<Props> = () => {
  const [buyers, setBuyers] = useState<any[]>([]);
  const [filter, setFilter] = useState<string>('');
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<{ id: number; action: 'approve' | 'reject' } | null>(null);
  const [reason, setReason] = useState('');

  const load = async () => {
    setLoading(true); setError(null);
    try {
      const params: Record<string, string | number> = {
        page,
        page_size: BUYER_PAGE_SIZE,
      };
      if (filter) params.status = filter;
      const res = await api.get<{ total: number; buyers: any[] }>('/admin/buyers', params);
      const nextTotal = res.total || 0;
      setBuyers(res.buyers || []);
      setTotal(nextTotal);

      // An action can empty the last page (for example, approving the only
      // pending buyer on page 2). Move back to the last valid page instead of
      // leaving the user on an empty page. The page change re-runs this effect.
      const lastPage = Math.max(1, Math.ceil(nextTotal / BUYER_PAGE_SIZE));
      if (page > lastPage) {
        setPage(lastPage);
      }
    } catch (e: any) {
      setError(e?.message || 'Failed to load buyers.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { void load(); }, [filter, page]);

  const lastPage = Math.max(1, Math.ceil(total / BUYER_PAGE_SIZE));
  const visiblePage = Math.min(page, lastPage);

  const doApprove = async (id: number) => {
    try {
      await api.post(`/admin/buyers/${id}/approve`, {});
      setConfirm(null);
      await load();
    } catch (e: any) { setError(e?.message || 'Approve failed.'); }
  };

  const doReject = async (id: number) => {
    try {
      await api.post(`/admin/buyers/${id}/reject`, { reason: reason || null });
      setConfirm(null); setReason('');
      await load();
    } catch (e: any) { setError(e?.message || 'Reject failed.'); }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Buyer approvals"
        subtitle="Review organization registrations before procurement is enabled."
        eyebrow="Administration"
        icon={<ShieldCheck className="h-6 w-6" />}
        actions={
          <Select
            value={filter}
            onChange={(e) => { setFilter(e.target.value); setPage(1); }}
            options={[
              { value: '', label: 'All' },
              { value: 'pending', label: 'Pending' },
              { value: 'approved', label: 'Approved' },
              { value: 'rejected', label: 'Rejected' },
            ]}
          />
        }
      />

      {error ? (
        <ErrorState title="Could not load buyers" message={error} onRetry={load} />
      ) : loading ? (
        <LoadingState label="Loading buyers…" />
      ) : buyers.length === 0 ? (
        <EmptyState title="No buyers found" message="No buyers match the current filter." />
      ) : (
        <SectionCard title="Buyers" subtitle={`${total} total · Page ${visiblePage} of ${lastPage}`}>
          {buyers.length === 0 ? (
            <div className="p-8 text-center text-xs text-slate-500">No buyers found.</div>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 font-bold">
                <tr>
                  <th className="py-2.5 px-3">Organization</th>
                  <th className="py-2.5 px-3">Contact</th>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {buyers.map((b) => (
                  <tr key={b.id}>
                    <td className="py-2.5 px-3">
                      <div className="font-bold text-slate-900">{b.organization_name}</div>
                      <div className="text-[10px] text-slate-500">{b.buyer_code} • {b.organization_type || '—'} • GSTIN {b.gstin || '—'}</div>
                    </td>
                    <td className="py-2.5 px-3">
                      <div>{b.contact_person || b.user_full_name}</div>
                      <div className="text-[10px] text-slate-500">{b.contact_email || b.user_email}</div>
                    </td>
                    <td className="py-2.5 px-3">
                      <StatusBadge tone={buyerStatusTone(b.is_approved ? 'approved' : b.rejection_reason ? 'rejected' : 'pending')} size="sm">
                        {b.is_approved ? 'Approved' : b.rejection_reason ? 'Rejected' : 'Pending'}
                      </StatusBadge>
                      {b.rejection_reason && <div className="mt-1 text-[10px] text-rose-700">Reason: {b.rejection_reason}</div>}
                    </td>
                    <td className="py-2.5 px-3 flex gap-2">
                      {!b.is_approved && (
                        <Button size="sm" onClick={() => setConfirm({ id: b.id, action: 'approve' })} icon={<CheckCircle2 className="w-3.5 h-3.5" />}>
                          Approve
                        </Button>
                      )}
                      {!b.rejection_reason && (
                        <Button size="sm" variant="danger" onClick={() => setConfirm({ id: b.id, action: 'reject' })} icon={<XCircle className="w-3.5 h-3.5" />}>
                          Reject
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="flex items-center justify-between px-3 py-2 border-t border-slate-100 text-[11px] text-slate-500">
            <span>
              {total === 0
                ? 'No buyers'
                : `Showing ${(visiblePage - 1) * BUYER_PAGE_SIZE + 1}–${Math.min(visiblePage * BUYER_PAGE_SIZE, total)} of ${total}`}
            </span>
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() => setPage((p) => Math.max(1, Math.min(p, lastPage) - 1))}
                disabled={visiblePage <= 1 || loading}
              >
                Previous
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => setPage((p) => Math.min(lastPage, p + 1))}
                disabled={visiblePage >= lastPage || loading}
              >
                Next
              </Button>
            </div>
          </div>
        </SectionCard>
      )}

      {confirm && (
        <Modal
          isOpen
          onClose={() => { setConfirm(null); setReason(''); }}
          title={confirm.action === 'approve' ? 'Approve this buyer?' : 'Reject this buyer?'}
          maxWidth="max-w-md"
        >
          {confirm.action === 'reject' && (
            <textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Reason (optional)" className="w-full rounded-lg border border-slate-200 p-2 text-xs" rows={3} />
          )}
          <div className="flex gap-2 justify-end mt-4">
            <Button variant="outline" size="sm" onClick={() => { setConfirm(null); setReason(''); }}>
              Cancel
            </Button>
            <Button
              size="sm"
              variant={confirm.action === 'approve' ? 'primary' : 'danger'}
              onClick={() => confirm.action === 'approve' ? doApprove(confirm.id) : doReject(confirm.id)}
            >
              Confirm
            </Button>
          </div>
        </Modal>
      )}
    </div>
  );
};
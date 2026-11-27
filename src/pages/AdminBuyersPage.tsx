import React, { useEffect, useState } from 'react';
import { PageId } from '../data/types';
import { api } from '../lib/apiClient';

interface Props { onNavigate?: (page: PageId) => void; }

export const AdminBuyersPage: React.FC<Props> = () => {
  const [buyers, setBuyers] = useState<any[]>([]);
  const [filter, setFilter] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<{ id: number; action: 'approve' | 'reject' } | null>(null);
  const [reason, setReason] = useState('');

  const load = async () => {
    setLoading(true); setError(null);
    try {
      const res = await api.get<{ total: number; buyers: any[] }>('/admin/buyers', filter ? { status: filter } : undefined);
      setBuyers(res.buyers || []);
    } catch (e: any) {
      setError(e?.message || 'Failed to load buyers.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { void load(); }, [filter]);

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
      <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft flex items-center justify-between">
        <div>
          <h1 className="text-xl font-extrabold text-[#0B3D23]">Buyer approvals</h1>
          <p className="text-xs text-[#527663] mt-0.5">Review organization registrations before procurement is enabled.</p>
        </div>
        <select value={filter} onChange={(e) => setFilter(e.target.value)} className="rounded-lg border border-[#DCEBE0] px-2 py-1.5 text-xs">
          <option value="">All</option>
          <option value="pending">Pending</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
        </select>
      </div>

      {error && <div className="p-3 rounded-xl bg-[#FEF2F2] border border-[#FECACA] text-[#991B1B] text-xs">{error}</div>}

      {loading ? (
        <div className="text-xs text-[#527663]">Loading…</div>
      ) : buyers.length === 0 ? (
        <div className="bg-white p-8 rounded-2xl border border-[#DFEBE3] text-center text-xs text-[#527663]">No buyers found.</div>
      ) : (
        <div className="bg-white rounded-2xl border border-[#DFEBE3] shadow-soft overflow-hidden">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#F3F8F5] text-[#476B58] font-bold">
              <tr>
                <th className="py-2.5 px-3">Organization</th>
                <th className="py-2.5 px-3">Contact</th>
                <th className="py-2.5 px-3">Status</th>
                <th className="py-2.5 px-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EAF2EC]">
              {buyers.map((b) => (
                <tr key={b.id}>
                  <td className="py-2.5 px-3">
                    <div className="font-bold text-[#0B3A22]">{b.organization_name}</div>
                    <div className="text-[10px] text-[#6E907E]">{b.buyer_code} • {b.organization_type || '—'} • GSTIN {b.gstin || '—'}</div>
                  </td>
                  <td className="py-2.5 px-3">
                    <div>{b.contact_person || b.user_full_name}</div>
                    <div className="text-[10px] text-[#6E907E]">{b.contact_email || b.user_email}</div>
                  </td>
                  <td className="py-2.5 px-3">
                    {b.is_approved ? (
                      <span className="px-2 py-0.5 rounded-full bg-[#DCFCE7] text-[#15803D] text-[10px] font-bold">Approved</span>
                    ) : b.rejection_reason ? (
                      <span className="px-2 py-0.5 rounded-full bg-[#FEE2E2] text-[#991B1B] text-[10px] font-bold">Rejected</span>
                    ) : (
                      <span className="px-2 py-0.5 rounded-full bg-[#FEF3C7] text-[#92400E] text-[10px] font-bold">Pending</span>
                    )}
                    {b.rejection_reason && <div className="text-[10px] text-[#991B1B] mt-1">Reason: {b.rejection_reason}</div>}
                  </td>
                  <td className="py-2.5 px-3 flex gap-2">
                    {!b.is_approved && (
                      <button onClick={() => setConfirm({ id: b.id, action: 'approve' })} className="px-2.5 py-1 rounded-lg bg-[#0D472B] text-white text-[10px] font-bold">Approve</button>
                    )}
                    {!b.rejection_reason && (
                      <button onClick={() => setConfirm({ id: b.id, action: 'reject' })} className="px-2.5 py-1 rounded-lg bg-[#FEE2E2] text-[#991B1B] text-[10px] font-bold">Reject</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {confirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white rounded-2xl p-5 w-full max-w-md shadow-xl space-y-3">
            <h3 className="font-extrabold text-sm text-[#0B3D23]">
              {confirm.action === 'approve' ? 'Approve this buyer?' : 'Reject this buyer?'}
            </h3>
            {confirm.action === 'reject' && (
              <textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Reason (optional)" className="w-full rounded-lg border border-[#DCEBE0] p-2 text-xs" rows={3} />
            )}
            <div className="flex gap-2 justify-end">
              <button onClick={() => { setConfirm(null); setReason(''); }} className="px-3 py-1.5 rounded-lg bg-[#F0F7F2] text-[#134D2E] text-xs font-bold">Cancel</button>
              <button
                onClick={() => confirm.action === 'approve' ? doApprove(confirm.id) : doReject(confirm.id)}
                className={`px-3 py-1.5 rounded-lg text-white text-xs font-bold ${confirm.action === 'approve' ? 'bg-[#0D472B]' : 'bg-[#DC2626]'}`}
              >
                Confirm
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
import React, { useEffect, useState } from 'react';
import { PageId } from '../data/types';
import { api } from '../lib/apiClient';
import { Button } from '../components/ui';

interface Props { onNavigate: (page: PageId) => void; }

export const QualityHistoryPage: React.FC<Props> = ({ onNavigate }) => {
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<any | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);

  const PAGE_SIZE = 50;

  const load = async (page = 1) => {
    setLoading(true); setError(null);
    try {
      const res = await api.get<{ total: number; items: any[] }>('/quality/analyses', { page, page_size: PAGE_SIZE });
      setItems(res.items || []);
      setTotalItems(res.total || 0);
      setTotalPages(Math.ceil((res.total || 0) / PAGE_SIZE));
      setCurrentPage(page);
    } catch (e: any) {
      setError(e?.message || 'Failed to load history.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { void load(1); }, []);

  const openDetail = async (id: number) => {
    try {
      const d = await api.get<any>(`/quality/analyses/${id}`);
      setSelected(d);
    } catch (e: any) {
      setError(e?.message || 'Failed to load detail.');
    }
  };

  const downloadPdf = async (id: number) => {
    try {
      await api.download(
        `/quality/analyses/${id}/report.pdf`,
        `quality-report-${id}.pdf`,
        undefined,
        60000, // 60s for PDF generation
      );
    } catch (e: any) {
      setError(e?.message || 'Failed to download report.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft flex items-center justify-between">
        <div>
          <h1 className="text-xl font-extrabold text-[#0B3D23]">Quality analysis history</h1>
          <p className="text-xs text-[#527663] mt-0.5">Your saved tomato quality scans. Experimental AI grades, not AGMARK certification.</p>
        </div>
        <button onClick={() => onNavigate('quality-analyzer')} className="px-4 py-2 rounded-xl bg-[#0D472B] text-white text-xs font-bold">New scan</button>
      </div>

      {error && <div className="p-3 rounded-xl bg-[#FEF2F2] border border-[#FECACA] text-[#991B1B] text-xs">{error}</div>}

      {loading ? (
        <div className="text-xs text-[#527663]">Loading…</div>
      ) : items.length === 0 ? (
        <div className="bg-white p-8 rounded-2xl border border-[#DFEBE3] text-center text-xs text-[#527663]">
          No saved analyses yet. Run a scan and tap "Save result".
        </div>
      ) : (
        <div className="bg-white rounded-2xl border border-[#DFEBE3] shadow-soft overflow-hidden">
          <table className="w-full text-xs">
            <thead className="bg-[#F3F8F5] text-[#476B58] font-bold">
              <tr>
                <th className="py-2.5 px-3 text-left">Code</th>
                <th className="py-2.5 px-3 text-left">Crop</th>
                <th className="py-2.5 px-3 text-left">Detected</th>
                <th className="py-2.5 px-3 text-left">Grades A/B/C/Reject</th>
                <th className="py-2.5 px-3 text-left">Date</th>
                <th className="py-2.5 px-3 text-left">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EAF2EC]">
              {items.map((it) => (
                <tr key={it.id} className="hover:bg-[#F8FCFA]">
                  <td className="py-2.5 px-3 font-mono">{it.analysis_code}</td>
                  <td className="py-2.5 px-3">{it.crop_id}</td>
                  <td className="py-2.5 px-3">{it.detected_count}</td>
                  <td className="py-2.5 px-3">{it.grade_a_count}/{it.grade_b_count}/{it.grade_c_count}/{it.reject_count}</td>
                  <td className="py-2.5 px-3">{new Date(it.created_at).toLocaleString()}</td>
                  <td className="py-2.5 px-3 flex gap-2">
                    <button onClick={() => openDetail(it.id)} className="text-[#0D472B] font-bold hover:underline">View</button>
                    <button onClick={() => downloadPdf(it.id)} className="text-[#0D472B] font-bold hover:underline">PDF</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {totalPages > 1 && (
            <div className="flex items-center justify-between px-3 py-3 text-xs border-t border-[#EAF2EC]">
              <span className="text-[#527663]">
                Showing {(currentPage - 1) * PAGE_SIZE + 1}–{Math.min(currentPage * PAGE_SIZE, totalItems)} of {totalItems}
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
        </div>
      )}

      {selected && (
        <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-2">
          <div className="flex items-center justify-between">
            <h2 className="font-extrabold text-sm text-[#0C3B24]">Analysis {selected.analysis_code}</h2>
            <button onClick={() => setSelected(null)} className="text-xs text-[#527663] hover:underline">Close</button>
          </div>
          <p className="text-xs text-[#527663]">Crop: {selected.crop_id} • Status: {selected.status} • Detected: {selected.detected_count}</p>
          <p className="text-xs text-[#527663]">Grades A/B/C/Reject: {selected.grade_a_count}/{selected.grade_b_count}/{selected.grade_c_count}/{selected.reject_count}</p>
          <p className="text-xs text-[#527663]">Model: {selected.model_id || '—'} ({selected.model_version || '—'})</p>
          <p className="text-[10.5px] text-[#7C9588] italic">Experimental AI grading — not official AGMARK certification. RGB cannot detect internal quality, residues, or pathogens.</p>
        </div>
      )}
    </div>
  );
};
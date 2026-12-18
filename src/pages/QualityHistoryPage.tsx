import React, { useEffect, useState } from 'react';
import { PageId } from '../data/types';
import { api } from '../lib/apiClient';
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  ProvenanceBadge,
  SectionCard,
} from '../components/ui';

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
      <PageHeader
        title="Quality analysis history"
        subtitle="Your saved tomato quality scans. Experimental AI grades, not AGMARK certification."
        icon={<span className="text-2xl">🔬</span>}
        actions={
          <Button onClick={() => onNavigate('quality-analyzer')}>New scan</Button>
        }
        meta={
          <ProvenanceBadge provenance="REAL_DATA" size="xs" />
        }
      />

      {error ? (
        <ErrorState title="Could not load history" message={error} onRetry={() => void load(1)} />
      ) : loading ? (
        <LoadingState label="Loading history…" />
      ) : items.length === 0 ? (
        <EmptyState
          title="No saved analyses yet"
          message='Run a scan and tap "Save result" to see your history here.'
          icon={<span className="text-2xl">🔍</span>}
        />
      ) : (
        <Card className="overflow-hidden">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 text-slate-500 font-bold">
              <tr>
                <th className="py-2.5 px-3 text-left">Code</th>
                <th className="py-2.5 px-3 text-left">Crop</th>
                <th className="py-2.5 px-3 text-left">Detected</th>
                <th className="py-2.5 px-3 text-left">Grades A/B/C/Reject</th>
                <th className="py-2.5 px-3 text-left">Date</th>
                <th className="py-2.5 px-3 text-left">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((it) => (
                <tr key={it.id} className="hover:bg-slate-50">
                  <td className="py-2.5 px-3 font-mono">{it.analysis_code}</td>
                  <td className="py-2.5 px-3">{it.crop_id}</td>
                  <td className="py-2.5 px-3">{it.detected_count}</td>
                  <td className="py-2.5 px-3">{it.grade_a_count}/{it.grade_b_count}/{it.grade_c_count}/{it.reject_count}</td>
                  <td className="py-2.5 px-3">{new Date(it.created_at).toLocaleString()}</td>
                  <td className="py-2.5 px-3 flex gap-2">
                    <Button variant="ghost" size="sm" className="p-0 h-auto" onClick={() => openDetail(it.id)}>View</Button>
                    <Button variant="ghost" size="sm" className="p-0 h-auto" onClick={() => downloadPdf(it.id)}>PDF</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {totalPages > 1 && (
            <div className="flex items-center justify-between px-3 py-3 text-xs border-t border-slate-100">
              <span className="text-slate-500">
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
        </Card>
      )}

      {selected && (
        <Card className="p-5 space-y-2">
          <div className="flex items-center justify-between">
            <h2 className="font-extrabold text-sm text-slate-800">Analysis {selected.analysis_code}</h2>
            <Button variant="ghost" size="sm" className="p-0 h-auto" onClick={() => setSelected(null)}>Close</Button>
          </div>
          <p className="text-xs text-slate-500">Crop: {selected.crop_id} • Status: {selected.status} • Detected: {selected.detected_count}</p>
          <p className="text-xs text-slate-500">Grades A/B/C/Reject: {selected.grade_a_count}/{selected.grade_b_count}/{selected.grade_c_count}/{selected.reject_count}</p>
          <p className="text-xs text-slate-500">Model: {selected.model_id || '—'} ({selected.model_version || '—'})</p>
          <p className="text-[10.5px] text-slate-400 italic">Experimental AI grading — not official AGMARK certification. RGB cannot detect internal quality, residues, or pathogens.</p>
        </Card>
      )}
    </div>
  );
};
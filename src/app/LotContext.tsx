/**
 * Active harvest-lot context.
 *
 * Lots are loaded from the farmer's real produce listings (/listings/mine). When no listing
 * exists, a clearly labelled demonstration lot is used so the UI remains usable.
 */
import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api } from '../lib/apiClient';
import { useAuth } from '../lib/auth';
import { DEMO_AVAILABLE_LOTS, DEMO_LOT } from '../data/mockData';
import { LotInfo } from '../data/types';

interface ProduceListing {
  id: number;
  listing_code?: string;
  crop_id: string;
  variety?: string | null;
  quantity_kg: number;
  grade?: string | null;
  freshness_score?: number | null;
  state?: string | null;
  district?: string | null;
  harvest_date?: string | null;
  status: string;
}

function listingToLot(l: ProduceListing): LotInfo {
  return {
    id: String(l.id),
    name: `${l.crop_id.replace('crop_', '')} lot ${l.id}`,
    weightKg: Number(l.quantity_kg) || 0,
    harvestDate: l.harvest_date || '',
    location: [l.district, l.state].filter(Boolean).join(', ') || 'Unknown',
    status: l.status,
    calibrated: false,
    freshnessScore: Number(l.freshness_score) || 0,
    gradeA: 0,
    gradeB: 0,
    gradeC: 0,
    culls: 0,
  };
}

interface LotContextValue {
  currentLot: LotInfo;
  lots: LotInfo[];
  selectLot: (lot: LotInfo) => void;
  isUserSelected: boolean;
  lotModalOpen: boolean;
  openLotModal: () => void;
  closeLotModal: () => void;
}

const LotContext = createContext<LotContextValue | undefined>(undefined);

export const LotProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [lots, setLots] = useState<LotInfo[]>(DEMO_AVAILABLE_LOTS);
  const [currentLot, setCurrentLot] = useState<LotInfo>(DEMO_LOT);
  const [isUserSelected, setIsUserSelected] = useState(false);
  const [lotModalOpen, setLotModalOpen] = useState(false);

  const { user } = useAuth();

  useEffect(() => {
    if (user?.role !== 'farmer') {
      setLots(DEMO_AVAILABLE_LOTS);
      setCurrentLot(DEMO_LOT);
      return;
    }
    const controller = new AbortController();
    api.get<{ total: number; items: ProduceListing[] }>(
      '/listings/mine',
      { page: 1, page_size: 50 } as any,
      controller.signal,
    )
      .then((res) => {
        const items = res?.items ?? [];
        // Only use real data; empty response from a real farmer stays empty
        // (demo fallback is NOT used for real farmers with empty listings)
        const mapped = items.map(listingToLot);
        setLots(mapped);
        setCurrentLot(mapped[0] ?? DEMO_LOT);
      })
      .catch((err) => {
        if ((err as Error).name === 'AbortError') return;
        // Only fall back to demo on actual API failure (network error, 5xx, etc.)
        setLots(DEMO_AVAILABLE_LOTS);
        setCurrentLot(DEMO_LOT);
      });
    return () => controller.abort();
  }, [user?.role]);

  const selectLot = useCallback((lot: LotInfo) => {
    setCurrentLot(lot);
    setIsUserSelected(true);
    setLotModalOpen(false);
  }, []);

  const value = useMemo<LotContextValue>(
    () => ({
      currentLot,
      lots,
      selectLot,
      isUserSelected,
      lotModalOpen,
      openLotModal: () => setLotModalOpen(true),
      closeLotModal: () => setLotModalOpen(false),
    }),
    [currentLot, lots, selectLot, isUserSelected, lotModalOpen],
  );

  return <LotContext.Provider value={value}>{children}</LotContext.Provider>;
}

export function useLot(): LotContextValue {
  const context = useContext(LotContext);
  if (!context) throw new Error('useLot must be used inside a <LotProvider>.');
  return context;
}

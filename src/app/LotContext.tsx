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
    let cancelled = false;
    api.get<{ total: number; items: ProduceListing[] }>('/listings/mine', { page: 1, page_size: 50 } as any)
      .then((res) => {
        if (cancelled) return;
        const items = res?.items ?? [];
        if (items.length > 0) {
          const mapped = items.map(listingToLot);
          setLots(mapped);
          setCurrentLot(mapped[0]);
        } else {
          setLots(DEMO_AVAILABLE_LOTS);
          setCurrentLot(DEMO_LOT);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setLots(DEMO_AVAILABLE_LOTS);
          setCurrentLot(DEMO_LOT);
        }
      });
    return () => { cancelled = true; };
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
};

export function useLot(): LotContextValue {
  const context = useContext(LotContext);
  if (!context) throw new Error('useLot must be used inside a <LotProvider>.');
  return context;
}

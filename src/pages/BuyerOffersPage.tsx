import React, { useCallback, useEffect, useState } from 'react';
import { Handshake, Store } from 'lucide-react';
import { PageId, ProcurementRequest, ProduceListing } from '../data/types';
import { api } from '../lib/apiClient';
import { useAuth } from '../lib/auth';
import { CropSummary, getCrops, getMyProcurementRequests } from '../services/api';
import { Button, Card, ErrorState, LoadingState, Notice, PageHeader } from '../components/ui';
import { OffersPanel } from '../components/procurement/OffersPanel';

interface BuyerOffersProps {
  onNavigate: (page: PageId) => void;
}

/**
 * Buyer offer workspace (Phase 3.2.2.2).
 *
 * Offers, farmer responses and the negotiation timeline are served by the shared
 * {@link OffersPanel}; this page only supplies the buyer's requests, listings and crops.
 */
export const BuyerOffersPage: React.FC<BuyerOffersProps> = ({ onNavigate }) => {
  const { user, buyerProfile } = useAuth();
  const buyerLocked = user?.role === 'buyer' && Boolean(buyerProfile) && !buyerProfile?.is_approved;

  const [requests, setRequests] = useState<ProcurementRequest[]>([]);
  const [listings, setListings] = useState<ProduceListing[]>([]);
  const [crops, setCrops] = useState<CropSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (buyerLocked) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [listingRes, requestRes, cropRes] = await Promise.all([
        api.get<{ total: number; items: ProduceListing[] }>('/listings', { page: 1, page_size: 100 }),
        getMyProcurementRequests(),
        getCrops().catch(() => ({ crops: [] as CropSummary[] })),
      ]);
      setListings(listingRes.items ?? []);
      setRequests(requestRes.items ?? []);
      setCrops(cropRes.crops ?? []);
    } catch (e: any) {
      setError(e?.message || 'Could not load your offers.');
    } finally {
      setLoading(false);
    }
  }, [buyerLocked]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Buyer workspace"
        title="Offers & negotiations"
        subtitle="Every offer, counteroffer and response is preserved. Accepting records commercial agreement only — stock is never reserved or deducted."
        actions={
          <Button
            variant="outline"
            onClick={() => onNavigate('buyer-listings')}
            icon={<Store className="h-4 w-4" />}
          >
            Find produce
          </Button>
        }
      />

      {buyerLocked ? (
        <Card>
          <Notice tone="warning" title="Approval pending">
            <span>
              Offers activate after an administrator approves your organization. You can keep browsing produce listings
              in the meantime.
            </span>
          </Notice>
          <div className="mt-4">
            <Button variant="outline" onClick={() => onNavigate('buyer-profile')}>
              View organization
            </Button>
          </div>
        </Card>
      ) : error ? (
        <ErrorState title="Could not load your offers" message={error} onRetry={() => void load()} />
      ) : loading ? (
        <Card>
          <LoadingState />
        </Card>
      ) : (
        <OffersPanel
          role="buyer"
          requests={requests}
          listings={listings}
          crops={crops}
          onOpenContracts={() => onNavigate('buyer-contracts')}
        />
      )}

      {!buyerLocked && (
        <Notice tone="neutral">
          <span className="flex items-start gap-2">
            <Handshake className="mt-px h-4 w-4 shrink-0 text-[#4F8B68]" />
            <span>
              An offer is a negotiation record, not a purchase order. Acceptance does not create a contract, transaction,
              settlement or payment, and it does not change listing availability. A contract is generated separately from
              an accepted offer, then confirmed by both parties.
            </span>
          </span>
        </Notice>
      )}
    </div>
  );
};

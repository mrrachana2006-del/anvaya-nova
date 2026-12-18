import React, { Suspense, useCallback, useEffect, useState } from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { PageId } from '../data/types';
import { PAGE_PATHS, pageIdFromPath } from './paths';
import { useLot } from './LotContext';
import { QualitySessionProvider } from './QualitySessionContext';
import { RouteErrorBoundary } from '../components/common/RouteErrorBoundary';
import { RouteLoadingFallback } from '../components/common/RouteLoadingFallback';
import { NotificationsProvider } from '../lib/notifications';
import { TopNav } from '../components/navigation/TopNav';
import { SideRail } from '../components/navigation/SideRail';
import { MobileHeader } from '../components/navigation/MobileHeader';
import { MobileDrawer } from '../components/navigation/MobileDrawer';
import { MobileBottomNav } from '../components/navigation/MobileBottomNav';
import { Modal } from '../components/common/Modal';
import { AVAILABLE_LOTS } from '../data/mockData';
import { LotInfo } from '../data/types';

/**
 * Authenticated application shell with new visual identity.
 *
 * Layout:
 * - TopNav: horizontal bar with product mark, primary section tabs, search, lot selector, API status, notifications, user menu
 * - SideRail: collapsible left icon rail for sub-pages (desktop)
 * - MobileHeader + MobileDrawer + MobileBottomNav: mobile layout
 */
export const AppShell: React.FC = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const { currentLot, selectLot, lotModalOpen, closeLotModal } = useLot();

  const currentPage = pageIdFromPath(location.pathname);
  const [sideRailOpen, setSideRailOpen] = useState(true);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [internalShowLotModal, setInternalShowLotModal] = useState(false);
  const [showNotifModal, setShowNotifModal] = useState(false);
  // Desktop sidebar collapsed state — persisted in localStorage
  const [sideRailCollapsed, setSideRailCollapsed] = useState(() => {
    if (typeof window !== 'undefined') {
      const saved = localStorage.getItem('sideRailCollapsed');
      return saved === 'true';
    }
    return false;
  });

  const showLotModal = lotModalOpen !== undefined ? lotModalOpen : internalShowLotModal;
  const closeLotModalHandler = () => {
    if (closeLotModal) closeLotModal();
    setInternalShowLotModal(false);
  };

  const onNavigate = useCallback(
    (page: PageId) => {
      navigate(PAGE_PATHS[page]);
    },
    [navigate],
  );

  const onToggleSideRail = useCallback(() => {
    setSideRailOpen((prev) => !prev);
  }, []);

  const onToggleSideRailCollapsed = useCallback(() => {
    setSideRailCollapsed((prev) => {
      const next = !prev;
      if (typeof window !== 'undefined') {
        localStorage.setItem('sideRailCollapsed', String(next));
      }
      return next;
    });
  }, []);

  const onOpenDrawer = useCallback(() => {
    setDrawerOpen(true);
  }, []);

  const onNotificationsClick = useCallback(() => {
    setShowNotifModal(true);
  }, []);

  // Every route change starts at the top of the page
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, [location.pathname]);

  return (
    <NotificationsProvider>
      <div className="min-h-screen bg-slate-50 flex flex-col">
        {/* Top Navigation Bar */}
        <TopNav
          currentLot={currentLot}
          onSelectLot={selectLot}
          onToggleSideRail={onToggleSideRail}
          sideRailOpen={sideRailOpen}
          sideRailCollapsed={sideRailCollapsed}
          onToggleSideRailCollapsed={onToggleSideRailCollapsed}
        />

        {/* Main Content Area */}
        <div className="flex-1 flex">
          {/* Side Rail (Desktop) */}
          <SideRail
            currentPage={currentPage}
            onNavigate={onNavigate}
            isOpen={sideRailOpen}
            onToggle={onToggleSideRail}
            collapsed={sideRailCollapsed}
            onToggleCollapsed={onToggleSideRailCollapsed}
          />

          {/* Page Content */}
          <main className={`flex-1 min-w-0 lg:ml-0 transition-all duration-300 ease-out ${sideRailCollapsed ? 'lg:pl-16' : 'lg:pl-64'}`}>
            {/* Mobile Header */}
            <MobileHeader
              onOpenDrawer={onOpenDrawer}
              onNotificationsClick={onNotificationsClick}
            />

            {/* Page Body */}
            <div className="p-4 md:p-6 lg:p-8 max-w-7xl w-full mx-auto pb-12 lg:pb-16">
              <QualitySessionProvider>
                <RouteErrorBoundary resetKey={location.pathname}>
                  <Suspense fallback={<RouteLoadingFallback />}>
                    <Outlet />
                  </Suspense>
                </RouteErrorBoundary>
              </QualitySessionProvider>
            </div>

            {/* Mobile Bottom Nav */}
            <MobileBottomNav currentPage={currentPage} onNavigate={onNavigate} />
          </main>
        </div>

        {/* Mobile Drawer */}
        <MobileDrawer
          isOpen={drawerOpen}
          onClose={() => setDrawerOpen(false)}
          currentPage={currentPage}
          onNavigate={onNavigate}
        />

        {/* Switch Lot Modal */}
        <Modal
          isOpen={showLotModal}
          onClose={closeLotModalHandler}
          title="Select Harvest Lot"
          subtitle="Active farm blocks and calibrated batches"
        >
          <div className="space-y-2.5">
            {AVAILABLE_LOTS.map((lot) => (
              <button
                key={lot.id}
                onClick={() => {
                  selectLot(lot);
                  closeLotModalHandler();
                }}
                className={`w-full p-3.5 rounded-lg border text-left flex items-center justify-between transition-colors ${
                  currentLot.id === lot.id
                    ? 'bg-slate-50 border-slate-200'
                    : 'bg-white border-slate-200 hover:bg-slate-50'
                }`}
              >
                <div>
                  <span className="font-semibold text-sm text-slate-900 block">{lot.name}</span>
                  <span className="text-xs text-slate-500">
                    {lot.weightKg.toLocaleString()} kg • {lot.location}
                  </span>
                  <div className="flex items-center gap-2 mt-1.5 text-[11px] font-mono text-slate-500">
                    <span>Freshness: {lot.freshnessScore}%</span>
                    <span>•</span>
                    <span>{lot.status}</span>
                  </div>
                </div>
                {currentLot.id === lot.id && (
                  <span className="h-2 w-2 rounded-full bg-[#4338CA]" />
                )}
              </button>
            ))}
          </div>
        </Modal>

        {/* Notification Alerts Modal */}
        <Modal
          isOpen={showNotifModal}
          onClose={() => setShowNotifModal(false)}
          title="Notifications"
          subtitle="Activity on your enquiries, negotiations and agreements"
        >
          <div className="text-center py-8">
            <p className="text-xs font-semibold text-slate-700">Open the notifications page to view all alerts.</p>
            <button
              onClick={() => {
                setShowNotifModal(false);
                navigate('/notifications');
              }}
              className="mt-3 text-sm font-semibold text-[#4338CA] hover:underline"
            >
              Go to notifications
            </button>
          </div>
        </Modal>
      </div>
    </NotificationsProvider>
  );
};
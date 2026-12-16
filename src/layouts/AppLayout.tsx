import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { DesktopSidebar } from '../components/navigation/DesktopSidebar';
import { TopHeader } from '../components/navigation/TopHeader';
import { MobileHeader } from '../components/navigation/MobileHeader';
import { MobileBottomNav } from '../components/navigation/MobileBottomNav';
import { MobileDrawer } from '../components/navigation/MobileDrawer';
import { Modal } from '../components/common/Modal';
import { AVAILABLE_LOTS } from '../data/mockData';
import { LotInfo, PageId } from '../data/types';
import { relativeTime } from '../lib/format';
import { useNotifications } from '../lib/notifications';
import { ROUTES } from '../app/paths';

interface AppLayoutProps {
  currentPage: PageId;
  onNavigate: (page: PageId) => void;
  currentLot: LotInfo;
  onSelectLot: (lot: LotInfo) => void;
  showLotModal?: boolean;
  onCloseLotModal?: () => void;
  children: React.ReactNode;
}

export const AppLayout: React.FC<AppLayoutProps> = ({
  currentPage,
  onNavigate,
  currentLot,
  onSelectLot,
  showLotModal: externalShowLotModal,
  onCloseLotModal,
  children,
}) => {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [internalShowLotModal, setInternalShowLotModal] = useState(false);
  const showLotModal = externalShowLotModal !== undefined ? externalShowLotModal : internalShowLotModal;
  const closeLotModal = () => {
    if (onCloseLotModal) onCloseLotModal();
    setInternalShowLotModal(false);
  };
  const [showNotifModal, setShowNotifModal] = useState(false);
  const [viewportMode, setViewportMode] = useState<'desktop' | 'tablet' | 'mobile'>('desktop');
  const navigate = useNavigate();
  const {
    items: notifications,
    unreadCount,
    loading: notificationsLoading,
    error: notificationsError,
    markRead,
    markAllRead,
  } = useNotifications();

  return (
    <div className="min-h-screen bg-[#F3F8F4] flex flex-col font-sans">
      {/* Viewport wrapper based on selected preview mode */}
      <div className={`flex-1 flex w-full transition-all duration-300 ${
        viewportMode === 'mobile'
          ? 'max-w-[420px] mx-auto my-4 shadow-2xl rounded-3xl border-8 border-gray-900 overflow-hidden relative min-h-[844px]'
          : viewportMode === 'tablet'
          ? 'max-w-[820px] mx-auto my-4 shadow-xl rounded-2xl border-4 border-gray-700 overflow-hidden relative'
          : 'w-full'
      }`}>
        {/* Desktop Sidebar (visible on desktop view) */}
        {viewportMode === 'desktop' && (
          <div className="hidden lg:block shrink-0">
            <DesktopSidebar currentPage={currentPage} onNavigate={onNavigate} />
          </div>
        )}

        {/* Content Area */}
        <div className="flex-1 flex flex-col min-w-0 bg-[#F3F8F4]">
          {/* Top Header: On mobile or mobile preview mode, render MobileHeader; else render TopHeader */}
          {viewportMode === 'mobile' ? (
            <MobileHeader
              onOpenDrawer={() => setDrawerOpen(true)}
              onNotificationsClick={() => setShowNotifModal(true)}
            />
          ) : (
            <>
              {/* On native small screens in desktop mode, also provide mobile header */}
              <div className="lg:hidden">
                <MobileHeader
                  onOpenDrawer={() => setDrawerOpen(true)}
                  onNotificationsClick={() => setShowNotifModal(true)}
                />
              </div>
              <div className="hidden lg:block">
                <TopHeader
                  currentLot={currentLot}
                  onSelectLot={onSelectLot}
                  viewportMode={viewportMode}
                  onChangeViewport={setViewportMode}
                />
              </div>
            </>
          )}

          {/* Main Page Body */}
          <main className={`flex-1 p-4 md:p-6 lg:p-8 max-w-7xl w-full mx-auto ${
            viewportMode === 'mobile' ? 'pb-20 px-3' : 'pb-12'
          }`}>
            {children}
          </main>

          {/* Mobile Bottom Nav */}
          {(viewportMode === 'mobile' || viewportMode === 'tablet') ? (
            <MobileBottomNav currentPage={currentPage} onNavigate={onNavigate} />
          ) : (
            <div className="lg:hidden">
              <MobileBottomNav currentPage={currentPage} onNavigate={onNavigate} />
            </div>
          )}
        </div>
      </div>

      {/* Floating Device Mode Switcher for convenience when in mobile/tablet frame */}
      {viewportMode !== 'desktop' && (
        <div className="fixed bottom-4 right-4 z-50 bg-[#0D472B] text-white px-3 py-2 rounded-xl shadow-lg flex items-center gap-2 text-xs font-bold">
          <span>View: {viewportMode.toUpperCase()}</span>
          <button
            onClick={() => setViewportMode('desktop')}
            className="px-2 py-0.5 rounded bg-white text-[#0D472B] hover:bg-gray-100"
          >
            Desktop View
          </button>
        </div>
      )}

      {/* Mobile Aside Drawer */}
      <MobileDrawer
        isOpen={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        currentPage={currentPage}
        onNavigate={onNavigate}
      />

      {/* Switch Lot Modal */}
      <Modal
        isOpen={showLotModal}
        onClose={closeLotModal}
        title="Select Harvest Lot"
        subtitle="Active farm blocks and calibrated batches"
      >
        <div className="space-y-2.5">
          {AVAILABLE_LOTS.map((lot) => (
            <button
              key={lot.id}
              onClick={() => {
                onSelectLot(lot);
                closeLotModal();
              }}
              className={`w-full p-3.5 rounded-xl border text-left flex items-center justify-between transition-colors ${
                currentLot.id === lot.id
                  ? 'bg-[#E7F6ED] border-[#10B981]'
                  : 'bg-[#F8FCFA] border-[#DCEBE0] hover:bg-white'
              }`}
            >
              <div>
                <span className="font-bold text-sm text-[#0D3B23] block">{lot.name}</span>
                <span className="text-xs text-[#527764]">
                  {lot.weightKg.toLocaleString()} kg • {lot.location}
                </span>
                <div className="flex items-center gap-2 mt-1.5 text-[11px] font-mono text-[#0D6F39]">
                  <span>Freshness: {lot.freshnessScore}%</span>
                  <span>•</span>
                  <span>{lot.status}</span>
                </div>
              </div>
              {currentLot.id === lot.id && (
                <span className="w-3 h-3 rounded-full bg-[#10B981]" />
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
        subtitle={unreadCount > 0 ? `${unreadCount} unread` : 'No unread notifications'}
      >
        <div className="divide-y divide-[#EAF2EC]">
          {notificationsLoading && notifications.length === 0 ? (
            <p className="px-4 py-6 text-center text-xs text-[#64806F]">
              Loading notifications…
            </p>
          ) : notificationsError ? (
            <div className="px-4 py-5 text-center">
              <p className="text-xs font-bold text-[#92400E]">Notifications unavailable</p>
              <p className="mt-1 text-[11px] leading-relaxed text-[#7C5A1E]">
                {notificationsError}
              </p>
            </div>
          ) : notifications.length === 0 ? (
            <div className="px-4 py-6 text-center">
              <p className="text-xs font-bold text-[#204836]">No notifications yet</p>
              <p className="mt-1 text-[11px] leading-relaxed text-[#64806F]">
                Activity on your enquiries, negotiations and agreements will appear here.
              </p>
            </div>
          ) : (
            notifications.map((item) => (
              <button
                key={item.id}
                onClick={() => {
                  void markRead(item.id).catch(() => {});
                  setShowNotifModal(false);
                  if (item.link) navigate(item.link);
                }}
                className="flex w-full items-start gap-2.5 py-3 text-left"
              >
                <span
                  className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
                    item.is_read ? 'bg-[#C9DCCF]' : 'bg-[#10B981]'
                  }`}
                  aria-hidden
                />
                <span className="min-w-0 flex-1">
                  <span className="flex items-baseline justify-between gap-2">
                    <span
                      className={`truncate text-xs ${
                        item.is_read ? 'font-semibold text-[#355845]' : 'font-bold text-[#0D3A24]'
                      }`}
                    >
                      {item.title}
                    </span>
                    <span className="shrink-0 text-[10px] font-mono text-[#6E907E]">
                      {relativeTime(item.created_at)}
                    </span>
                  </span>
                  {item.message && (
                    <span className="mt-0.5 block text-[11px] leading-relaxed text-[#4F7360]">
                      {item.message}
                    </span>
                  )}
                </span>
              </button>
            ))
          )}
        </div>
        <div className="mt-3 flex items-center justify-between border-t border-[#EAF2EC] pt-3">
          <button
            onClick={() => {
              void markAllRead().catch(() => {});
            }}
            disabled={unreadCount === 0}
            className="text-[11px] font-bold text-[#0D6F39] disabled:cursor-not-allowed disabled:text-[#9AB3A4]"
          >
            Mark all read
          </button>
          <button
            onClick={() => {
              setShowNotifModal(false);
              navigate(ROUTES.notifications);
            }}
            className="text-[11px] font-bold text-[#0D6F39]"
          >
            Open notifications page
          </button>
        </div>
      </Modal>
    </div>
  );
};


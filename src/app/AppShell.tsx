import React, { Suspense, useCallback, useEffect } from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { AppLayout } from '../layouts/AppLayout';
import { PageId } from '../data/types';
import { PAGE_PATHS, pageIdFromPath } from './paths';
import { useLot } from './LotContext';
import { QualitySessionProvider } from './QualitySessionContext';
import { RouteErrorBoundary } from '../components/common/RouteErrorBoundary';
import { RouteLoadingFallback } from '../components/common/RouteLoadingFallback';
import { NotificationsProvider } from '../lib/notifications';

/**
 * Authenticated application shell.
 *
 * Bridges the router to the existing `AppLayout`, which still speaks the original `PageId`
 * vocabulary. Pages rendered by `<Outlet />` read the active lot from `LotContext`.
 */
export const AppShell: React.FC = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const { currentLot, selectLot, lotModalOpen, closeLotModal } = useLot();

  const currentPage = pageIdFromPath(location.pathname);

  const onNavigate = useCallback(
    (page: PageId) => {
      navigate(PAGE_PATHS[page]);
    },
    [navigate],
  );

  // Every route change starts at the top of the page, like a normal document navigation.
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, [location.pathname]);

  return (
    <NotificationsProvider>
      <AppLayout
        currentPage={currentPage}
        onNavigate={onNavigate}
        currentLot={currentLot}
        onSelectLot={selectLot}
        showLotModal={lotModalOpen}
        onCloseLotModal={closeLotModal}
      >
        <QualitySessionProvider>
          <RouteErrorBoundary resetKey={location.pathname}>
            <Suspense fallback={<RouteLoadingFallback />}>
              <Outlet />
            </Suspense>
          </RouteErrorBoundary>
        </QualitySessionProvider>
      </AppLayout>
    </NotificationsProvider>
  );
};

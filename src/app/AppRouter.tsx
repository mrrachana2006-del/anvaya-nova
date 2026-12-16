import React, { useCallback } from 'react';
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { Compass } from 'lucide-react';
import { AppShell } from './AppShell';
import { AccessDenied, HomeRedirect, RedirectIfAuthenticated, RequireAuth } from './guards';
import { PAGE_PATHS, ROUTES } from './paths';
import { PageId } from '../data/types';
import { useLot } from './LotContext';
import { AuthLayout } from '../layouts/AuthLayout';
import { Button } from '../components/ui';

// Login stays eager so the unauthenticated entry point never waits for a route chunk. Registration
// remains eager as well; both public forms are small and share the auth layout with login.
import { LoginPage } from '../pages/auth/LoginPage';
import { RegisterFarmerPage } from '../pages/auth/RegisterFarmerPage';
import { RegisterBuyerPage } from '../pages/auth/RegisterBuyerPage';

const LazyFarmerDashboardPage = React.lazy(() =>
  import('../pages/FarmerDashboardPage').then(({ FarmerDashboardPage }) => ({
    default: FarmerDashboardPage,
  })),
);

const LazyTomatoQualityAnalyzerPage = React.lazy(() =>
  import('../pages/TomatoQualityAnalyzerPage').then(({ TomatoQualityAnalyzerPage }) => ({
    default: TomatoQualityAnalyzerPage,
  })),
);

const LazyQualityHistoryPage = React.lazy(() =>
  import('../pages/QualityHistoryPage').then(({ QualityHistoryPage }) => ({
    default: QualityHistoryPage,
  })),
);

const LazyMandiMarketAnalysisPage = React.lazy(() =>
  import('../pages/MandiMarketAnalysisPage').then(({ MandiMarketAnalysisPage }) => ({
    default: MandiMarketAnalysisPage,
  })),
);

const LazyFarmerDecisionSupportPage = React.lazy(() =>
  import('../pages/FarmerDecisionSupportPage').then(({ FarmerDecisionSupportPage }) => ({
    default: FarmerDecisionSupportPage,
  })),
);

const LazyMultiBuyerProcurementPage = React.lazy(() =>
  import('../pages/MultiBuyerProcurementPage').then(({ MultiBuyerProcurementPage }) => ({
    default: MultiBuyerProcurementPage,
  })),
);

const LazySettlementWorkspacePage = React.lazy(() =>
  import('../pages/SettlementWorkspacePage').then(({ SettlementWorkspacePage }) => ({
    default: SettlementWorkspacePage,
  })),
);

const LazyPostHarvestManagementPage = React.lazy(() =>
  import('../pages/PostHarvestManagementPage').then(({ PostHarvestManagementPage }) => ({
    default: PostHarvestManagementPage,
  })),
);

const LazyAdminBuyersPage = React.lazy(() =>
  import('../pages/AdminBuyersPage').then(({ AdminBuyersPage }) => ({
    default: AdminBuyersPage,
  })),
);

const LazyFarmerListingsPage = React.lazy(() =>
  import('../pages/FarmerListingsPage').then(({ FarmerListingsPage }) => ({
    default: FarmerListingsPage,
  })),
);

const LazyBuyerListingsPage = React.lazy(() =>
  import('../pages/BuyerListingsPage').then(({ BuyerListingsPage }) => ({
    default: BuyerListingsPage,
  })),
);

const LazyBuyerOffersPage = React.lazy(() =>
  import('../pages/BuyerOffersPage').then(({ BuyerOffersPage }) => ({
    default: BuyerOffersPage,
  })),
);

// One lazy reference serves both the farmer and buyer contract routes.
const LazyContractWorkspacePage = React.lazy(() =>
  import('../pages/ContractWorkspacePage').then(({ ContractWorkspacePage }) => ({
    default: ContractWorkspacePage,
  })),
);

// One lazy reference serves both the farmer and buyer delivery routes.
const LazyDeliveryWorkspacePage = React.lazy(() =>
  import('../pages/DeliveryWorkspacePage').then(({ DeliveryWorkspacePage }) => ({
    default: DeliveryWorkspacePage,
  })),
);

const LazyIndustryConnectPage = React.lazy(() =>
  import('../pages/IndustryConnectPage').then(({ IndustryConnectPage }) => ({
    default: IndustryConnectPage,
  })),
);

const LazyNegotiationWorkspacePage = React.lazy(() =>
  import('../pages/NegotiationWorkspacePage').then(({ NegotiationWorkspacePage }) => ({
    default: NegotiationWorkspacePage,
  })),
);

const LazyIndustryProfilePage = React.lazy(() =>
  import('../pages/IndustryProfilePage').then(({ IndustryProfilePage }) => ({
    default: IndustryProfilePage,
  })),
);

const LazyB2CSellingPage = React.lazy(() =>
  import('../pages/B2CSellingPage').then(({ B2CSellingPage }) => ({
    default: B2CSellingPage,
  })),
);

const LazySettingsPage = React.lazy(() =>
  import('../pages/SettingsPage').then(({ SettingsPage }) => ({
    default: SettingsPage,
  })),
);

const LazyProfilePage = React.lazy(() =>
  import('../pages/ProfilePage').then(({ ProfilePage }) => ({
    default: ProfilePage,
  })),
);

const LazyNotificationsPage = React.lazy(() =>
  import('../pages/NotificationsPage').then(({ NotificationsPage }) => ({
    default: NotificationsPage,
  })),
);

const LazyValueAdditionPage = React.lazy(() =>
  import('../pages/ValueAdditionPage').then(({ ValueAdditionPage }) => ({
    default: ValueAdditionPage,
  })),
);

const LazyAdminAuditPage = React.lazy(() =>
  import('../pages/planned').then(({ AdminAuditPage }) => ({
    default: AdminAuditPage,
  })),
);

const LazyAdminCropsPage = React.lazy(() =>
  import('../pages/planned').then(({ AdminCropsPage }) => ({
    default: AdminCropsPage,
  })),
);

const LazyAdminMarketPage = React.lazy(() =>
  import('../pages/planned').then(({ AdminMarketPage }) => ({
    default: AdminMarketPage,
  })),
);

const LazyAdminOverviewPage = React.lazy(() =>
  import('../pages/planned').then(({ AdminOverviewPage }) => ({
    default: AdminOverviewPage,
  })),
);

const LazyAdminUsersPage = React.lazy(() =>
  import('../pages/planned').then(({ AdminUsersPage }) => ({
    default: AdminUsersPage,
  })),
);

const LazyBuyerDashboardPage = React.lazy(() =>
  import('../pages/planned').then(({ BuyerDashboardPage }) => ({
    default: BuyerDashboardPage,
  })),
);

const LazyBuyerProfilePage = React.lazy(() =>
  import('../pages/planned').then(({ BuyerProfilePage }) => ({
    default: BuyerProfilePage,
  })),
);

const LazyBuyerRequirementsPage = React.lazy(() =>
  import('../pages/planned').then(({ BuyerRequirementsPage }) => ({
    default: BuyerRequirementsPage,
  })),
);

const LazyReportsPage = React.lazy(() =>
  import('../pages/planned').then(({ ReportsPage }) => ({
    default: ReportsPage,
  })),
);

/**
 * Adapter hook: the original Stitch pages speak `PageId` and receive props; the router speaks URLs.
 * This keeps those pages untouched while making every button a real navigation.
 */
function usePageProps() {
  const navigate = useNavigate();
  const { currentLot, openLotModal } = useLot();
  const onNavigate = useCallback((page: PageId) => navigate(PAGE_PATHS[page]), [navigate]);
  return { currentLot, openLotModal, onNavigate };
}

const DashboardRoute: React.FC = () => {
  const { currentLot, openLotModal, onNavigate } = usePageProps();
  return (
    <LazyFarmerDashboardPage
      currentLot={currentLot}
      onNavigate={onNavigate}
      onOpenLotModal={openLotModal}
    />
  );
};

const QualityRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <LazyTomatoQualityAnalyzerPage onNavigate={onNavigate} />;
};

const QualityHistoryRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <LazyQualityHistoryPage onNavigate={onNavigate} />;
};

const MarketRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <LazyMandiMarketAnalysisPage onNavigate={onNavigate} />;
};

const DecisionRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <LazyFarmerDecisionSupportPage onNavigate={onNavigate} />;
};

const ProcurementRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <LazyMultiBuyerProcurementPage onNavigate={onNavigate} />;
};

const SettlementsRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <LazySettlementWorkspacePage onNavigate={onNavigate} />;
};

const PostHarvestRoute: React.FC = () => {
  const { currentLot, onNavigate } = usePageProps();
  return <LazyPostHarvestManagementPage currentLot={currentLot} onNavigate={onNavigate} />;
};

const FarmerListingsRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <LazyFarmerListingsPage onNavigate={onNavigate} />;
};

const BuyerListingsRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <LazyBuyerListingsPage onNavigate={onNavigate} />;
};

const BuyerOffersRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <LazyBuyerOffersPage onNavigate={onNavigate} />;
};

const ContractsRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <LazyContractWorkspacePage role="farmer" onNavigate={onNavigate} />;
};

const BuyerContractsRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <LazyContractWorkspacePage role="buyer" onNavigate={onNavigate} />;
};

const DeliveryRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <LazyDeliveryWorkspacePage role="farmer" onNavigate={onNavigate} />;
};

const BuyerDeliveryRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <LazyDeliveryWorkspacePage role="buyer" onNavigate={onNavigate} />;
};

const NotFoundPage: React.FC = () => (
  <AuthLayout
    eyebrow="404"
    title="That page does not exist"
    subtitle="The address may be out of date, or the module may live under a different menu entry."
  >
    <div className="space-y-4">
      <div className="flex items-start gap-3 rounded-xl border border-[#DDE8E1] bg-[#F7FAF8] p-3.5">
        <Compass className="mt-0.5 h-5 w-5 shrink-0 text-[#4F8B68]" aria-hidden />
        <p className="text-xs leading-relaxed text-[#4F7360]">
          Use the sidebar to reach a working module, or return to your role dashboard.
        </p>
      </div>
      <Button fullWidth onClick={() => window.location.assign('/')}>
        Go to my dashboard
      </Button>
    </div>
  </AuthLayout>
);

export const AppRouter: React.FC = () => (
  <Routes>
    {/* Public authentication routes */}
    <Route element={<RedirectIfAuthenticated />}>
      <Route path={ROUTES.login} element={<LoginPage />} />
      <Route path={ROUTES.register} element={<RegisterFarmerPage />} />
      <Route path={ROUTES.registerBuyer} element={<RegisterBuyerPage />} />
    </Route>

    <Route path="/" element={<HomeRedirect />} />

    {/* Authenticated application */}
    <Route element={<RequireAuth />}>
      <Route element={<AppShell />}>
        <Route path={ROUTES.dashboard} element={<DashboardRoute />} />
        <Route path={ROUTES.quality} element={<QualityRoute />} />
        <Route path={ROUTES.qualityHistory} element={<QualityHistoryRoute />} />
        <Route path={ROUTES.market} element={<MarketRoute />} />
        <Route path={ROUTES.gradeWise} element={<DecisionRoute />} />
        <Route path={ROUTES.decisionSupport} element={<DecisionRoute />} />
        <Route path={ROUTES.postHarvest} element={<PostHarvestRoute />} />
        <Route path={ROUTES.farmerListings} element={<FarmerListingsRoute />} />
        <Route path={ROUTES.valueAddition} element={<LazyValueAdditionPage />} />
        <Route path={ROUTES.industryConnect} element={<LazyIndustryConnectPage />} />
        <Route
          path={`${ROUTES.industryConnect}/:industryId`}
          element={<LazyIndustryProfilePage />}
        />
        <Route path={ROUTES.procurement} element={<ProcurementRoute />} />
        <Route path={ROUTES.negotiations} element={<LazyNegotiationWorkspacePage />} />

        {/* B2C direct selling is farmer-only; buyers and admins get no catalogue access. */}
        <Route element={<RequireAuth roles={['farmer']} />}>
          <Route path={ROUTES.b2cSelling} element={<LazyB2CSellingPage />} />
        </Route>

        {/* Farmer workspace (contracts live here; buyers use the buyer workspace) */}
        <Route element={<RequireAuth roles={['farmer', 'admin']} />}>
          <Route path={ROUTES.contracts} element={<ContractsRoute />} />
          <Route path={ROUTES.deliveries} element={<DeliveryRoute />} />
        </Route>

        <Route path={ROUTES.settlements} element={<SettlementsRoute />} />
        <Route path={`${ROUTES.settlements}/:code`} element={<SettlementsRoute />} />
        <Route path={ROUTES.notifications} element={<LazyNotificationsPage />} />
        <Route path={ROUTES.reports} element={<LazyReportsPage />} />
        <Route path={ROUTES.profile} element={<LazyProfilePage />} />
        <Route path={ROUTES.settings} element={<LazySettingsPage />} />

        {/* Buyer workspace */}
        <Route element={<RequireAuth roles={['buyer', 'admin']} />}>
          <Route path={ROUTES.buyerDashboard} element={<LazyBuyerDashboardPage />} />
          <Route path={ROUTES.buyerRequirements} element={<LazyBuyerRequirementsPage />} />
          <Route path={ROUTES.buyerOffers} element={<BuyerOffersRoute />} />
          <Route path={ROUTES.buyerContracts} element={<BuyerContractsRoute />} />
          <Route path={ROUTES.buyerDeliveries} element={<BuyerDeliveryRoute />} />
          <Route path={ROUTES.buyerProfile} element={<LazyBuyerProfilePage />} />
          <Route path={ROUTES.buyerListings} element={<BuyerListingsRoute />} />
        </Route>

        {/* Administration */}
        <Route element={<RequireAuth roles={['admin']} />}>
          <Route path={ROUTES.admin} element={<LazyAdminOverviewPage />} />
          <Route path={ROUTES.adminUsers} element={<LazyAdminUsersPage />} />
          <Route path={ROUTES.adminBuyers} element={<LazyAdminBuyersPage />} />
          <Route path={ROUTES.adminCrops} element={<LazyAdminCropsPage />} />
          <Route path={ROUTES.adminMarket} element={<LazyAdminMarketPage />} />
          <Route path={ROUTES.adminAudit} element={<LazyAdminAuditPage />} />
        </Route>
      </Route>
    </Route>

    <Route path="*" element={<NotFoundPage />} />
  </Routes>
);

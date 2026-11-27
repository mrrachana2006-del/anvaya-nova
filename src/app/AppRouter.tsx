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

import { LoginPage } from '../pages/auth/LoginPage';
import { RegisterFarmerPage } from '../pages/auth/RegisterFarmerPage';
import { RegisterBuyerPage } from '../pages/auth/RegisterBuyerPage';

import { FarmerDashboardPage } from '../pages/FarmerDashboardPage';
import { TomatoQualityAnalyzerPage } from '../pages/TomatoQualityAnalyzerPage';
import { QualityHistoryPage } from '../pages/QualityHistoryPage';
import { MandiMarketAnalysisPage } from '../pages/MandiMarketAnalysisPage';
import { FarmerDecisionSupportPage } from '../pages/FarmerDecisionSupportPage';
import { MultiBuyerProcurementPage } from '../pages/MultiBuyerProcurementPage';
import { SettlementSlipPage } from '../pages/SettlementSlipPage';
import { PostHarvestManagementPage } from '../pages/PostHarvestManagementPage';
import { AdminBuyersPage } from '../pages/AdminBuyersPage';
import { FarmerListingsPage } from '../pages/FarmerListingsPage';
import { BuyerListingsPage } from '../pages/BuyerListingsPage';
import { BuyerOffersPage } from '../pages/BuyerOffersPage';
import { ContractWorkspacePage } from '../pages/ContractWorkspacePage';
import { DeliveryWorkspacePage } from '../pages/DeliveryWorkspacePage';
import { IndustryConnectPage } from '../pages/IndustryConnectPage';
import { IndustryProfilePage } from '../pages/IndustryProfilePage';
import { B2CSellingPage } from '../pages/B2CSellingPage';

import { SettingsPage } from '../pages/SettingsPage';
import { ProfilePage } from '../pages/ProfilePage';
import {
  AdminAuditPage,
  AdminCropsPage,
  AdminMarketPage,
  AdminOverviewPage,
  AdminUsersPage,
  BuyerDashboardPage,
  BuyerProfilePage,
  BuyerRequirementsPage,
  ReportsPage,
} from '../pages/planned';
import { ValueAdditionPage } from '../pages/ValueAdditionPage';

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
    <FarmerDashboardPage
      currentLot={currentLot}
      onNavigate={onNavigate}
      onOpenLotModal={openLotModal}
    />
  );
};

const QualityRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <TomatoQualityAnalyzerPage onNavigate={onNavigate} />;
};

const QualityHistoryRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <QualityHistoryPage onNavigate={onNavigate} />;
};

const MarketRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <MandiMarketAnalysisPage onNavigate={onNavigate} />;
};

const DecisionRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <FarmerDecisionSupportPage onNavigate={onNavigate} />;
};

const ProcurementRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <MultiBuyerProcurementPage onNavigate={onNavigate} />;
};

const SettlementsRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <SettlementSlipPage onNavigate={onNavigate} />;
};

const PostHarvestRoute: React.FC = () => {
  const { currentLot, onNavigate } = usePageProps();
  return <PostHarvestManagementPage currentLot={currentLot} onNavigate={onNavigate} />;
};

const FarmerListingsRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <FarmerListingsPage onNavigate={onNavigate} />;
};

const BuyerListingsRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <BuyerListingsPage onNavigate={onNavigate} />;
};

const BuyerOffersRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <BuyerOffersPage onNavigate={onNavigate} />;
};

const ContractsRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <ContractWorkspacePage role="farmer" onNavigate={onNavigate} />;
};

const BuyerContractsRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <ContractWorkspacePage role="buyer" onNavigate={onNavigate} />;
};

const DeliveryRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <DeliveryWorkspacePage role="farmer" onNavigate={onNavigate} />;
};

const BuyerDeliveryRoute: React.FC = () => {
  const { onNavigate } = usePageProps();
  return <DeliveryWorkspacePage role="buyer" onNavigate={onNavigate} />;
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
        <Route path={ROUTES.valueAddition} element={<ValueAdditionPage />} />
        <Route path={ROUTES.industryConnect} element={<IndustryConnectPage />} />
        <Route path={`${ROUTES.industryConnect}/:industryId`} element={<IndustryProfilePage />} />
        <Route path={ROUTES.procurement} element={<ProcurementRoute />} />

        {/* B2C direct selling is farmer-only; buyers and admins get no catalogue access. */}
        <Route element={<RequireAuth roles={['farmer']} />}>
          <Route path={ROUTES.b2cSelling} element={<B2CSellingPage />} />
        </Route>

        {/* Farmer workspace (contracts live here; buyers use the buyer workspace) */}
        <Route element={<RequireAuth roles={['farmer', 'admin']} />}>
          <Route path={ROUTES.contracts} element={<ContractsRoute />} />
          <Route path={ROUTES.deliveries} element={<DeliveryRoute />} />
        </Route>

        <Route path={ROUTES.settlements} element={<SettlementsRoute />} />
        <Route path={`${ROUTES.settlements}/:code`} element={<SettlementsRoute />} />
        <Route path={ROUTES.reports} element={<ReportsPage />} />
        <Route path={ROUTES.profile} element={<ProfilePage />} />
        <Route path={ROUTES.settings} element={<SettingsPage />} />

        {/* Buyer workspace */}
        <Route element={<RequireAuth roles={['buyer', 'admin']} />}>
          <Route path={ROUTES.buyerDashboard} element={<BuyerDashboardPage />} />
          <Route path={ROUTES.buyerRequirements} element={<BuyerRequirementsPage />} />
          <Route path={ROUTES.buyerOffers} element={<BuyerOffersRoute />} />
          <Route path={ROUTES.buyerContracts} element={<BuyerContractsRoute />} />
          <Route path={ROUTES.buyerDeliveries} element={<BuyerDeliveryRoute />} />
          <Route path={ROUTES.buyerProfile} element={<BuyerProfilePage />} />
          <Route path={ROUTES.buyerListings} element={<BuyerListingsRoute />} />
        </Route>

        {/* Administration */}
        <Route element={<RequireAuth roles={['admin']} />}>
          <Route path={ROUTES.admin} element={<AdminOverviewPage />} />
          <Route path={ROUTES.adminUsers} element={<AdminUsersPage />} />
          <Route path={ROUTES.adminBuyers} element={<AdminBuyersPage />} />
          <Route path={ROUTES.adminCrops} element={<AdminCropsPage />} />
          <Route path={ROUTES.adminMarket} element={<AdminMarketPage />} />
          <Route path={ROUTES.adminAudit} element={<AdminAuditPage />} />
        </Route>
      </Route>
    </Route>

    <Route path="*" element={<NotFoundPage />} />
  </Routes>
);

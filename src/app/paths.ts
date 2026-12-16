/**
 * Single source of truth for every URL in ANVAYA NOVA.
 *
 * Components never write string literals for routes: they use `ROUTES` or `PAGE_PATHS`. That keeps
 * the sidebar, mobile drawer, in-page buttons and browser back/forward in agreement.
 */
import { PageId } from '../data/types';

export const ROUTES = {
  login: '/login',
  register: '/register',
  registerBuyer: '/register/buyer',

  dashboard: '/dashboard',
  quality: '/quality',
  qualityHistory: '/quality/history',
  market: '/market',
  gradeWise: '/grade-wise',
  decisionSupport: '/decision-support',
  postHarvest: '/post-harvest',
  valueAddition: '/value-addition',
  industryConnect: '/industry-connect',
  industryProfile: (industryId: number | string) => `/industry-connect/${industryId}`,
  b2cSelling: '/b2c-selling',
  procurement: '/procurement',
  negotiations: '/negotiations',
  contracts: '/contracts',
  deliveries: '/deliveries',
  settlements: '/settlements',
  settlementDetail: (code: string) => `/settlements/${encodeURIComponent(code)}`,
  reports: '/reports',
  profile: '/profile',
  settings: '/settings',
  notifications: '/notifications',

  farmerListings: '/farmer/listings',
  buyerListings: '/buyer/listings',

  buyerDashboard: '/buyer/dashboard',
  buyerRequirements: '/buyer/requirements',
  buyerOffers: '/buyer/offers',
  buyerContracts: '/buyer/contracts',
  buyerDeliveries: '/buyer/deliveries',
  buyerProfile: '/buyer/profile',

  admin: '/admin',
  adminUsers: '/admin/users',
  adminBuyers: '/admin/buyers',
  adminCrops: '/admin/crops',
  adminMarket: '/admin/market',
  adminAudit: '/admin/audit',
} as const;

/** Legacy `PageId` → route. Existing pages still call `onNavigate('mandi-analysis')`. */
export const PAGE_PATHS: Record<PageId, string> = {
  dashboard: ROUTES.dashboard,
  'quality-analyzer': ROUTES.quality,
  'quality-history': ROUTES.qualityHistory,
  'mandi-analysis': ROUTES.market,
  'grade-wise': ROUTES.gradeWise,
  'decision-support': ROUTES.decisionSupport,
  'post-harvest': ROUTES.postHarvest,
  'value-addition': ROUTES.valueAddition,
  'industry-connect': ROUTES.industryConnect,
  'b2c-selling': ROUTES.b2cSelling,
  procurement: ROUTES.procurement,
  negotiations: ROUTES.negotiations,
  contracts: ROUTES.contracts,
  deliveries: ROUTES.deliveries,
  'settlement-slip': ROUTES.settlements,
  reports: ROUTES.reports,
  profile: ROUTES.profile,
  settings: ROUTES.settings,
  admin: ROUTES.admin,
  'admin-users': ROUTES.adminUsers,
  'admin-buyers': ROUTES.adminBuyers,
  'admin-crops': ROUTES.adminCrops,
  'admin-market': ROUTES.adminMarket,
  'admin-audit': ROUTES.adminAudit,
  'buyer-dashboard': ROUTES.buyerDashboard,
  'buyer-requirements': ROUTES.buyerRequirements,
  'buyer-offers': ROUTES.buyerOffers,
  'buyer-contracts': ROUTES.buyerContracts,
  'buyer-deliveries': ROUTES.buyerDeliveries,
  'buyer-profile': ROUTES.buyerProfile,
  'farmer-listings': ROUTES.farmerListings,
  'buyer-listings': ROUTES.buyerListings,
};

/** Longest-prefix match so `/settlements/STL-001` still highlights "Settlements". */
const PATH_TO_PAGE: Array<[string, PageId]> = [
  [ROUTES.adminUsers, 'admin-users'],
  [ROUTES.adminBuyers, 'admin-buyers'],
  [ROUTES.adminCrops, 'admin-crops'],
  [ROUTES.adminMarket, 'admin-market'],
  [ROUTES.adminAudit, 'admin-audit'],
  [ROUTES.settlements, 'settlement-slip'],
  [ROUTES.buyerDashboard, 'buyer-dashboard'],
  [ROUTES.buyerRequirements, 'buyer-requirements'],
  [ROUTES.buyerOffers, 'buyer-offers'],
  [ROUTES.buyerContracts, 'buyer-contracts'],
  [ROUTES.buyerDeliveries, 'buyer-deliveries'],
  [ROUTES.buyerProfile, 'buyer-profile'],
  [ROUTES.farmerListings, 'farmer-listings'],
  [ROUTES.buyerListings, 'buyer-listings'],
  [ROUTES.dashboard, 'dashboard'],
  [ROUTES.quality, 'quality-analyzer'],
  [ROUTES.qualityHistory, 'quality-history'],
  [ROUTES.market, 'mandi-analysis'],
  [ROUTES.gradeWise, 'grade-wise'],
  [ROUTES.decisionSupport, 'decision-support'],
  [ROUTES.postHarvest, 'post-harvest'],
  [ROUTES.valueAddition, 'value-addition'],
  [ROUTES.industryConnect, 'industry-connect'],
  [ROUTES.b2cSelling, 'b2c-selling'],
  [ROUTES.procurement, 'procurement'],
  [ROUTES.negotiations, 'negotiations'],
  [ROUTES.contracts, 'contracts'],
  [ROUTES.deliveries, 'deliveries'],
  [ROUTES.reports, 'reports'],
  [ROUTES.profile, 'profile'],
  [ROUTES.settings, 'settings'],
  [ROUTES.admin, 'admin'],
];

export function pageIdFromPath(pathname: string): PageId {
  const clean = pathname.replace(/\/+$/, '') || '/';
  const match = PATH_TO_PAGE.find(
    ([path]) => clean === path || clean.startsWith(`${path}/`),
  );
  return match ? match[1] : 'dashboard';
}

export type UserRole = 'farmer' | 'buyer' | 'admin';

/** Where each role lands after signing in (or when hitting `/`). */
export const HOME_BY_ROLE: Record<UserRole, string> = {
  farmer: ROUTES.dashboard,
  buyer: ROUTES.buyerDashboard,
  admin: ROUTES.admin,
};

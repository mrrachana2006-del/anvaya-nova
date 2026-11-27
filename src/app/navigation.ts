/**
 * Role-aware navigation model.
 *
 * One list per role, consumed by the desktop sidebar, the mobile drawer and (for the first four
 * items) the mobile bottom bar. Adding a route here makes it reachable everywhere at once.
 */
import type { LucideIcon } from 'lucide-react';
import {
  Archive,
  BarChart3,
  ClipboardList,
  FileText,
  Handshake,
  LayoutDashboard,
  Lightbulb,
  LineChart,
  ListChecks,
  Package,
  Scan,
  Settings,
  ShieldCheck,
  ShoppingBasket,
  Sliders,
  Sprout,
  Store,
  Users,
  Warehouse,
  Wallet,
  FlaskConical,
} from 'lucide-react';
import { PageId } from '../data/types';
import { UserRole } from './paths';

export interface NavItem {
  id: PageId;
  label: string;
  icon: LucideIcon;
  /** Short, honest status chip. Never a fabricated count. */
  badge?: { text: string; tone: 'live' | 'neutral' | 'warn' };
  /** Optional grouping label rendered above the item. */
  section?: string;
}

export const FARMER_NAV: NavItem[] = [
  // Plain-language groups: a farmer should be able to guess where to tap without training.
  { id: 'dashboard', label: 'Home', icon: LayoutDashboard, section: 'Start here' },
  { id: 'quality-analyzer', label: 'Check quality', icon: Scan, section: 'Start here' },
  { id: 'mandi-analysis', label: 'Mandi prices', icon: Store, section: 'Start here' },
  { id: 'grade-wise', label: 'Grade-wise rates', icon: LineChart, section: 'Start here' },
  { id: 'decision-support', label: 'What to do?', icon: Lightbulb, section: 'Start here' },
  { id: 'industry-connect', label: 'Find buyers', icon: Handshake, section: 'Sell my produce' },
  { id: 'farmer-listings', label: 'My produce listings', icon: Package, section: 'Sell my produce' },
  { id: 'b2c-selling', label: 'Sell direct', icon: ShoppingBasket, section: 'Sell my produce' },
  { id: 'procurement', label: 'My offers', icon: ClipboardList, section: 'Sell my produce' },
  { id: 'contracts', label: 'Contracts', icon: Package, section: 'Sell my produce' },
  { id: 'deliveries', label: 'Deliveries', icon: Package, section: 'Sell my produce' },
  { id: 'settlement-slip', label: 'Payments', icon: Wallet, section: 'Sell my produce' },
  { id: 'post-harvest', label: 'Storage & transport', icon: Warehouse, section: 'Store & add value' },
  { id: 'value-addition', label: 'Processing ideas', icon: FlaskConical, section: 'Store & add value' },
  { id: 'quality-history', label: 'Saved scans', icon: FileText, section: 'Store & add value' },
  { id: 'reports', label: 'Reports', icon: FileText, section: 'Store & add value' },
  { id: 'profile', label: 'My farm', icon: Sprout, section: 'Account' },
  { id: 'settings', label: 'Settings', icon: Settings, section: 'Account' },
];

export const BUYER_NAV: NavItem[] = [
  { id: 'buyer-dashboard', label: 'Buyer Dashboard', icon: LayoutDashboard },
  { id: 'buyer-requirements', label: 'Requirements', icon: ListChecks },
  { id: 'buyer-offers', label: 'Offers', icon: Handshake },
  { id: 'buyer-contracts', label: 'Contracts', icon: Package },
  { id: 'buyer-deliveries', label: 'Deliveries', icon: Package },
  { id: 'buyer-listings', label: 'Explore produce', icon: Store },
  { id: 'settlement-slip', label: 'Settlements', icon: Wallet },
  { id: 'buyer-profile', label: 'Organization', icon: Users },
  { id: 'settings', label: 'Settings & Language', icon: Settings },
];

export const ADMIN_NAV: NavItem[] = [
  { id: 'admin', label: 'Platform Overview', icon: Sliders },
  { id: 'admin-users', label: 'Users', icon: Users },
  { id: 'admin-buyers', label: 'Buyer Approvals', icon: ShieldCheck },
  { id: 'admin-crops', label: 'Crops & Standards', icon: Sprout },
  { id: 'admin-market', label: 'Market Sources', icon: BarChart3 },
  { id: 'admin-audit', label: 'Audit Log', icon: FileText },
  { id: 'reports', label: 'Reports', icon: Archive },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export function navForRole(role: UserRole | null | undefined): NavItem[] {
  if (role === 'buyer') return BUYER_NAV;
  if (role === 'admin') return ADMIN_NAV;
  return FARMER_NAV;
}

/** The mobile bottom bar only fits four destinations. */
export const MOBILE_PRIMARY_IDS: Record<UserRole, PageId[]> = {
  farmer: ['dashboard', 'quality-analyzer', 'mandi-analysis', 'decision-support'],
  buyer: ['buyer-dashboard', 'buyer-requirements', 'buyer-offers', 'buyer-listings'],
  admin: ['admin', 'admin-users', 'admin-buyers', 'admin-market'],
};

export const BADGE_TONES: Record<NonNullable<NavItem['badge']>['tone'], string> = {
  live: 'bg-[#CFF4DD] text-[#0A572F]',
  neutral: 'bg-[#DFF1E7] text-[#2C5F46]',
  warn: 'bg-[#FEF3C7] text-[#92400E]',
};

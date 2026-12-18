import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bell,
  Calendar,
  ChevronDown,
  Layers,
  Monitor,
  Search,
  Settings,
  Smartphone,
  Tablet,
  UserRound,
} from 'lucide-react';
import { AVAILABLE_LOTS } from '../../data/mockData';
import { LotInfo } from '../../data/types';
import { getHealth, HealthResponse } from '../../services/api';
import { useAuth } from '../../lib/auth';
import { initials, relativeTime } from '../../lib/format';
import { useNotifications } from '../../lib/notifications';
import { navForRole } from '../../app/navigation';
import { ROUTES } from '../../app/paths';
import { ProvenanceBadge } from '../ui';

interface TopNavProps {
  currentLot: LotInfo;
  onSelectLot: (lot: LotInfo) => void;
  onToggleSideRail: () => void;
  sideRailOpen: boolean;
  sideRailCollapsed?: boolean;
  onToggleSideRailCollapsed?: () => void;
}

export const TopNav: React.FC<TopNavProps> = ({
  currentLot,
  onSelectLot,
  onToggleSideRail,
  sideRailOpen,
}) => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const {
    items: notifications,
    unreadCount,
    loading: notificationsLoading,
    error: notificationsError,
    markRead,
    markAllRead,
  } = useNotifications();

  const [showLotDropdown, setShowLotDropdown] = useState(false);
  const [showNotifDropdown, setShowNotifDropdown] = useState(false);
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchOpen, setSearchOpen] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [isBackendConnected, setIsBackendConnected] = useState<boolean | null>(null);
  const searchRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let mounted = true;
    getHealth()
      .then((data) => {
        if (mounted) {
          setHealth(data);
          setIsBackendConnected(data.status === 'healthy');
        }
      })
      .catch(() => {
        if (mounted) setIsBackendConnected(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  // Close dropdowns when clicking elsewhere
  useEffect(() => {
    const handler = (event: MouseEvent) => {
      if (searchRef.current && !searchRef.current.contains(event.target as Node)) {
        setSearchOpen(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const destinations = useMemo(
    () => navForRole(user?.role).map((item) => ({ label: item.label, route: item.id })),
    [user?.role],
  );

  const searchResults = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return [];
    return destinations.filter((item) => item.label.toLowerCase().includes(query)).slice(0, 6);
  }, [searchQuery, destinations]);

  const goTo = (id: (typeof destinations)[number]['route']) => {
    navigate(`/${id === 'settlement-slip' ? 'settlements' : id}`);
    setSearchQuery('');
    setSearchOpen(false);
  };

  // Primary section tabs for the top nav
  const primarySections = useMemo(() => {
    const nav = navForRole(user?.role);
    // Group by section, take first item of each section as primary tab
    const sections: { id: string; label: string; icon: React.ElementType }[] = [];
    let seenSections = new Set<string>();
    nav.forEach((item) => {
      if (item.section && !seenSections.has(item.section)) {
        seenSections.add(item.section);
        sections.push({ id: item.id, label: item.section, icon: item.icon });
      }
    });
    // If no sections, use first 4 items
    if (sections.length === 0) {
      return nav.slice(0, 4).map((item) => ({ id: item.id, label: item.label, icon: item.icon }));
    }
    return sections;
  }, [user?.role]);

  return (
    <header className="sticky top-0 z-40 h-14 border-b border-slate-200 bg-white px-4 md:px-6 flex items-center justify-between gap-4">
      {/* Left: Hamburger + Product Mark + Primary Section Tabs */}
      <div className="flex items-center gap-3 flex-1 min-w-0">
        {/* Hamburger button for side rail */}
        <button
          onClick={onToggleSideRail}
          className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-700 transition-colors lg:hidden"
          aria-label={sideRailOpen ? 'Close navigation' : 'Open navigation'}
          aria-expanded={sideRailOpen}
        >
          <Layers className="h-5 w-5 stroke-[2.5]" />
        </button>

        {/* Product Mark */}
        <div className="flex items-center gap-2 shrink-0">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#4338CA] text-white">
            <span className="text-xs font-extrabold tracking-tight">AN</span>
          </div>
          <div className="hidden sm:block">
            <h1 className="text-sm font-extrabold tracking-tight text-slate-900">ANVAYA NOVA</h1>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">AgriTech Platform</p>
          </div>
        </div>

        {/* Primary Section Tabs */}
        <nav className="hidden md:flex items-center gap-1 ml-2 border-l border-slate-200 pl-2" aria-label="Primary sections">
          {primarySections.map((section) => (
            <button
              key={section.id}
              onClick={() => navigate(`/${section.id}`)}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-500 hover:text-slate-700 hover:bg-slate-50 transition-colors whitespace-nowrap"
              title={section.label}
            >
              <section.icon className="h-3.5 w-3.5" aria-hidden />
              <span>{section.label}</span>
            </button>
          ))}
        </nav>
      </div>

      {/* Center: Global Search */}
      <div ref={searchRef} className="relative max-w-xl flex-1 mx-4 md:mx-8 hidden lg:block">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
        <input
          type="search"
          value={searchQuery}
          onChange={(event) => {
            setSearchQuery(event.target.value);
            setSearchOpen(true);
          }}
          onFocus={() => setSearchOpen(true)}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && searchResults[0]) goTo(searchResults[0].route);
            if (event.key === 'Escape') setSearchOpen(false);
          }}
          placeholder="Search pages, markets, buyers…"
          aria-label="Search"
          className="w-full h-9 rounded-lg border border-slate-200 bg-slate-50 py-0 pl-10 pr-4 text-xs text-slate-900 placeholder-slate-400 transition-colors focus:border-[#4338CA] focus:bg-white focus:outline-none focus:ring-1 focus:ring-[#4338CA]"
        />
        {searchOpen && searchQuery.trim() && (
          <div className="absolute left-0 right-0 top-full z-50 mt-1.5 overflow-hidden rounded-lg border border-slate-200 bg-white py-1 shadow-lg">
            {searchResults.length === 0 ? (
              <p className="px-4 py-3 text-[11px] text-slate-500">No matching page.</p>
            ) : (
              searchResults.map((result) => (
                <button
                  key={result.route}
                  onClick={() => goTo(result.route)}
                  className="flex w-full items-center gap-2.5 px-4 py-2.5 text-left text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50"
                >
                  <Layers className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                  {result.label}
                </button>
              ))
            )}
          </div>
        )}
      </div>

      {/* Right Controls */}
      <div className="flex items-center gap-2 shrink-0">
        {/* Active Lot Selector */}
        <div className="relative hidden sm:block">
          <button
            onClick={() => setShowLotDropdown(!showLotDropdown)}
            aria-expanded={showLotDropdown}
            className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-left transition-colors hover:border-slate-300"
          >
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
              <Calendar className="h-3.5 w-3.5" aria-hidden />
            </div>
            <div className="hidden sm:block">
              <div className="text-[10px] font-medium leading-none text-slate-500">Active Lot</div>
              <div className="max-w-[160px] truncate text-xs font-semibold text-slate-900">
                {currentLot.name}
              </div>
            </div>
            {currentLot.id === 'DEMO' && (
              <ProvenanceBadge provenance="DEMONSTRATION" size="xs" hideTooltip />
            )}
            <ChevronDown className="ml-1 h-3.5 w-3.5 text-slate-400" aria-hidden />
          </button>

          {showLotDropdown && (
            <div className="absolute right-0 z-50 mt-1.5 w-64 rounded-lg border border-slate-200 bg-white py-1.5 shadow-lg">
              <div className="flex items-center justify-between border-b border-slate-100 px-3 py-2 text-xs text-slate-500">
                <span className="font-semibold">Switch Active Lot</span>
                <span className="text-[10px]">{AVAILABLE_LOTS.length} lots</span>
              </div>
              <div className="py-1">
                {AVAILABLE_LOTS.map((lot) => (
                  <button
                    key={lot.id}
                    onClick={() => {
                      onSelectLot(lot);
                      setShowLotDropdown(false);
                    }}
                    className={`flex w-full items-center justify-between px-3 py-2 text-left text-xs transition-colors hover:bg-slate-50 ${
                      currentLot.id === lot.id ? 'bg-slate-50 font-semibold' : ''
                    }`}
                  >
                    <div>
                      <div className="font-medium text-slate-900">{lot.name}</div>
                      <div className="text-[10px] text-slate-500">
                        {lot.weightKg.toLocaleString()} kg • {lot.location}
                      </div>
                    </div>
                    {currentLot.id === lot.id && (
                      <span className="h-2 w-2 rounded-full bg-[#4338CA]" aria-label="Selected" />
                    )}
                  </button>
                ))}
              </div>
              <p className="border-t border-slate-100 px-3 pb-1 pt-1.5 text-[10px] leading-relaxed text-slate-500">
                Lot switching changes the batch shown on farmer pages. It does not alter stored analyses.
              </p>
            </div>
          )}
        </div>

        {/* API Status Pill */}
        <div
          className={`hidden items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold sm:flex ${
            isBackendConnected
              ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
              : isBackendConnected === false
              ? 'border-amber-200 bg-amber-50 text-amber-700'
              : 'border-slate-200 bg-slate-100 text-slate-500'
          }`}
          title={
            isBackendConnected
              ? `API connected${health?.version ? ` · ${health.version}` : ''}`
              : 'The API is not reachable. Pages that need server data will show an offline message.'
          }
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              isBackendConnected
                ? 'animate-pulse bg-emerald-600'
                : isBackendConnected === false
                ? 'bg-amber-600'
                : 'bg-slate-400'
            }`}
            aria-hidden
          />
          <span>
            {isBackendConnected
              ? `API online${health?.version ? ` · ${health.version}` : ''}`
              : isBackendConnected === false
              ? 'API offline'
              : 'Checking API…'}
          </span>
        </div>

        {/* Notifications */}
        <div className="relative">
          <button
            onClick={() => setShowNotifDropdown(!showNotifDropdown)}
            className="relative rounded-lg border border-slate-200 bg-white p-2 text-slate-500 transition-colors hover:bg-slate-50 hover:text-slate-700"
            title={unreadCount > 0 ? `${unreadCount} unread notifications` : 'Notifications'}
            aria-label={unreadCount > 0 ? `Notifications, ${unreadCount} unread` : 'Notifications'}
            aria-expanded={showNotifDropdown}
          >
            <Bell className="h-4 w-4" aria-hidden />
            {unreadCount > 0 && (
              <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full border border-white bg-rose-600 px-1 text-[9px] font-bold leading-none text-white">
                {unreadCount > 9 ? '9+' : unreadCount}
              </span>
            )}
          </button>

          {showNotifDropdown && (
            <div className="absolute right-0 z-50 mt-1.5 w-80 overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg">
              <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
                <span className="text-xs font-semibold text-slate-900">Notifications</span>
                <span className="text-[10.5px] font-semibold text-slate-500">
                  {unreadCount > 0 ? `${unreadCount} unread` : 'All caught up'}
                </span>
              </div>

              {notificationsLoading && notifications.length === 0 ? (
                <p className="px-4 py-6 text-center text-xs text-slate-500">Loading notifications…</p>
              ) : notificationsError ? (
                <div className="px-4 py-5 text-center">
                  <p className="text-xs font-bold text-amber-700">Notifications unavailable</p>
                  <p className="mt-1 text-[11px] leading-relaxed text-amber-600">{notificationsError}</p>
                </div>
              ) : notifications.length === 0 ? (
                <div className="px-4 py-6 text-center">
                  <p className="text-xs font-bold text-slate-700">No notifications yet</p>
                  <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                    Activity on your enquiries, negotiations and agreements will appear here.
                  </p>
                </div>
              ) : (
                <div className="max-h-80 divide-y divide-slate-100 overflow-y-auto">
                  {notifications.slice(0, 5).map((item) => (
                    <button
                      key={item.id}
                      onClick={() => {
                        void markRead(item.id).catch(() => {});
                        setShowNotifDropdown(false);
                        if (item.link) navigate(item.link);
                      }}
                      className="flex w-full items-start gap-2.5 px-4 py-3 text-left transition-colors hover:bg-slate-50"
                    >
                      <span
                        className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
                          item.is_read ? 'bg-slate-300' : 'bg-emerald-600'
                        }`}
                        aria-hidden
                      />
                      <span className="min-w-0 flex-1">
                        <span className="flex items-baseline justify-between gap-2">
                          <span
                            className={`truncate text-xs ${
                              item.is_read ? 'font-semibold text-slate-600' : 'font-bold text-slate-900'
                            }`}
                          >
                            {item.title}
                          </span>
                          <span className="shrink-0 text-[10px] text-slate-400">
                            {relativeTime(item.created_at)}
                          </span>
                        </span>
                        {item.message && (
                          <span className="mt-0.5 block text-[11px] leading-relaxed text-slate-500">
                            {item.message}
                          </span>
                        )}
                      </span>
                    </button>
                  ))}
                </div>
              )}

              <div className="flex items-center justify-between border-t border-slate-100 px-3 py-2">
                <button
                  onClick={() => void markAllRead().catch(() => {})}
                  disabled={unreadCount === 0}
                  className="rounded-lg px-2 py-1 text-[11px] font-semibold text-[#4338CA] transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:text-slate-300"
                >
                  Mark all read
                </button>
                <button
                  onClick={() => {
                    setShowNotifDropdown(false);
                    navigate(ROUTES.notifications);
                  }}
                  className="rounded-lg px-2 py-1 text-[11px] font-semibold text-[#4338CA] transition-colors hover:bg-slate-50"
                >
                  View all notifications
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Settings */}
        <button
          onClick={() => navigate(ROUTES.settings)}
          className="rounded-lg border border-slate-200 bg-white p-2 text-slate-500 transition-colors hover:bg-slate-50 hover:text-slate-700"
          title="Settings"
          aria-label="Settings"
        >
          <Settings className="h-4 w-4" aria-hidden />
        </button>

        {/* User menu */}
        <div className="relative">
          <button
            onClick={() => setShowUserMenu(!showUserMenu)}
            className="flex items-center gap-2 pl-1"
            aria-label="Account menu"
            aria-expanded={showUserMenu}
          >
            <span className="flex h-8 w-8 items-center justify-center rounded-full border border-slate-200 bg-[#4338CA] text-[10.5px] font-bold text-white">
              {initials(user?.full_name)}
            </span>
          </button>
          {showUserMenu && (
            <div className="absolute right-0 z-50 mt-1.5 w-48 rounded-lg border border-slate-200 bg-white py-1 shadow-lg">
              <div className="border-b border-slate-100 px-4 py-2.5">
                <p className="truncate text-xs font-semibold text-slate-900">{user?.full_name}</p>
                <p className="truncate text-[10.5px] text-slate-500">{user?.email}</p>
              </div>
              <button
                onClick={() => {
                  navigate(user?.role === 'buyer' ? ROUTES.buyerProfile : ROUTES.profile);
                  setShowUserMenu(false);
                }}
                className="flex w-full items-center gap-2 px-4 py-2 text-left text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <UserRound className="h-3.5 w-3.5" aria-hidden />
                View profile
              </button>
              <button
                onClick={() => {
                  navigate(ROUTES.settings);
                  setShowUserMenu(false);
                }}
                className="flex w-full items-center gap-2 px-4 py-2 text-left text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <Settings className="h-3.5 w-3.5" aria-hidden />
                Settings
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};
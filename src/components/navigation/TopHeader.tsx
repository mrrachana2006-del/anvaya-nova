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

interface TopHeaderProps {
  currentLot: LotInfo;
  onSelectLot: (lot: LotInfo) => void;
  viewportMode: 'desktop' | 'tablet' | 'mobile';
  onChangeViewport: (mode: 'desktop' | 'tablet' | 'mobile') => void;
}

export const TopHeader: React.FC<TopHeaderProps> = ({
  currentLot,
  onSelectLot,
  viewportMode,
  onChangeViewport,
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

  // Close the search results when the user clicks elsewhere.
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

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-[#D8E6DD] bg-[#F3F8F4] px-6">
      {/* Search */}
      <div ref={searchRef} className="relative max-w-md flex-1">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#5A7A6A]" aria-hidden />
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
          placeholder="Search: quality, prices, buyers…"
          aria-label="Search pages"
          className="w-full rounded-xl border border-[#D1E2D6] bg-white py-2 pl-10 pr-4 text-xs text-[#0F3522] placeholder-[#7E998B] transition-all focus:border-[#10B981] focus:outline-none focus:ring-1 focus:ring-[#10B981]"
        />
        {searchOpen && searchQuery.trim() && (
          <div className="absolute left-0 right-0 top-full z-50 mt-2 overflow-hidden rounded-2xl border border-[#D5E5DA] bg-white py-1 shadow-lg">
            {searchResults.length === 0 ? (
              <p className="px-4 py-3 text-[11px] text-[#64806F]">No matching page.</p>
            ) : (
              searchResults.map((result) => (
                <button
                  key={result.route}
                  onClick={() => goTo(result.route)}
                  className="flex w-full items-center gap-2.5 px-4 py-2.5 text-left text-xs font-semibold text-[#204836] transition-colors hover:bg-[#F2F8F4]"
                >
                  <Layers className="h-3.5 w-3.5 text-[#4F8B68]" aria-hidden />
                  {result.label}
                </button>
              ))
            )}
          </div>
        )}
      </div>

      {/* Right Controls */}
      <div className="flex items-center gap-3">
        {/* Preview mode switcher (design verification aid, admin only) */}
        {user?.role === 'admin' && (
          <div className="mr-1 hidden items-center rounded-xl border border-[#CFE1D5] bg-[#E4EEE7] p-1 lg:flex">
            {([
              ['desktop', Monitor, 'Desktop'],
              ['tablet', Tablet, 'Tablet'],
              ['mobile', Smartphone, 'Mobile'],
            ] as const).map(([mode, Icon, label]) => (
              <button
                key={mode}
                onClick={() => onChangeViewport(mode)}
                className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-semibold transition-all ${
                  viewportMode === mode
                    ? 'bg-white text-[#0B3D23] shadow-xs'
                    : 'text-[#486C59] hover:text-[#0B3D23]'
                }`}
                title={`${label} preview`}
                aria-pressed={viewportMode === mode}
              >
                <Icon className="h-3.5 w-3.5" aria-hidden />
                <span>{label}</span>
              </button>
            ))}
          </div>
        )}

        {/* Active Lot */}
        <div className="relative">
          <button
            onClick={() => setShowLotDropdown(!showLotDropdown)}
            aria-expanded={showLotDropdown}
            className="flex items-center gap-2.5 rounded-xl border border-[#D1E2D6] bg-white px-3.5 py-1.5 text-left transition-all hover:border-[#10B981]"
          >
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#E7F6ED] text-[#10703B]">
              <Calendar className="h-3.5 w-3.5" aria-hidden />
            </div>
            <div>
              <div className="text-[10px] font-medium leading-none text-[#638473]">Active Lot</div>
              <div className="max-w-[170px] truncate text-xs font-bold text-[#0D3823]">
                {currentLot.name}
              </div>
            </div>
            <ChevronDown className="ml-1 h-3.5 w-3.5 text-[#5F806F]" aria-hidden />
          </button>

          {showLotDropdown && (
            <div className="absolute right-0 z-50 mt-2 w-72 rounded-2xl border border-[#D5E5DA] bg-white py-2 shadow-lg">
              <div className="flex items-center justify-between border-b border-[#E7F0EA] px-3.5 py-2 text-xs text-[#527060]">
                <span className="font-semibold">Switch Active Lot</span>
                <span className="text-[10.5px]">{AVAILABLE_LOTS.length} lots</span>
              </div>
              <div className="py-1">
                {AVAILABLE_LOTS.map((lot) => (
                  <button
                    key={lot.id}
                    onClick={() => {
                      onSelectLot(lot);
                      setShowLotDropdown(false);
                    }}
                    className={`flex w-full items-center justify-between px-3.5 py-2.5 text-left transition-colors hover:bg-[#F2F8F4] ${
                      currentLot.id === lot.id ? 'bg-[#EAF6EF] font-bold' : ''
                    }`}
                  >
                    <div>
                      <div className="text-xs font-semibold text-[#0D3823]">{lot.name}</div>
                      <div className="text-[10.5px] text-[#608070]">
                        {lot.weightKg.toLocaleString()} kg • {lot.location}
                      </div>
                    </div>
                    {currentLot.id === lot.id && (
                      <span className="h-2 w-2 rounded-full bg-[#10B981]" aria-label="Selected" />
                    )}
                  </button>
                ))}
              </div>
              <p className="border-t border-[#E7F0EA] px-3.5 pb-1 pt-2 text-[10px] leading-relaxed text-[#7C9588]">
                Lot switching changes the batch shown on farmer pages. It does not alter stored
                analyses.
              </p>
            </div>
          )}
        </div>

        {/* Backend status */}
        <div
          className={`hidden items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold sm:flex ${
            isBackendConnected
              ? 'border-[#C5E9D2] bg-[#E5F5EC] text-[#0C6A36]'
              : isBackendConnected === false
                ? 'border-[#FDE68A] bg-[#FEF3C7] text-[#92400E]'
                : 'border-[#E5E7EB] bg-[#F3F4F6] text-[#4B5563]'
          }`}
          title={
            isBackendConnected
              ? `FastAPI ${health?.version ?? ''} connected`
              : 'The API is not reachable. Pages that need server data will show an offline message.'
          }
        >
          <span
            className={`h-2 w-2 rounded-full ${
              isBackendConnected
                ? 'animate-pulse bg-[#16A34A]'
                : isBackendConnected === false
                  ? 'bg-[#D97706]'
                  : 'bg-[#9CA3AF]'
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
            className="relative rounded-xl border border-[#D1E2D6] bg-white p-2 text-[#426653] transition-colors hover:bg-[#F0F7F2] hover:text-[#0C4125]"
            title={unreadCount > 0 ? `${unreadCount} unread notifications` : 'Notifications'}
            aria-label={unreadCount > 0 ? `Notifications, ${unreadCount} unread` : 'Notifications'}
            aria-expanded={showNotifDropdown}
          >
            <Bell className="h-4 w-4" aria-hidden />
            {unreadCount > 0 && (
              <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full border border-white bg-[#C92A2A] px-1 text-[9px] font-bold leading-none text-white">
                {unreadCount > 9 ? '9+' : unreadCount}
              </span>
            )}
          </button>

          {showNotifDropdown && (
            <div className="absolute right-0 z-50 mt-2 w-96 overflow-hidden rounded-2xl border border-[#D5E5DA] bg-white shadow-lg">
              <div className="flex items-center justify-between border-b border-[#E7F0EA] px-4 py-2.5">
                <span className="text-xs font-bold text-[#0D3A24]">Notifications</span>
                <span className="text-[10.5px] font-semibold text-[#5A7A6A]">
                  {unreadCount > 0 ? `${unreadCount} unread` : 'All caught up'}
                </span>
              </div>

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
                <div className="max-h-80 divide-y divide-[#EEF5F0] overflow-y-auto">
                  {notifications.slice(0, 5).map((item) => (
                    <button
                      key={item.id}
                      onClick={() => {
                        void markRead(item.id).catch(() => {});
                        setShowNotifDropdown(false);
                        if (item.link) navigate(item.link);
                      }}
                      className="flex w-full items-start gap-2.5 px-4 py-3 text-left transition-colors hover:bg-[#F4FAF6]"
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
                              item.is_read
                                ? 'font-semibold text-[#355845]'
                                : 'font-bold text-[#0D3A24]'
                            }`}
                          >
                            {item.title}
                          </span>
                          <span className="shrink-0 text-[10px] text-[#6E907E]">
                            {relativeTime(item.created_at)}
                          </span>
                        </span>
                        {item.message && (
                          <span className="mt-0.5 block text-[11px] leading-relaxed text-[#527663]">
                            {item.message}
                          </span>
                        )}
                      </span>
                    </button>
                  ))}
                </div>
              )}

              <div className="flex items-center justify-between border-t border-[#E7F0EA] px-3 py-2">
                <button
                  onClick={() => {
                    void markAllRead().catch(() => {});
                  }}
                  disabled={unreadCount === 0}
                  className="rounded-lg px-2 py-1 text-[11px] font-bold text-[#0D6F39] transition-colors hover:bg-[#EAF6EF] disabled:cursor-not-allowed disabled:text-[#9AB3A4]"
                >
                  Mark all read
                </button>
                <button
                  onClick={() => {
                    setShowNotifDropdown(false);
                    navigate(ROUTES.notifications);
                  }}
                  className="rounded-lg px-2 py-1 text-[11px] font-bold text-[#0D6F39] transition-colors hover:bg-[#EAF6EF]"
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
          className="rounded-xl border border-[#D1E2D6] bg-white p-2 text-[#426653] transition-colors hover:bg-[#F0F7F2] hover:text-[#0C4125]"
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
            <span className="flex h-8 w-8 items-center justify-center rounded-full border border-[#9DD4B4] bg-[#0D472B] text-[10.5px] font-bold text-white">
              {initials(user?.full_name)}
            </span>
          </button>
          {showUserMenu && (
            <div className="absolute right-0 z-50 mt-2 w-56 rounded-2xl border border-[#D5E5DA] bg-white py-1 shadow-lg">
              <div className="border-b border-[#E7F0EA] px-4 py-2.5">
                <p className="truncate text-xs font-bold text-[#0D3A24]">{user?.full_name}</p>
                <p className="truncate text-[10.5px] text-[#64806F]">{user?.email}</p>
              </div>
              <button
                onClick={() => {
                  navigate(user?.role === 'buyer' ? ROUTES.buyerProfile : ROUTES.profile);
                  setShowUserMenu(false);
                }}
                className="flex w-full items-center gap-2 px-4 py-2 text-left text-xs font-semibold text-[#204836] hover:bg-[#F2F8F4]"
              >
                <UserRound className="h-3.5 w-3.5" aria-hidden />
                View profile
              </button>
              <button
                onClick={() => {
                  navigate(ROUTES.settings);
                  setShowUserMenu(false);
                }}
                className="flex w-full items-center gap-2 px-4 py-2 text-left text-xs font-semibold text-[#204836] hover:bg-[#F2F8F4]"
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

import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ChevronLeft, ChevronRight, LogOut, Sprout } from 'lucide-react';
import { PageId } from '../../data/types';
import { useAuth } from '../../lib/auth';
import { useToast } from '../../lib/toast';
import { navForRole } from '../../app/navigation';
import { ROUTES } from '../../app/paths';
import { initials } from '../../lib/format';
import { ProvenanceBadge } from '../ui';

interface SideRailProps {
  currentPage: PageId;
  onNavigate: (page: PageId) => void;
  isOpen: boolean;
  onToggle: () => void;
  collapsed: boolean;
  onToggleCollapsed: () => void;
}

export const SideRail: React.FC<SideRailProps> = ({
  currentPage,
  onNavigate,
  isOpen,
  onToggle,
  collapsed,
  onToggleCollapsed,
}) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [signingOut, setSigningOut] = useState(false);

  const navItems = navForRole(user?.role);

  const handleSignOut = async () => {
    setSigningOut(true);
    try {
      await logout();
      toast.success('Signed out');
      navigate(ROUTES.login, { replace: true });
    } finally {
      setSigningOut(false);
    }
  };

  const roleLabel =
    user?.role === 'admin'
      ? 'Platform administrator'
      : user?.role === 'buyer'
      ? 'Buyer account'
      : 'Farmer account';

  // Group nav items by section
  const groupedItems = navItems.reduce(
    (acc, item, index) => {
      const section = item.section || 'Main';
      if (!acc[section]) acc[section] = [];
      acc[section].push({ ...item, index });
      return acc;
    },
    {} as Record<string, Array<typeof navItems[0] & { index: number }>>,
  );

  return (
    <>
      {/* Backdrop for mobile */}
      {isOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm lg:hidden"
          onClick={onToggle}
          aria-hidden
        />
      )}

      {/* Side Rail */}
      <aside
        className={`fixed lg:sticky top-0 z-40 flex h-screen shrink-0 flex-col border-r border-slate-200 bg-white transition-all duration-300 ease-out ${
          isOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        } ${collapsed ? 'w-16' : 'w-64'}`}
        aria-label="Main navigation"
      >
        <div className="flex h-full flex-col">
          {/* Collapse toggle for desktop — right-aligned slim row */}
          <div className="flex justify-end p-2 border-b border-slate-200 lg:block">
            <button
              type="button"
              onClick={onToggleCollapsed}
              className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-600 transition-colors"
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              aria-expanded={!collapsed}
            >
              {collapsed ? (
                <ChevronRight className="h-5 w-5" aria-hidden />
              ) : (
                <ChevronLeft className="h-5 w-5" aria-hidden />
              )}
            </button>
          </div>

          {/* Navigation list */}
          <nav className="flex-1 overflow-y-auto p-3 space-y-4" aria-label="Main navigation">
            {Object.entries(groupedItems).map(([section, items]) => (
              <React.Fragment key={section}>
                {!collapsed && (
                  <p className="px-3 pb-1 pt-2 text-[10px] font-extrabold uppercase tracking-wider text-slate-500">
                    {section}
                  </p>
                )}
                <div className="space-y-1">
                  {items.map((item) => {
                    const Icon = item.icon;
                    const isActive = currentPage === item.id;

                    return (
                      <button
                        key={item.id}
                        onClick={() => onNavigate(item.id)}
                        aria-current={isActive ? 'page' : undefined}
                        title={collapsed ? item.label : undefined}
                        className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-xs font-semibold transition-colors ${
                          collapsed
                            ? 'w-full justify-center'
                            : 'w-full'
                        } ${isActive
                          ? 'bg-[#EEF2FF] text-[#3730A3]'
                          : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'}`}
                      >
                        <Icon
                          className={`h-4 w-4 shrink-0 ${
                            isActive ? 'text-[#4338CA]' : 'text-slate-400'
                          }`}
                          aria-hidden
                        />
                        {!collapsed && <span className="truncate">{item.label}</span>}
                        {!collapsed && item.badge && (
                          <span
                            className={`ml-auto shrink-0 rounded-full px-2 py-0.5 text-[9.5px] font-bold ${
                              isActive
                                ? 'bg-[#C7D2FE] text-[#3730A3]'
                                : item.badge.tone === 'live'
                                ? 'bg-emerald-100 text-emerald-700'
                                : item.badge.tone === 'warn'
                                ? 'bg-amber-100 text-amber-700'
                                : 'bg-slate-100 text-slate-600'
                            }`}
                          >
                            {item.badge.text}
                          </span>
                        )}
                      </button>
                    );
                  })}
                </div>
              </React.Fragment>
            ))}
          </nav>

          {/* User Profile Card at bottom */}
          <div className="border-t border-slate-200 p-4">
            <div className="flex items-center justify-between">
              <div className="flex min-w-0 items-center gap-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#4338CA] text-xs font-bold text-white">
                  {initials(user?.full_name)}
                </div>
                {!collapsed && (
                  <div className="min-w-0">
                    <h4 className="truncate text-xs font-semibold text-slate-900">{user?.full_name ?? 'Guest'}</h4>
                    <p className="truncate text-[10.5px] text-slate-500">{roleLabel}</p>
                  </div>
                )}
              </div>
              <button
                onClick={handleSignOut}
                disabled={signingOut}
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-600 transition-colors disabled:opacity-50"
                title="Sign out"
                aria-label="Sign out"
              >
                <LogOut className="h-4 w-4" aria-hidden />
              </button>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
};
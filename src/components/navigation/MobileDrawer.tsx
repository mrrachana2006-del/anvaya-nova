import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Languages, LogOut, X } from 'lucide-react';
import { PageId } from '../../data/types';
import { useAuth } from '../../lib/auth';
import { useToast } from '../../lib/toast';
import { navForRole } from '../../app/navigation';
import { ROUTES } from '../../app/paths';
import { initials } from '../../lib/format';
import { ProvenanceBadge } from '../ui';

interface MobileDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  currentPage: PageId;
  onNavigate: (page: PageId) => void;
}

export const MobileDrawer: React.FC<MobileDrawerProps> = ({
  isOpen,
  onClose,
  currentPage,
  onNavigate,
}) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();

  if (!isOpen) return null;

  const drawerNav = navForRole(user?.role);

  const handleItemClick = (id: PageId) => {
    onNavigate(id);
    onClose();
  };

  const handleSignOut = async () => {
    await logout();
    onClose();
    toast.success('Signed out');
    navigate(ROUTES.login, { replace: true });
  };

  // Group nav items by section
  const groupedItems = drawerNav.reduce(
    (acc, item, index) => {
      const section = item.section || 'Main';
      if (!acc[section]) acc[section] = [];
      acc[section].push({ ...item, index });
      return acc;
    },
    {} as Record<string, Array<typeof drawerNav[0] & { index: number }>>,
  );

  return (
    <div className="fixed inset-0 z-50 flex lg:hidden">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/50 backdrop-blur-sm transition-opacity"
        onClick={onClose}
        aria-hidden
      />

      {/* Drawer Panel */}
      <div
        className="relative z-10 flex h-full w-72 max-w-[85vw] flex-col justify-between overflow-y-auto bg-white shadow-2xl animate-in slide-in-from-left duration-200"
        role="dialog"
        aria-modal="true"
        aria-label="Navigation menu"
      >
        <div>
          {/* Header */}
          <div className="flex items-center justify-between border-b border-slate-200 p-4">
            <div>
              <h2 className="text-sm font-extrabold tracking-tight text-slate-900">ANVAYA NOVA</h2>
              <p className="text-[10px] font-semibold text-slate-500">AgriTech Platform</p>
            </div>
            <button
              onClick={onClose}
              className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-600 transition-colors"
              aria-label="Close menu"
            >
              <X className="h-5 w-5" aria-hidden />
            </button>
          </div>

          {/* User Card */}
          <div className="mx-3 my-3 flex items-center gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#4338CA] text-xs font-bold text-white">
              {initials(user?.full_name)}
            </div>
            <div className="min-w-0">
              <h3 className="truncate text-xs font-semibold text-slate-900">{user?.full_name ?? 'Guest'}</h3>
              <p className="truncate text-[10.5px] text-slate-500">{user?.email ?? 'Not signed in'}</p>
            </div>
          </div>

          {/* Menu Items */}
          <nav className="space-y-3 px-3 py-2" aria-label="Main navigation">
            {Object.entries(groupedItems).map(([section, items]) => (
              <React.Fragment key={section}>
                <p className="px-3 pb-1 pt-2 text-[10px] font-extrabold uppercase tracking-wider text-slate-500">
                  {section}
                </p>
                <div className="space-y-1">
                  {items.map((item) => {
                    const Icon = item.icon;
                    const isActive = currentPage === item.id;

                    return (
                      <button
                        key={item.id}
                        onClick={() => handleItemClick(item.id)}
                        aria-current={isActive ? 'page' : undefined}
                        className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-xs font-semibold transition-colors ${
                          isActive
                            ? 'bg-[#EEF2FF] text-[#3730A3]'
                            : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                        }`}
                      >
                        <Icon
                          className={`h-4 w-4 shrink-0 ${
                            isActive ? 'text-[#4338CA]' : 'text-slate-400'
                          }`}
                          aria-hidden
                        />
                        <span className="truncate">{item.label}</span>
                        {item.badge && (
                          <span
                            className={`ml-auto shrink-0 rounded-full px-1.5 py-0.5 text-[9.5px] font-bold ${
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

          <div className="mx-3 mt-4 pt-4 border-t border-slate-200">
            <button
              onClick={handleSignOut}
              className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-xs font-semibold text-rose-600 transition-colors hover:bg-rose-50"
            >
              <LogOut className="h-4 w-4 shrink-0" aria-hidden />
              Sign out
            </button>
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 p-4 text-xs">
          <span className="flex items-center gap-1.5 text-[11px] font-medium text-slate-600">
            <Languages className="h-3.5 w-3.5" aria-hidden />
            Lang: <strong className="text-slate-900">EN</strong>
          </span>
          <span className="font-mono text-[11px] font-bold text-slate-700">v2.4 Pro</span>
        </div>
      </div>
    </div>
  );
};
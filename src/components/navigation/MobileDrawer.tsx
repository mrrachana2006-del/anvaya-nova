import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Languages, LogOut, X } from 'lucide-react';
import { PageId } from '../../data/types';
import { useAuth } from '../../lib/auth';
import { useToast } from '../../lib/toast';
import { BADGE_TONES, navForRole } from '../../app/navigation';
import { ROUTES } from '../../app/paths';
import { initials } from '../../lib/format';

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

  return (
    <div className="fixed inset-0 z-50 flex">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/50 backdrop-blur-xs transition-opacity"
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
          <div className="flex items-center justify-between border-b border-[#E5EFE8] p-5">
            <div>
              <h2 className="text-base font-extrabold tracking-tight text-[#0D472B]">ANVAYA NOVA</h2>
              <p className="text-[10px] font-semibold text-[#4F7562]">AgriTech Platform</p>
            </div>
            <button
              onClick={onClose}
              className="rounded-lg p-1.5 text-[#4F7562] transition-colors hover:bg-[#EBF5EF] hover:text-[#0D472B]"
              aria-label="Close menu"
            >
              <X className="h-5 w-5" aria-hidden />
            </button>
          </div>

          {/* User Card */}
          <div className="mx-3 my-3 flex items-center gap-3 rounded-2xl border border-[#CCE8D8] bg-[#E7F5ED] p-4">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#0D472B] text-xs font-bold text-white">
              {initials(user?.full_name)}
            </div>
            <div className="min-w-0">
              <h3 className="truncate text-xs font-bold text-[#0D3E25]">{user?.full_name ?? 'Guest'}</h3>
              <p className="truncate text-[10.5px] text-[#4E7661]">
                {user?.email ?? 'Not signed in'}
              </p>
            </div>
          </div>

          {/* Menu Items */}
          <nav className="space-y-1 px-3 py-2" aria-label="Main navigation">
            {drawerNav.map((item, index) => {
              const Icon = item.icon;
              const isActive = currentPage === item.id;
              const showSection = Boolean(item.section) && drawerNav[index - 1]?.section !== item.section;

              return (
                <React.Fragment key={item.id}>
                  {showSection && (
                    <p className="px-3 pb-1 pt-3 text-[10px] font-bold uppercase tracking-wider text-[#5D7F6C] first:pt-0">
                      {item.section}
                    </p>
                  )}
                  <button
                    onClick={() => handleItemClick(item.id)}
                    aria-current={isActive ? 'page' : undefined}
                    className={`flex w-full items-center justify-between gap-2 rounded-xl px-3 py-2.5 text-xs font-semibold transition-colors ${
                      isActive
                        ? 'bg-[#0D472B] text-white shadow-xs'
                        : 'text-[#284C3B] hover:bg-[#EEF6F1] hover:text-[#0D472B]'
                    }`}
                  >
                    <span className="flex min-w-0 items-center gap-3.5">
                      <Icon
                        className={`h-4 w-4 shrink-0 ${isActive ? 'text-[#86EFAC]' : 'text-[#366B50]'}`}
                        aria-hidden
                      />
                      <span className="truncate">{item.label}</span>
                    </span>
                    {item.badge && (
                      <span
                        className={`shrink-0 rounded-full px-1.5 py-0.5 text-[9.5px] font-bold ${
                          isActive ? 'bg-white/20 text-white' : BADGE_TONES[item.badge.tone]
                        }`}
                      >
                        {item.badge.text}
                      </span>
                    )}
                  </button>
                </React.Fragment>
              );
            })}
          </nav>

          <div className="px-3 pb-2">
            <button
              onClick={handleSignOut}
              className="flex w-full items-center gap-3.5 rounded-xl px-3 py-2.5 text-xs font-semibold text-[#8A3B3B] transition-colors hover:bg-[#FDF0F0]"
            >
              <LogOut className="h-4 w-4 shrink-0" aria-hidden />
              Sign out
            </button>
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between border-t border-[#D5E8DC] bg-[#EAF5EE] p-4 text-xs">
          <span className="flex items-center gap-1.5 text-[11px] font-medium text-[#3F6351]">
            <Languages className="h-3.5 w-3.5" aria-hidden />
            Lang: <strong className="text-[#0D472B]">EN</strong>
          </span>
          <span className="font-mono text-[11px] font-bold text-[#0D5B33]">v2.4 Pro</span>
        </div>
      </div>
    </div>
  );
};

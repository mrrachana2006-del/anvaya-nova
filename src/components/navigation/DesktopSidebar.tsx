import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { LogOut, Sprout } from 'lucide-react';
import { PageId } from '../../data/types';
import { useAuth } from '../../lib/auth';
import { useToast } from '../../lib/toast';
import { BADGE_TONES, navForRole } from '../../app/navigation';
import { ROUTES } from '../../app/paths';
import { initials } from '../../lib/format';

interface DesktopSidebarProps {
  currentPage: PageId;
  onNavigate: (page: PageId) => void;
}

export const DesktopSidebar: React.FC<DesktopSidebarProps> = ({ currentPage, onNavigate }) => {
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
    user?.role === 'admin' ? 'Platform administrator' : user?.role === 'buyer' ? 'Buyer account' : 'Farmer account';

  return (
    <aside className="sticky top-0 flex h-screen w-64 shrink-0 select-none flex-col justify-between border-r border-[#D7E5DC] bg-[#EAF2ED]">
      <div className="min-h-0 flex-1 overflow-y-auto">
        {/* Brand Header */}
        <div className="flex items-center gap-3 border-b border-[#D7E5DC] p-5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#0D472B] text-white shadow-md">
            <Sprout className="h-6 w-6 text-[#4ADE80]" aria-hidden />
          </div>
          <div>
            <h1 className="text-base font-extrabold leading-tight tracking-tight text-[#0A3D24]">
              ANVAYA NOVA
            </h1>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-[#346B50]">
              Bio-Quality AI Core
            </p>
          </div>
        </div>

        {/* Navigation list */}
        <nav className="space-y-1 p-3" aria-label="Main navigation">
          {navItems.map((item, index) => {
            const Icon = item.icon;
            const isActive = currentPage === item.id;
            const showSection = Boolean(item.section) && navItems[index - 1]?.section !== item.section;

            return (
              <React.Fragment key={item.id}>
                {showSection && (
                  <p className="px-3 pb-1 pt-3 text-[10px] font-bold uppercase tracking-wider text-[#5D7F6C] first:pt-0">
                    {item.section}
                  </p>
                )}
                <button
                  onClick={() => onNavigate(item.id)}
                  aria-current={isActive ? 'page' : undefined}
                  className={`flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-xs font-semibold transition-all duration-150 ${
                    isActive
                      ? 'bg-[#0D472B] text-white shadow-sm'
                      : 'text-[#2D4E3E] hover:bg-[#DDECE2] hover:text-[#0B3A23]'
                  }`}
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <Icon
                      className={`h-4 w-4 shrink-0 ${isActive ? 'text-[#86EFAC]' : 'text-[#3E6753]'}`}
                      aria-hidden
                    />
                    <span className="truncate text-left">{item.label}</span>
                  </div>
                  {item.badge && (
                    <span
                      className={`ml-1.5 shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold ${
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
      </div>

      {/* User Profile Card at bottom */}
      <div className="m-3 flex items-center justify-between rounded-2xl border border-[#C9DDD0] bg-[#DEEAE2] p-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#0D472B] text-xs font-bold text-white">
            {initials(user?.full_name)}
          </div>
          <div className="min-w-0">
            <h4 className="truncate text-xs font-bold text-[#0D3823]">{user?.full_name ?? 'Guest'}</h4>
            <p className="truncate text-[10.5px] text-[#476B58]">{roleLabel}</p>
          </div>
        </div>
        <button
          onClick={handleSignOut}
          disabled={signingOut}
          className="rounded-lg p-1.5 text-[#476B58] transition-colors hover:bg-white/50 hover:text-[#0D3823] disabled:opacity-50"
          title="Sign out"
          aria-label="Sign out"
        >
          <LogOut className="h-4 w-4" aria-hidden />
        </button>
      </div>
    </aside>
  );
};

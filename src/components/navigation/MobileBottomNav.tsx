import React from 'react';
import { PageId } from '../../data/types';
import { MOBILE_PRIMARY_IDS, navForRole } from '../../app/navigation';
import { UserRole } from '../../app/paths';

interface MobileBottomNavProps {
  currentPage: PageId;
  onNavigate: (page: PageId) => void;
  role?: UserRole | null;
}

export const MobileBottomNav: React.FC<MobileBottomNavProps> = ({
  currentPage,
  onNavigate,
  role = null,
}) => {
  const navItems = navForRole(role);
  const primaryIds = MOBILE_PRIMARY_IDS[role ?? 'farmer'];
  const primaryItems = primaryIds.map((id) => navItems.find((item) => item.id === id)).filter(Boolean) as typeof navItems;

  return (
    <nav
      className="fixed bottom-0 left-0 right-0 z-50 flex h-14 items-center justify-around border-t border-slate-200 bg-white/95 backdrop-blur-sm lg:hidden"
      aria-label="Primary navigation"
    >
      {primaryItems.map((item) => {
        const Icon = item.icon;
        const isActive = currentPage === item.id;

        return (
          <button
            key={item.id}
            onClick={() => onNavigate(item.id)}
            aria-current={isActive ? 'page' : undefined}
            aria-label={item.label}
            className={`flex flex-col items-center gap-0.5 px-2 py-1.5 transition-colors ${
              isActive ? 'text-[#4338CA]' : 'text-slate-500 active:text-slate-700'
            }`}
          >
            <Icon className={`h-5 w-5 ${isActive ? 'text-[#4338CA]' : ''}`} aria-hidden />
            <span className="text-[10px] font-semibold leading-none">{item.label}</span>
          </button>
        );
      })}
    </nav>
  );
};
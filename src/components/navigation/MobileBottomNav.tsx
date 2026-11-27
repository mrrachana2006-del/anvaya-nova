import React from 'react';
import { PageId } from '../../data/types';
import { useAuth } from '../../lib/auth';
import { MOBILE_PRIMARY_IDS, navForRole } from '../../app/navigation';

interface MobileBottomNavProps {
  currentPage: PageId;
  onNavigate: (page: PageId) => void;
}

export const MobileBottomNav: React.FC<MobileBottomNavProps> = ({ currentPage, onNavigate }) => {
  const { user } = useAuth();
  const role = user?.role ?? 'farmer';
  const items = navForRole(role);
  const ids = MOBILE_PRIMARY_IDS[role];

  const tabs = ids
    .map((id) => items.find((item) => item.id === id))
    .filter((item): item is NonNullable<typeof item> => Boolean(item));

  return (
    <nav
      className="fixed bottom-0 left-0 right-0 z-40 flex items-center justify-around border-t border-[#D5E6DC] bg-[#EAF5EE] px-4 py-2 shadow-md"
      aria-label="Quick navigation"
    >
      {tabs.map((tab) => {
        const Icon = tab.icon;
        const isActive = currentPage === tab.id;

        return (
          <button
            key={tab.id}
            onClick={() => onNavigate(tab.id)}
            aria-current={isActive ? 'page' : undefined}
            className="flex flex-1 flex-col items-center justify-center py-1 transition-all"
          >
            <div
              className={`mb-1 flex items-center justify-center transition-transform ${
                isActive ? 'scale-110' : 'opacity-70 hover:opacity-100'
              }`}
            >
              <Icon
                className={`h-5 w-5 ${isActive ? 'stroke-[2.5] text-[#0D472B]' : 'text-[#3B5A4B]'}`}
                aria-hidden
              />
            </div>
            <span
              className={`text-[10px] ${
                isActive ? 'font-bold text-[#0D472B]' : 'font-semibold text-[#506F60]'
              }`}
            >
              {tab.label}
            </span>
          </button>
        );
      })}
    </nav>
  );
};

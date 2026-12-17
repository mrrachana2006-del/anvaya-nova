import React from 'react';
import { Bell, Menu } from 'lucide-react';
import { useAuth } from '../../lib/auth';
import { initials } from '../../lib/format';
import { useNotifications } from '../../lib/notifications';

interface MobileHeaderProps {
  onOpenDrawer: () => void;
  onNotificationsClick: () => void;
}

export const MobileHeader: React.FC<MobileHeaderProps> = ({
  onOpenDrawer,
  onNotificationsClick,
}) => {
  const { user } = useAuth();
  const { unreadCount } = useNotifications();

  return (
    <header className="sticky top-0 z-40 h-14 border-b border-slate-200 bg-white px-4 flex items-center justify-between lg:hidden">
      {/* Hamburger menu button */}
      <button
        onClick={onOpenDrawer}
        className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-700 transition-colors"
        aria-label="Open menu"
      >
        <Menu className="h-5 w-5 stroke-[2.5]" />
      </button>

      {/* Brand */}
      <div className="flex-1 text-center">
        <h1 className="text-sm font-extrabold tracking-tight text-slate-900">ANVAYA NOVA</h1>
      </div>

      {/* Right Icons: notifications & user initials */}
      <div className="flex items-center gap-2">
        <button
          onClick={onNotificationsClick}
          className="relative flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-700 transition-colors"
          aria-label={unreadCount > 0 ? `Notifications, ${unreadCount} unread` : 'Notifications'}
        >
          <Bell className="h-5 w-5" />
          {unreadCount > 0 && (
            <span className="absolute -top-1 -right-1.5 min-w-4 h-4 px-0.5 rounded-full bg-rose-600 text-white text-[9.5px] font-bold flex items-center justify-center border border-white">
              {unreadCount > 9 ? '9+' : unreadCount}
            </span>
          )}
        </button>

        <span
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-slate-200 bg-[#4338CA] text-[10.5px] font-bold text-white"
          aria-label={user?.full_name ? `Signed in as ${user.full_name}` : 'Signed-in user'}
        >
          {initials(user?.full_name)}
        </span>
      </div>
    </header>
  );
};
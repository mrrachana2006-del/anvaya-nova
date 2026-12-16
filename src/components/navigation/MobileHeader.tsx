import React from 'react';
import { Menu, Bell } from 'lucide-react';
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
    <header className="h-14 bg-[#EAF5EE] border-b border-[#D4E6DB] px-4 flex items-center justify-between sticky top-0 z-40">
      {/* Hamburger menu button */}
      <button
        onClick={onOpenDrawer}
        className="p-1.5 text-[#0D472B] hover:bg-[#DCEDE3] rounded-lg transition-colors"
        aria-label="Open menu"
      >
        <Menu className="w-6 h-6 stroke-[2.5]" />
      </button>

      {/* Brand or center title if needed */}
      <div className="font-extrabold text-sm text-[#0D472B] tracking-tight">
        ANVAYA NOVA
      </div>

      {/* Right Icons: real unread count & signed-in user initials */}
      <div className="flex items-center gap-3">
        <button
          onClick={onNotificationsClick}
          className="relative p-1 text-[#224A37] hover:text-[#0D472B] transition-colors"
          aria-label={unreadCount > 0 ? `Notifications, ${unreadCount} unread` : 'Notifications'}
        >
          <Bell className="w-5 h-5" />
          {unreadCount > 0 && (
            <span className="absolute -top-1 -right-1.5 min-w-4 h-4 px-0.5 rounded-full bg-[#C92A2A] text-white text-[9.5px] font-bold flex items-center justify-center border border-white">
              {unreadCount > 9 ? '9+' : unreadCount}
            </span>
          )}
        </button>

        <span
          className="w-8 h-8 rounded-full border border-[#83CCA0] bg-[#0D472B] text-[10.5px] font-bold text-white flex items-center justify-center"
          aria-label={user?.full_name ? `Signed in as ${user.full_name}` : 'Signed-in user'}
        >
          {initials(user?.full_name)}
        </span>
      </div>
    </header>
  );
};


import React from 'react';
import { Menu, Bell } from 'lucide-react';
import farmerAvatar from '../../assets/images/farmer_avatar.png';

interface MobileHeaderProps {
  onOpenDrawer: () => void;
  onNotificationsClick: () => void;
}

export const MobileHeader: React.FC<MobileHeaderProps> = ({
  onOpenDrawer,
  onNotificationsClick,
}) => {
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

      {/* Right Icons: Notification with badge '3' & User Avatar */}
      <div className="flex items-center gap-3">
        <button
          onClick={onNotificationsClick}
          className="relative p-1 text-[#224A37] hover:text-[#0D472B] transition-colors"
          aria-label="Notifications"
        >
          <Bell className="w-5 h-5" />
          <span className="absolute -top-1 -right-1.5 w-4 h-4 rounded-full bg-[#C92A2A] text-white text-[9.5px] font-bold flex items-center justify-center border border-white">
            3
          </span>
        </button>

        <img
          src={farmerAvatar}
          alt="Ramesh Gowda"
          className="w-8 h-8 rounded-full border border-[#83CCA0] object-cover"
        />
      </div>
    </header>
  );
};


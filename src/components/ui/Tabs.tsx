import React from 'react';
import { cx } from '../../lib/format';

export interface TabItem {
  id: string;
  label: React.ReactNode;
  badge?: React.ReactNode;
  disabled?: boolean;
}

export interface TabsProps {
  items: TabItem[];
  active: string;
  onChange: (id: string) => void;
  /** `underline` for page-level sections, `pill` for in-card filters. */
  variant?: 'underline' | 'pill';
  ariaLabel?: string;
  className?: string;
}

/**
 * Accessible tab strip. This component only renders the tab buttons; panels stay in the caller so
 * each page can keep its own data-fetching state and avoid mounting hidden heavy tables.
 */
export const Tabs: React.FC<TabsProps> = ({
  items,
  active,
  onChange,
  variant = 'underline',
  ariaLabel = 'Sections',
  className,
}) => {
  const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
    event.preventDefault();
    const enabled = items.filter((item) => !item.disabled);
    const index = enabled.findIndex((item) => item.id === active);
    if (index === -1) return;
    const nextIndex =
      event.key === 'ArrowRight'
        ? (index + 1) % enabled.length
        : (index - 1 + enabled.length) % enabled.length;
    onChange(enabled[nextIndex].id);
  };

  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      onKeyDown={handleKeyDown}
      className={cx(
        'flex gap-1 overflow-x-auto',
        variant === 'underline'
          ? 'border-b border-[#DFEBE3]'
          : 'rounded-xl bg-[#EAF2ED] p-1',
        className,
      )}
    >
      {items.map((item) => {
        const isActive = item.id === active;
        return (
          <button
            key={item.id}
            type="button"
            role="tab"
            id={`tab-${item.id}`}
            aria-selected={isActive}
            aria-controls={`panel-${item.id}`}
            tabIndex={isActive ? 0 : -1}
            disabled={item.disabled}
            onClick={() => !item.disabled && onChange(item.id)}
            className={cx(
              'inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap text-xs font-bold transition-all',
              variant === 'underline'
                ? cx(
                    'border-b-2 px-3 py-2.5 -mb-px',
                    isActive
                      ? 'border-[#0D472B] text-[#0D472B]'
                      : 'border-transparent text-[#5B7C6B] hover:text-[#204836]',
                  )
                : cx(
                    'rounded-lg px-3 py-1.5',
                    isActive
                      ? 'bg-white text-[#0D472B] shadow-sm'
                      : 'text-[#4F7360] hover:text-[#204836]',
                  ),
              item.disabled && 'cursor-not-allowed opacity-40',
            )}
          >
            {item.label}
            {item.badge != null && (
              <span
                className={cx(
                  'rounded-full px-1.5 py-0.5 text-[9.5px] font-extrabold',
                  isActive ? 'bg-[#E7F6ED] text-[#0A6B38]' : 'bg-[#DCEBE0] text-[#476B58]',
                )}
              >
                {item.badge}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
};

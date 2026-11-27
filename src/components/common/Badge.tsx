import React from 'react';

interface BadgeProps {
  children: React.ReactNode;
  variant?: 'green' | 'amber' | 'red' | 'dark' | 'outline' | 'neutral' | 'blue';
  className?: string;
  size?: 'xs' | 'sm' | 'md';
}

export const Badge: React.FC<BadgeProps> = ({
  children,
  variant = 'green',
  className = '',
  size = 'sm',
}) => {
  const sizeStyles = {
    xs: 'px-1.5 py-0.5 text-[10px] leading-tight',
    sm: 'px-2 py-0.5 text-xs font-medium',
    md: 'px-2.5 py-1 text-xs font-semibold',
  };

  const variantStyles = {
    green: 'bg-[#E7F6ED] text-[#0F6E38] border border-[#C6EAD3]',
    amber: 'bg-[#FEF3C7] text-[#B45309] border border-[#FDE68A]',
    red: 'bg-[#FEE2E2] text-[#DC2626] border border-[#FECACA]',
    dark: 'bg-[#0D472B] text-white border border-[#0D472B]',
    neutral: 'bg-[#EAF2ED] text-[#475C51] border border-[#D5E4D9]',
    blue: 'bg-[#E0F2FE] text-[#0369A1] border border-[#BAE6FD]',
    outline: 'bg-transparent text-[#28573F] border border-[#A5CEB7]',
  };

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full ${sizeStyles[size]} ${variantStyles[variant]} ${className}`}
    >
      {children}
    </span>
  );
};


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
    green: 'bg-emerald-50 text-emerald-600 border border-emerald-200',
    amber: 'bg-amber-50 text-amber-800 border border-amber-200',
    red: 'bg-red-50 text-red-800 border border-red-200',
    dark: 'bg-indigo-600 text-white border border-indigo-600',
    neutral: 'bg-slate-50 text-slate-600 border border-slate-200',
    blue: 'bg-blue-50 text-blue-800 border border-blue-200',
    outline: 'bg-transparent text-slate-700 border border-slate-300',
  };

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full ${sizeStyles[size]} ${variantStyles[variant]} ${className}`}
    >
      {children}
    </span>
  );
};


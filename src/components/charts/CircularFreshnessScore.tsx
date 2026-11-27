import React from 'react';

interface CircularFreshnessScoreProps {
  score?: number;
  gradeBadge?: string;
  size?: number;
}

export const CircularFreshnessScore: React.FC<CircularFreshnessScoreProps> = ({
  score = 90.1,
  gradeBadge = 'A+',
  size = 110,
}) => {
  const strokeWidth = 10;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  
  // 90.1% green, 9.9% red
  const greenLength = (score / 100) * circumference;
  const redLength = circumference - greenLength;

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="transform -rotate-90">
        {/* Background track */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke="#E5EFE8"
          strokeWidth={strokeWidth}
          fill="none"
        />
        {/* Red defect arc */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke="#DC2626"
          strokeWidth={strokeWidth}
          fill="none"
          strokeDasharray={`${redLength} ${circumference}`}
          strokeDashoffset={-greenLength}
          strokeLinecap="round"
        />
        {/* Green freshness arc */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke="#0D5C35"
          strokeWidth={strokeWidth}
          fill="none"
          strokeDasharray={`${greenLength} ${circumference}`}
          strokeDashoffset={0}
          strokeLinecap="round"
        />
      </svg>
      {/* Badge in top right corner of the ring if requested */}
      {gradeBadge && (
        <span className="absolute -top-1 -right-1 w-6 h-6 rounded-full bg-[#16A34A] text-white text-[10px] font-bold flex items-center justify-center shadow-sm border border-white">
          {gradeBadge}
        </span>
      )}
    </div>
  );
};


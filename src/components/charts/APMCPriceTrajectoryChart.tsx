import React, { useState } from 'react';

interface DataPoint {
  date: string;
  kolarModal: number;
  bangaloreModal: number;
  stateAvg: number;
  lowerBand: number;
  upperBand: number;
}

const TRAJECTORY_DATA: DataPoint[] = [
  { date: 'May 18', kolarModal: 2280, bangaloreModal: 2420, stateAvg: 2350, lowerBand: 2150, upperBand: 2500 },
  { date: 'May 19', kolarModal: 2310, bangaloreModal: 2450, stateAvg: 2380, lowerBand: 2180, upperBand: 2520 },
  { date: 'May 20', kolarModal: 2340, bangaloreModal: 2490, stateAvg: 2410, lowerBand: 2200, upperBand: 2560 },
  { date: 'May 21', kolarModal: 2360, bangaloreModal: 2510, stateAvg: 2430, lowerBand: 2220, upperBand: 2600 },
  { date: 'May 22', kolarModal: 2390, bangaloreModal: 2550, stateAvg: 2470, lowerBand: 2250, upperBand: 2650 },
  { date: 'May 23', kolarModal: 2420, bangaloreModal: 2580, stateAvg: 2500, lowerBand: 2280, upperBand: 2700 },
  { date: 'Today (May 24)', kolarModal: 2450, bangaloreModal: 2600, stateAvg: 2525, lowerBand: 2300, upperBand: 2750 },
];

export const APMCPriceTrajectoryChart: React.FC<{ compact?: boolean }> = ({ compact = false }) => {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(6);

  const minPrice = 2000;
  const maxPrice = 2800;
  const height = compact ? 150 : 200;
  const width = 640;
  const paddingX = 40;
  const paddingY = 25;

  const getX = (index: number) => paddingX + (index * (width - 2 * paddingX)) / (TRAJECTORY_DATA.length - 1);
  const getY = (val: number) => height - paddingY - ((val - minPrice) / (maxPrice - minPrice)) * (height - 2 * paddingY);

  // Points for lines
  const kolarPoints = TRAJECTORY_DATA.map((d, i) => `${getX(i)},${getY(d.kolarModal)}`).join(' ');
  const bangalorePoints = TRAJECTORY_DATA.map((d, i) => `${getX(i)},${getY(d.bangaloreModal)}`).join(' ');

  // Polygon for spread band area
  const upperPoints = TRAJECTORY_DATA.map((d, i) => `${getX(i)},${getY(d.upperBand)}`);
  const lowerPoints = [...TRAJECTORY_DATA].reverse().map((d, i) => `${getX(TRAJECTORY_DATA.length - 1 - i)},${getY(d.lowerBand)}`);
  const bandPolygon = [...upperPoints, ...lowerPoints].join(' ');

  const activeData = hoveredIdx !== null ? TRAJECTORY_DATA[hoveredIdx] : TRAJECTORY_DATA[6];

  return (
    <div className="w-full">
      {/* Legend & Stat Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 mb-3 text-xs">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-indigo-600" />
            <span className="text-slate-600 font-medium">Kolar APMC (Modal)</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-amber-500" />
            <span className="text-slate-600 font-medium">Bangalore Yeshwanthpur</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="w-3 h-2 rounded bg-slate-200" />
            <span className="text-slate-600 font-medium">Spread Band</span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="px-1.5 py-0.5 rounded bg-amber-50 text-amber-800 font-mono font-bold text-[10px] border border-amber-200">
            SIMULATED_DATA (Agmarknet 7D Specimen)
          </span>
          <div className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-semibold text-xs border border-emerald-200">
            <span>Upward Momentum (+7.9%)</span>
          </div>
        </div>
      </div>

      {/* SVG Canvas */}
      <div className="relative w-full bg-slate-50 rounded-xl border border-slate-200 p-2 overflow-hidden">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="w-full h-auto"
          style={{ maxHeight: compact ? '160px' : '220px' }}
        >
          <defs>
            <linearGradient id="bandGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#818CF8" stopOpacity="0.35" />
              <stop offset="100%" stopColor="#E0E7FF" stopOpacity="0.1" />
            </linearGradient>
          </defs>

          {/* Grid lines */}
          {[2100, 2300, 2500, 2700].map((level) => (
            <g key={level}>
              <line
                x1={paddingX}
                y1={getY(level)}
                x2={width - paddingX}
                y2={getY(level)}
                stroke="#E2E8F0"
                strokeDasharray="4 4"
                strokeWidth="1"
              />
              <text
                x={paddingX - 6}
                y={getY(level) + 4}
                textAnchor="end"
                className="text-[9px] fill-[#64748B] font-mono"
              >
                ₹{level}
              </text>
            </g>
          ))}

          {/* Spread band polygon */}
          <polygon points={bandPolygon} fill="url(#bandGrad)" />

          {/* Bangalore Yeshwanthpur Line */}
          <polyline
            points={bangalorePoints}
            fill="none"
            stroke="#F59E0B"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />

          {/* Kolar APMC Line */}
          <polyline
            points={kolarPoints}
            fill="none"
            stroke="#4338CA"
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
          />

          {/* Interactive points & hover regions */}
          {TRAJECTORY_DATA.map((d, i) => {
            const x = getX(i);
            const yK = getY(d.kolarModal);
            const isHovered = hoveredIdx === i;

            return (
              <g key={d.date} onMouseEnter={() => setHoveredIdx(i)} className="cursor-pointer">
                {/* Guide vertical line on active */}
                {isHovered && (
                  <line
                    x1={x}
                    y1={paddingY}
                    x2={x}
                    y2={height - paddingY}
                    stroke="#10B981"
                    strokeWidth="1.5"
                    strokeDasharray="3 3"
                  />
                )}

                {/* Point dot for Kolar */}
                <circle
                  cx={x}
                  cy={yK}
                  r={isHovered ? 5 : 3.5}
                  fill="#4338CA"
                  stroke="#FFFFFF"
                  strokeWidth="2"
                />

                {/* Date Label on X Axis */}
                <text
                  x={x}
                  y={height - 6}
                  textAnchor="middle"
                  className={`text-[9.5px] font-medium ${
                    isHovered ? 'fill-[#4338CA] font-bold' : 'fill-[#64748B]'
                  }`}
                >
                  {d.date}
                </text>
              </g>
            );
          })}
        </svg>

        {/* Floating Tooltip Info Bar */}
        {activeData && (
          <div className="mt-2 pt-2 border-t border-slate-200 flex items-center justify-between text-xs px-2">
            <span className="font-semibold text-slate-900">{activeData.date}</span>
            <div className="flex items-center gap-4">
              <span className="text-indigo-600">
                Kolar APMC: <strong>₹{activeData.kolarModal.toLocaleString('en-IN')}</strong>/Qtl
              </span>
              <span className="text-amber-500">
                Yeshwanthpur: <strong>₹{activeData.bangaloreModal.toLocaleString('en-IN')}</strong>/Qtl
              </span>
              <span className="text-emerald-600 font-medium">
                Spread: +₹{(activeData.bangaloreModal - activeData.kolarModal)}/Qtl
              </span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};


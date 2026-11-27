import React from 'react';

const HOURLY_DATA = [
  { time: '04:00', weekly: 340, today: 280 },
  { time: '06:00', weekly: 520, today: 460 },
  { time: '08:00', weekly: 480, today: 420 },
  { time: '10:00', weekly: 390, today: 350 },
  { time: '12:00', weekly: 220, today: 160 },
  { time: '14:00', weekly: 150, today: 110 },
  { time: '16:00', weekly: 90, today: 60 },
];

export const DailyArrivalPressureChart: React.FC = () => {
  const maxVal = 550;

  return (
    <div className="w-full">
      <div className="flex items-center justify-between text-xs mb-3">
        <div className="flex items-center gap-1.5">
          <h4 className="font-bold text-[#0F3D26]">Daily Arrival Pressure</h4>
          <span className="px-1.5 py-0.2 rounded bg-[#FEF3C7] text-[#92400E] font-mono font-bold text-[9px] border border-[#FDE68A]">
            SIMULATED_DATA
          </span>
        </div>
        <span className="text-[11px] text-[#557364]">Today's hourly inflow vs 3-week trailing avg</span>
      </div>

      <div className="bg-[#F8FAF8] rounded-xl border border-[#DFEBE3] p-4">
        {/* Bars container */}
        <div className="flex items-end justify-between gap-2 h-36 pt-4 pb-2 px-1 border-b border-[#E3ECE5]">
          {HOURLY_DATA.map((item) => {
            const weeklyH = (item.weekly / maxVal) * 100;
            const todayH = (item.today / maxVal) * 100;

            return (
              <div key={item.time} className="flex flex-col items-center flex-1 h-full justify-end group">
                <div className="flex items-end gap-1.5 w-full justify-center h-full">
                  {/* Weekly avg bar */}
                  <div
                    style={{ height: `${weeklyH}%` }}
                    className="w-3 rounded-t-sm bg-[#CFE4D7] group-hover:bg-[#B6D6C2] transition-all"
                    title={`Weekly Avg: ${item.weekly} Qtl`}
                  />
                  {/* Today bar */}
                  <div
                    style={{ height: `${todayH}%` }}
                    className="w-3 rounded-t-sm bg-[#0E5131] group-hover:bg-[#093C23] transition-all"
                    title={`Today: ${item.today} Qtl`}
                  />
                </div>
                <span className="text-[10px] text-[#698677] font-mono mt-2">{item.time}</span>
              </div>
            );
          })}
        </div>

        {/* Legend */}
        <div className="flex items-center justify-center gap-5 mt-3 text-xs">
          <div className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-sm bg-[#CFE4D7]" />
            <span className="text-[#4E6B5C]">Weekly Avg (1,735 Qtl)</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-sm bg-[#0E5131]" />
            <span className="text-[#0E4429] font-medium">Today's Inflow (1,420 Qtl)</span>
          </div>
        </div>

        <p className="mt-3 text-[11px] text-[#557564] leading-relaxed border-t border-[#E8F0EA] pt-2.5">
          Arrival volume dropped 18% below seasonal averages due to rainfall in Malur catchment. High buyer absorption expected during tomorrow morning's opening auction.
        </p>
      </div>
    </div>
  );
};


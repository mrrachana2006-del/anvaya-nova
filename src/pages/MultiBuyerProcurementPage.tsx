import React, { useState } from 'react';
import {
  Handshake,
  ShieldCheck,
  TrendingUp,
  Truck,
  FileCheck,
  Building2,
  Download,
  Filter,
  Search,
  CheckCircle2,
  ChevronRight,
  Plus,
  ArrowRight,
  Scale,
  CreditCard,
  FileText,
  AlertCircle,
  ExternalLink,
  ChevronDown,
  FileDown,
  Sparkles,
} from 'lucide-react';
// (no mock institutional buyers; use /industries API)
import { DisclaimerBanner } from '../components/common/DisclaimerBanner';
import { Modal } from '../components/common/Modal';
import { PageId } from '../data/types';

interface MultiBuyerProcurementProps {
  onNavigate: (page: PageId) => void;
}

export const MultiBuyerProcurementPage: React.FC<MultiBuyerProcurementProps> = ({
  onNavigate,
}) => {
  const [filterTab, setFilterTab] = useState<'all' | 'escrow' | 'pending' | 'settled'>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [showDraftModal, setShowDraftModal] = useState(false);
  const [showRfqModal, setShowRfqModal] = useState(false);

  return (
    <div className="space-y-6">
      <div className="rounded-xl border-2 border-[#F59E0B] bg-[#FFFBEB] px-4 py-3 text-center">
        <p className="text-sm font-extrabold text-[#92400E]">DEMONSTRATION DATA — NOT REAL COMMERCIAL ACTIVITY</p>
        <p className="text-[11px] text-[#78350F] mt-1">
          Escrow balances, NABARD/e-NAM references, contracts and buyer names below are illustrative
          only. No payment, clearing or legally binding agreement has occurred.
        </p>
      </div>
      {/* Breadcrumb & Header */}
      <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-3">
        <div className="flex items-center gap-2 text-xs text-[#527763]">
          <button onClick={() => onNavigate('dashboard')} className="hover:underline">Home</button>
          <span>&gt;</span>
          <span>Industry Connect</span>
          <span>&gt;</span>
          <span className="font-bold text-[#0D472B]">Procurement &amp; Contract Desk</span>
        </div>

        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2.5 mb-1">
              <h1 className="text-xl md:text-2xl font-extrabold text-[#0B3D23] tracking-tight">
                Multi-Buyer Procurement &amp; Contract Desk
              </h1>
              <span className="px-2.5 py-0.5 rounded-full bg-[#DCFCE7] text-[#15803D] text-xs font-bold border border-[#C2ECCF] flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-[#16A34A]" />
                e-NAM Clearing Active
              </span>
            </div>
            <p className="text-xs text-[#527763] max-w-3xl leading-relaxed">
              Institutional off-take agreements, NABARD tripartite escrow balances, quality grade allocations, and automated APMC Gateway clearing for FPO producer collectives.
            </p>
          </div>

          {/* Header Action Badges & Draft Button */}
          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <span className="px-3 py-1.5 rounded-xl bg-[#EAF5EE] border border-[#CEE5D7] text-xs font-bold text-[#0E5E33] flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-[#10B981]" />
              NABARD Escrow 100% Ring-Fenced
            </span>
            <span className="px-3 py-1.5 rounded-xl bg-[#F4F9F6] border border-[#DEEDE3] text-xs font-bold text-[#0D3B23]">
              Kolar Spot Base ₹22.50 / kg
            </span>
            <button
              onClick={() => alert('Downloading comprehensive trade ledger statement (CSV)...')}
              className="px-3.5 py-2 rounded-xl bg-[#F0F7F2] border border-[#CFE4D7] text-[#134D2E] text-xs font-bold hover:bg-[#E3EFE7] transition-all flex items-center gap-1.5"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Trade Ledger</span>
            </button>
            <button
              onClick={() => setShowDraftModal(true)}
              className="px-4 py-2 rounded-xl bg-[#0D472B] hover:bg-[#07331E] text-white text-xs font-bold shadow-sm transition-all flex items-center gap-1.5"
            >
              <Plus className="w-4 h-4 text-[#86EFAC]" />
              <span>Draft Smart Contract</span>
            </button>
          </div>
        </div>
      </div>

      {/* Row of 5 Metric Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
        {/* Card 1 */}
        <div className="bg-white p-4 rounded-2xl border border-[#DFEBE3] shadow-soft">
          <div className="flex items-center justify-between text-xs mb-1">
            <span className="text-[10.5px] font-bold text-[#557866] uppercase">Active Contracts</span>
            <Building2 className="w-3.5 h-3.5 text-[#10B981]" />
          </div>
          <div className="text-2xl font-black text-[#0B3A22]">6 <span className="text-xs font-semibold text-[#527764]">Agreements</span></div>
          <div className="text-[11px] text-[#0D6F39] font-bold mt-1">
            ₹18.40L Volume (94.8% Fulfilled)
          </div>
          <span className="text-[10px] text-[#6E907E] block mt-1">Active Lots: #402, #403, #407</span>
        </div>

        {/* Card 2 */}
        <div className="bg-white p-4 rounded-2xl border border-[#DFEBE3] shadow-soft">
          <div className="flex items-center justify-between text-xs mb-1">
            <span className="text-[10.5px] font-bold text-[#557866] uppercase">Escrow Locked</span>
            <ShieldCheck className="w-3.5 h-3.5 text-[#10B981]" />
          </div>
          <div className="text-2xl font-black text-[#0B3A22]">₹14.85 L</div>
          <div className="text-[11px] text-[#147942] font-semibold mt-1">
            100% NABARD Escrow Enforced
          </div>
          <span className="text-[10px] text-[#6E907E] block mt-1">Verified: 5 Off-Takers</span>
        </div>

        {/* Card 3 */}
        <div className="bg-white p-4 rounded-2xl border border-[#DFEBE3] shadow-soft">
          <div className="flex items-center justify-between text-xs mb-1">
            <span className="text-[10.5px] font-bold text-[#557866] uppercase">Dispatched &amp; Settled</span>
            <CreditCard className="w-3.5 h-3.5 text-[#10B981]" />
          </div>
          <div className="text-2xl font-black text-[#0B3A22]">₹9.42 L</div>
          <div className="text-[11px] text-[#527764] mt-1">
            Avg DBT: <strong>42 mins</strong> post-scale
          </div>
          <span className="text-[10px] text-[#0D6F39] font-bold block mt-1">Terminal Scale QA: Auto Release</span>
        </div>

        {/* Card 4 */}
        <div className="bg-white p-4 rounded-2xl border border-[#DFEBE3] shadow-soft">
          <div className="flex items-center justify-between text-xs mb-1">
            <span className="text-[10.5px] font-bold text-[#557866] uppercase">Pipeline Reserved</span>
            <Scale className="w-3.5 h-3.5 text-[#10B981]" />
          </div>
          <div className="text-2xl font-black text-[#0B3A22]">45.2 MT</div>
          <div className="text-[11px] text-[#527764] mt-1">
            22T GrA • 16T GrB • 7.2T GrC
          </div>
          <span className="text-[10px] text-[#6E907E] block mt-1">Allocation: 84% Capacity</span>
        </div>

        {/* Card 5 */}
        <div className="bg-white p-4 rounded-2xl border border-[#DFEBE3] shadow-soft col-span-2 sm:col-span-1">
          <div className="flex items-center justify-between text-xs mb-1">
            <span className="text-[10.5px] font-bold text-[#557866] uppercase">Pending Inward QA</span>
            <Truck className="w-3.5 h-3.5 text-[#F59E0B]" />
          </div>
          <div className="text-2xl font-black text-[#B45309]">3 Trucks</div>
          <div className="text-[11px] text-[#527764] mt-1">Arrivals expected &lt; 2 hrs</div>
          <span className="text-[10px] text-[#6E907E] block mt-1">Hubs: Hosakote &amp; Dobbspet</span>
        </div>
      </div>

      {/* Main Grid: Contracts & Escrow Vault */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column (8 cols): Contracts Table & Fulfillment Sequence */}
        <div className="lg:col-span-8 space-y-6">
          <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
            {/* Filter Tabs and Search Bar */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-1 bg-[#F0F6F2] p-1 rounded-xl border border-[#DCEBE0]">
                <button
                  onClick={() => setFilterTab('all')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                    filterTab === 'all'
                      ? 'bg-[#0D472B] text-white shadow-xs'
                      : 'text-[#3E6551] hover:text-[#0D472B]'
                  }`}
                >
                  All Contracts (6)
                </button>
                <button
                  onClick={() => setFilterTab('escrow')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                    filterTab === 'escrow'
                      ? 'bg-[#0D472B] text-white shadow-xs'
                      : 'text-[#3E6551] hover:text-[#0D472B]'
                  }`}
                >
                  Escrow Funded (4)
                </button>
                <button
                  onClick={() => setFilterTab('pending')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                    filterTab === 'pending'
                      ? 'bg-[#0D472B] text-white shadow-xs'
                      : 'text-[#3E6551] hover:text-[#0D472B]'
                  }`}
                >
                  Pending Dispatch (1)
                </button>
                <button
                  onClick={() => setFilterTab('settled')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                    filterTab === 'settled'
                      ? 'bg-[#0D472B] text-white shadow-xs'
                      : 'text-[#3E6551] hover:text-[#0D472B]'
                  }`}
                >
                  Settled (14)
                </button>
              </div>

              <div className="relative">
                <Search className="w-3.5 h-3.5 text-[#557866] absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search buyer, lot or ID..."
                  className="bg-[#F4F9F6] border border-[#D0E3D7] rounded-xl pl-8 pr-3 py-1.5 text-xs text-[#0D3B23] focus:outline-none w-full sm:w-48"
                />
              </div>
            </div>

            {/* Active Filters Row */}
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#527763]">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-[#0D472B]">Active Filter:</span>
                <span className="px-2.5 py-0.5 rounded-full bg-[#E5F7EC] text-[#0D6D38] font-medium border border-[#C5EBD2] flex items-center gap-1">
                  Crop: Kolar Tomato <button className="hover:text-red-600">×</button>
                </span>
                <span className="px-2.5 py-0.5 rounded-full bg-[#E5F7EC] text-[#0D6D38] font-medium border border-[#C5EBD2] flex items-center gap-1">
                  FPO: Mulbagal Agro Cluster <button className="hover:text-red-600">×</button>
                </span>
              </div>
              <span className="text-[11px] font-mono">Showing 6 institutional buyers</span>
            </div>

            {/* Contracts List / Table */}
            <div className="space-y-3 pt-1">
              {/* Contract 1: Kissan Agro Foods Ltd (Clicking opens Settlement Slip!) */}
              <div className="p-4 rounded-2xl bg-[#F6FAF7] border border-[#DFEDE4] hover:border-[#10B981] transition-all cursor-pointer space-y-3 group"
                onClick={() => onNavigate('settlement-slip')}
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#E3ECE6] pb-2.5">
                  <div className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-xl bg-[#E0F2E9] text-[#0D472B] font-extrabold text-sm flex items-center justify-center border border-[#BDE0CC]">
                      KA
                    </div>
                    <div>
                      <h4 className="font-bold text-sm text-[#0B3A22] flex items-center gap-1.5 group-hover:text-[#10B981] transition-colors">
                        Kissan Agro Foods Ltd
                        <span className="w-3.5 h-3.5 rounded-full bg-[#10B981] text-white flex items-center justify-center text-[9px]">
                          ✓
                        </span>
                      </h4>
                      <p className="text-[10.5px] text-[#557866]">
                        CNT-2024-KSR-091 • Hosakote Hub • <span className="font-semibold text-[#0D472B]">Assigned: Lot #402 (2,500 kg)</span>
                      </p>
                    </div>
                  </div>

                  <div className="text-right flex items-center gap-3">
                    <div>
                      <div className="text-base font-black text-[#0B3921]">₹28.50 / kg</div>
                      <span className="text-[10px] text-[#0D6F39] font-bold">+₹6.00 spread vs Mandi</span>
                    </div>
                    <span className="px-2.5 py-1 rounded-lg bg-[#0D472B] text-white text-xs font-bold shadow-xs flex items-center gap-1">
                      <span>View Settlement</span>
                      <ChevronRight className="w-3.5 h-3.5" />
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 text-xs items-center">
                  <div className="sm:col-span-6">
                    <span className="text-[10px] text-[#557866] font-bold uppercase block mb-0.5">
                      Target Grade Spec
                    </span>
                    <p className="text-[#3F6350] leading-snug">
                      <strong>Grade A Export</strong>: Brix ≥ 4.8° | Firmness &gt; 4.8kg/cm² | Max defect tolerance &lt; 3.0%
                    </p>
                  </div>
                  <div className="sm:col-span-6">
                    <div className="flex justify-between text-[11px] mb-1">
                      <span className="text-[#557866]">Volume (Committed): <strong>9.2 / 15 MT</strong></span>
                      <span className="font-bold text-[#0D6F39]">61%</span>
                    </div>
                    <div className="w-full h-2 rounded-full overflow-hidden bg-gray-200">
                      <div style={{ width: '61%' }} className="bg-[#107A44] h-full" />
                    </div>
                    <span className="text-[10px] text-[#6E907E] block mt-1">Balance: 5.8 MT remaining</span>
                  </div>
                </div>
              </div>

              {/* Contract 2: TastyBite Foods */}
              <div className="p-4 rounded-2xl bg-[#F6FAF7] border border-[#DFEDE4] hover:border-[#10B981] transition-all space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#E3ECE6] pb-2.5">
                  <div className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-xl bg-[#E0F2E9] text-[#0D472B] font-extrabold text-sm flex items-center justify-center border border-[#BDE0CC]">
                      TB
                    </div>
                    <div>
                      <h4 className="font-bold text-sm text-[#0B3A22] flex items-center gap-1.5">
                        TastyBite Foods Pvt Ltd
                        <span className="w-3.5 h-3.5 rounded-full bg-[#10B981] text-white flex items-center justify-center text-[9px]">
                          ✓
                        </span>
                      </h4>
                      <p className="text-[10.5px] text-[#557866]">
                        CNT-2024-TBF-104 • Dobbspet Puree Plant • Assigned: Lot #403 (Grade C Puree)
                      </p>
                    </div>
                  </div>

                  <div className="text-right">
                    <div className="text-base font-black text-[#0B3921]">₹18.20 / kg</div>
                    <span className="text-[10px] text-[#0D6F39] font-bold">Direct Aseptic Line</span>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 text-xs items-center">
                  <div className="sm:col-span-6">
                    <span className="text-[10px] text-[#557866] font-bold uppercase block mb-0.5">
                      Target Grade Spec
                    </span>
                    <p className="text-[#3F6350] leading-snug">
                      <strong>Grade C Processing</strong>: High Lycopene Pulp | Brix ≥ 4.2° | Bulk bin crate delivery
                    </p>
                  </div>
                  <div className="sm:col-span-6">
                    <div className="flex justify-between text-[11px] mb-1">
                      <span className="text-[#557866]">Volume: <strong>18.5 / 20 MT</strong></span>
                      <span className="font-bold text-[#0D6F39]">92.5%</span>
                    </div>
                    <div className="w-full h-2 rounded-full overflow-hidden bg-gray-200">
                      <div style={{ width: '92.5%' }} className="bg-[#107A44] h-full" />
                    </div>
                    <span className="text-[10px] text-[#6E907E] block mt-1">Final 1.5 MT slot pending</span>
                  </div>
                </div>
              </div>

              {/* Contract 3: Deccan Pure */}
              <div className="p-4 rounded-2xl bg-[#F6FAF7] border border-[#DFEDE4] hover:border-[#10B981] transition-all space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#E3ECE6] pb-2.5">
                  <div className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-xl bg-[#E0F2E9] text-[#0D472B] font-extrabold text-sm flex items-center justify-center border border-[#BDE0CC]">
                      DP
                    </div>
                    <div>
                      <h4 className="font-bold text-sm text-[#0B3A22] flex items-center gap-1.5">
                        Deccan Pure Agri-Tech
                        <span className="w-3.5 h-3.5 rounded-full bg-[#10B981] text-white flex items-center justify-center text-[9px]">
                          ✓
                        </span>
                      </h4>
                      <p className="text-[10.5px] text-[#557866]">
                        CNT-2024-DPA-442 • Bangalore Urban Hub • Assigned: Lot #405 (Grade B Table)
                      </p>
                    </div>
                  </div>

                  <div className="text-right">
                    <div className="text-base font-black text-[#0B3921]">₹24.80 / kg</div>
                    <span className="text-[10px] text-[#0D6F39] font-bold">+₹2.30 vs Yeshwanthpur</span>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 text-xs items-center">
                  <div className="sm:col-span-6">
                    <span className="text-[10px] text-[#557866] font-bold uppercase block mb-0.5">
                      Target Grade Spec
                    </span>
                    <p className="text-[#3F6350] leading-snug">
                      <strong>Grade B Table Retail</strong>: Brix 4.5° - 4.9° | Uniform 60mm | Shelf life warranty 6 days
                    </p>
                  </div>
                  <div className="sm:col-span-6">
                    <div className="flex justify-between text-[11px] mb-1">
                      <span className="text-[#557866]">Volume: <strong>14.0 / 30 MT</strong></span>
                      <span className="font-bold text-[#0D6F39]">46.6%</span>
                    </div>
                    <div className="w-full h-2 rounded-full overflow-hidden bg-gray-200">
                      <div style={{ width: '46.6%' }} className="bg-[#107A44] h-full" />
                    </div>
                    <span className="text-[10px] text-[#6E907E] block mt-1">16 MT bi-weekly schedule</span>
                  </div>
                </div>
              </div>

              {/* Contract 4: Falcon Export */}
              <div className="p-4 rounded-2xl bg-[#F6FAF7] border border-[#DFEDE4] hover:border-[#10B981] transition-all space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#E3ECE6] pb-2.5">
                  <div className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-xl bg-[#E0F2E9] text-[#0D472B] font-extrabold text-sm flex items-center justify-center border border-[#BDE0CC]">
                      FA
                    </div>
                    <div>
                      <h4 className="font-bold text-sm text-[#0B3A22] flex items-center gap-1.5">
                        Falcon Agritech Export
                        <span className="w-3.5 h-3.5 rounded-full bg-[#10B981] text-white flex items-center justify-center text-[9px]">
                          ✓
                        </span>
                      </h4>
                      <p className="text-[10.5px] text-[#557866]">
                        CNT-2024-FAL-889 • JNPT Port Cold Chain • Assigned: Lot #407 (Export Grade A+)
                      </p>
                    </div>
                  </div>

                  <div className="text-right">
                    <div className="text-base font-black text-[#0B3921]">₹34.50 / kg</div>
                    <span className="text-[10px] text-[#0D6F39] font-bold">FOB Port Sheva</span>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 text-xs items-center">
                  <div className="sm:col-span-6">
                    <span className="text-[10px] text-[#557866] font-bold uppercase block mb-0.5">
                      Target Grade Spec
                    </span>
                    <p className="text-[#3F6350] leading-snug">
                      <strong>Grade A+ Premium Export</strong>: Residual chemical: 0.0 ppm | Stem intact, calibrated 55-65mm
                    </p>
                  </div>
                  <div className="sm:col-span-6">
                    <div className="flex justify-between text-[11px] mb-1">
                      <span className="text-[#557866]">Volume: <strong>5.0 / 10 MT</strong></span>
                      <span className="font-bold text-[#0D6F39]">50.0%</span>
                    </div>
                    <div className="w-full h-2 rounded-full overflow-hidden bg-gray-200">
                      <div style={{ width: '50%' }} className="bg-[#107A44] h-full" />
                    </div>
                    <span className="text-[10px] text-[#6E907E] block mt-1">Reefer container dispatch</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Instant Smart Contract Fulfillment Protocol */}
          <div className="bg-white p-6 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="font-extrabold text-base text-[#0C3B24]">
                    Instant Smart Contract Fulfillment Protocol
                  </h3>
                  <span className="px-1.5 py-0.5 rounded bg-[#FEF3C7] text-[#92400E] font-mono font-bold text-[10px] border border-[#FDE68A]">
                    SIMULATED_DATA
                  </span>
                </div>
                <p className="text-xs text-[#537764]">
                  Lot #402 Automated Dispatch &amp; Mandi Gate Pass Sequence
                </p>
              </div>
              <span className="px-2.5 py-1 rounded-full bg-[#E5F7EC] text-[#0D6D38] text-xs font-bold border border-[#C5EBD2]">
                Stage 3 of 5 In Progress
              </span>
            </div>

            {/* 5 Step Progress Nodes */}
            <div className="grid grid-cols-1 sm:grid-cols-5 gap-2.5 pt-2">
              <div className="p-3 bg-[#EAF6EF] rounded-xl border border-[#CCE8D8] text-center">
                <span className="w-5 h-5 rounded-full bg-[#10B981] text-white flex items-center justify-center text-xs mx-auto mb-1 font-bold">
                  ✓
                </span>
                <span className="text-[10px] font-bold text-[#0D472B] block">1. AI Bio-QA Scan</span>
                <span className="text-[10px] text-[#3F6350] block mt-0.5">Grade A (94.2%)</span>
                <span className="text-[9.5px] font-bold text-[#15803D]">Done</span>
              </div>

              <div className="p-3 bg-[#EAF6EF] rounded-xl border border-[#CCE8D8] text-center">
                <span className="w-5 h-5 rounded-full bg-[#10B981] text-white flex items-center justify-center text-xs mx-auto mb-1 font-bold">
                  ✓
                </span>
                <span className="text-[10px] font-bold text-[#0D472B] block">2. Escrow Ringfence</span>
                <span className="text-[10px] text-[#3F6350] block mt-0.5">₹1.24L NABARD</span>
                <span className="text-[9.5px] font-bold text-[#15803D]">Done</span>
              </div>

              <div className="p-3 bg-[#0D472B] text-white rounded-xl text-center shadow-sm">
                <span className="w-5 h-5 rounded-full bg-white text-[#0D472B] flex items-center justify-center text-xs mx-auto mb-1 font-bold">
                  3
                </span>
                <span className="text-[10px] font-bold text-white block">3. Truck Weighbridge</span>
                <span className="text-[10px] text-[#A7F3D0] block mt-0.5">KA-07-EA-4120</span>
                <span className="text-[9.5px] font-bold text-[#86EFAC]">Active</span>
              </div>

              <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#DFEDE3] text-center opacity-70">
                <span className="w-5 h-5 rounded-full bg-gray-200 text-gray-600 flex items-center justify-center text-xs mx-auto mb-1 font-bold">
                  4
                </span>
                <span className="text-[10px] font-bold text-[#557866] block">4. APMC Cess Waiver</span>
                <span className="text-[10px] text-[#6E907E] block mt-0.5">Form-M auto generated</span>
                <span className="text-[9.5px] font-medium text-gray-500">Upcoming</span>
              </div>

              <div className="p-3 bg-[#F4F9F6] rounded-xl border border-[#DFEDE3] text-center opacity-70">
                <span className="w-5 h-5 rounded-full bg-gray-200 text-gray-600 flex items-center justify-center text-xs mx-auto mb-1 font-bold">
                  5
                </span>
                <span className="text-[10px] font-bold text-[#557866] block">5. Auto DBT Payout</span>
                <span className="text-[10px] text-[#6E907E] block mt-0.5">Direct to Bank A/C</span>
                <span className="text-[9.5px] font-medium text-gray-500">Upcoming</span>
              </div>
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-2 border-t border-[#EEF5F0] text-xs text-[#527763]">
              <span>Digital weighbridge scale telemetry stream linked to e-NAM Terminal Gateway 09 at Hosakote.</span>
              <button
                onClick={() => alert('Scale calibration ticket #WB-KLR-9942 verified (Tare: 4,270 kg).')}
                className="text-[#0D472B] font-bold hover:underline shrink-0"
              >
                Override or calibrate tare weight →
              </button>
            </div>
          </div>
        </div>

        {/* Right Sidebar Column (4 cols): Escrow Liquidity Vault & Compliance */}
        <div className="lg:col-span-4 space-y-6">
          {/* Escrow Liquidity Vault */}
          <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="w-7 h-7 rounded-lg bg-[#E8F6EE] text-[#0D472B] flex items-center justify-center">
                  <ShieldCheck className="w-4 h-4" />
                </div>
                <h3 className="font-extrabold text-sm text-[#0C3B24]">Escrow Liquidity Vault</h3>
              </div>
              <span className="px-2 py-0.5 rounded-full bg-[#E5F7EC] text-[#0D6D38] text-[10px] font-bold">
                NABARD Clearing
              </span>
            </div>

            <div className="p-4 bg-[#F4F9F6] border border-[#DEEDE3] rounded-xl">
              <span className="text-[10px] text-[#557866] uppercase font-bold tracking-wider block">
                Total Locked Escrow Reserves
              </span>
              <div className="text-3xl font-black text-[#0B3A22] mt-1">₹14,85,170</div>
              <span className="text-xs font-bold text-[#0E703B] block mt-0.5">
                ✓ 100% Protected
              </span>
              <p className="text-[10.5px] text-[#557866] mt-2 leading-relaxed">
                Section 10(1) APMC Model Act ring-fence. Buyers prepay 100% value before consignment dispatches from farm-gate.
              </p>
            </div>

            {/* Buyer Escrow List */}
            <div className="space-y-2 pt-1">
              <div className="p-2.5 rounded-xl bg-[#F6FAF7] border border-[#DFEDE4] flex items-center justify-between text-xs">
                <div>
                  <span className="font-bold text-[#0B3A22] block">Kissan Agro Foods</span>
                  <span className="text-[10px] text-[#698D7B]">Tripartite Acct #99812-NABARD</span>
                </div>
                <div className="text-right">
                  <span className="font-black text-[#0D472B] block">₹1,24,170</span>
                  <span className="text-[9.5px] text-[#15803D] font-bold">Ready for Lot #402</span>
                </div>
              </div>

              <div className="p-2.5 rounded-xl bg-[#F6FAF7] border border-[#DFEDE4] flex items-center justify-between text-xs">
                <div>
                  <span className="font-bold text-[#0B3A22] block">TastyBite Foods Pvt Ltd</span>
                  <span className="text-[10px] text-[#698D7B]">Tripartite Acct #44120-NABARD</span>
                </div>
                <div className="text-right">
                  <span className="font-black text-[#0D472B] block">₹2,10,000</span>
                  <span className="text-[9.5px] text-[#B45309] font-bold">Disbursing in Transit</span>
                </div>
              </div>

              <div className="p-2.5 rounded-xl bg-[#F6FAF7] border border-[#DFEDE4] flex items-center justify-between text-xs">
                <div>
                  <span className="font-bold text-[#0B3A22] block">Falcon Agritech Global</span>
                  <span className="text-[10px] text-[#698D7B]">Irrevocable LC #8812</span>
                </div>
                <div className="text-right">
                  <span className="font-black text-[#0D472B] block">₹6,00,000</span>
                  <span className="text-[9.5px] text-[#557866]">Cold chain locked</span>
                </div>
              </div>

              <div className="p-2.5 rounded-xl bg-[#F6FAF7] border border-[#DFEDE4] flex items-center justify-between text-xs">
                <div>
                  <span className="font-bold text-[#0B3A22] block">Deccan Pure Agri-Tech</span>
                  <span className="text-[10px] text-[#698D7B]">Tripartite Acct #10023-NABARD</span>
                </div>
                <div className="text-right">
                  <span className="font-black text-[#0D472B] block">₹3,50,000</span>
                  <span className="text-[9.5px] text-[#557866]">Weekly replenishment</span>
                </div>
              </div>
            </div>

            <button
              onClick={() => alert('Downloading official Escrow Clearing Statement PDF...')}
              className="w-full py-2 bg-[#F0F7F2] hover:bg-[#E3EFE7] text-[#0D472B] border border-[#CFE4D7] rounded-xl text-xs font-bold transition-all shadow-xs flex items-center justify-center gap-1.5"
            >
              <FileDown className="w-3.5 h-3.5" />
              <span>Download Escrow Clearing Statement (PDF)</span>
            </button>
          </div>

          {/* Supply vs Demand Ratio & Open RFQ */}
          <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-3.5">
            <div className="flex items-center justify-between">
              <h3 className="font-extrabold text-sm text-[#0C3B24]">Supply vs Demand Ratio</h3>
              <span className="text-[10.5px] font-mono text-[#557866]">Real-time Kolar Belt</span>
            </div>

            {/* Gauges */}
            <div className="space-y-2 text-xs">
              <div>
                <div className="flex justify-between text-[11px] mb-1">
                  <span className="font-bold text-[#0B3A22]">Grade A (Firmness Deficit)</span>
                  <span className="font-bold text-[#15803D]">+₹2.20/kg</span>
                </div>
                <div className="flex justify-between text-[10px] text-[#557866]">
                  <span>Allocated: 22.0 MT</span>
                  <span className="font-bold text-[#DC2626]">Unfilled Institutional RFQ: 7.5 MT</span>
                </div>
              </div>

              <div>
                <div className="flex justify-between text-[11px] mb-1">
                  <span className="font-bold text-[#0B3A22]">Grade B (Retail Table Brix 4.8+)</span>
                  <span className="font-bold text-[#0D6F39]">100% Balanced</span>
                </div>
                <div className="flex justify-between text-[10px] text-[#557866]">
                  <span>Allocated: 16.0 MT</span>
                  <span>Zero backlog</span>
                </div>
              </div>

              <div>
                <div className="flex justify-between text-[11px] mb-1">
                  <span className="font-bold text-[#0B3A22]">Grade C (Puree &amp; Sundried)</span>
                  <span className="font-bold text-[#B45309]">Surplus (+1.8 MT)</span>
                </div>
                <div className="flex justify-between text-[10px] text-[#557866]">
                  <span>Allocated: 7.2 MT</span>
                  <span>Open for TastyBite Puree top-up</span>
                </div>
              </div>
            </div>

            {/* Open RFQ Box */}
            <div className="p-3.5 rounded-xl bg-[#DCFCE7] border border-[#86EFAC] space-y-2">
              <div className="flex items-center gap-1.5 text-xs font-bold text-[#15803D]">
                <Sparkles className="w-3.5 h-3.5" />
                <span>Grade A Premium Open RFQ</span>
              </div>
              <p className="text-[11px] text-[#166534] leading-relaxed">
                Bangalore Yeshwanthpur cold chain cluster opened spot tender for 5,000 kg Grade A at <strong>₹31.00/kg</strong>. You have 2,500 kg available in Lot #402.
              </p>
              <div className="flex items-center gap-2 pt-1">
                <button
                  onClick={() => alert('Lot #402 allocated to Bangalore Yeshwanthpur Tender #RFQ-5512 at ₹31.00/kg.')}
                  className="flex-1 py-1.5 bg-[#0D472B] text-white rounded-lg text-xs font-bold"
                >
                  Allocate Lot #402
                </button>
                <button
                  onClick={() => alert('RFQ dismissed.')}
                  className="px-3 py-1.5 bg-white text-gray-700 rounded-lg text-xs font-medium"
                >
                  Dismiss
                </button>
              </div>
            </div>
          </div>

          {/* APMC & e-NAM Compliance */}
          <div className="bg-white p-5 rounded-2xl border border-[#DFEBE3] shadow-soft space-y-3">
            <h3 className="font-extrabold text-sm text-[#0C3B24]">APMC &amp; e-NAM Compliance</h3>

            <div className="space-y-2 text-xs">
              <button
                onClick={() => alert('Aadhaar e-Sign status: 5/5 executed with UIDAI timestamp.')}
                className="w-full p-2.5 bg-[#F4F9F6] hover:bg-[#EBF5EF] border border-[#DEEDE3] rounded-xl text-left flex items-center justify-between transition-colors"
              >
                <div>
                  <span className="font-bold text-[#0D3B23] block">Verify Digital e-Signatures</span>
                  <span className="text-[10px] text-[#557866]">Aadhaar e-Sign active on 5 contracts</span>
                </div>
                <ChevronRight className="w-4 h-4 text-[#557866]" />
              </button>

              <button
                onClick={() => alert('APMC Form-M Cess Exemption #M-KLR-2024-91 valid.')}
                className="w-full p-2.5 bg-[#F4F9F6] hover:bg-[#EBF5EF] border border-[#DEEDE3] rounded-xl text-left flex items-center justify-between transition-colors"
              >
                <div>
                  <span className="font-bold text-[#0D3B23] block">APMC Form-M Cess Exemption</span>
                  <span className="text-[10px] text-[#557866]">FPO Direct Sale 0% Mandi Cess Cleared</span>
                </div>
                <ChevronRight className="w-4 h-4 text-[#557866]" />
              </button>

              <button
                onClick={() => alert('Cryptographic weighbridge certificate generated for truck KA-07-EA-4120.')}
                className="w-full p-2.5 bg-[#F4F9F6] hover:bg-[#EBF5EF] border border-[#DEEDE3] rounded-xl text-left flex items-center justify-between transition-colors"
              >
                <div>
                  <span className="font-bold text-[#0D3B23] block">Weighbridge Certificate Generator</span>
                  <span className="text-[10px] text-[#557866]">Cryptographic weight stamp for truck KA-07</span>
                </div>
                <ChevronRight className="w-4 h-4 text-[#557866]" />
              </button>
            </div>

            <p className="text-[10px] text-[#698D7B] italic border-t border-[#EDF4EF] pt-2">
              All transactions operate under e-NAM Inter-State Trade Regulations &amp; Karnataka APMC Act § 108.
            </p>
          </div>
        </div>
      </div>

      {/* Footer */}
      <DisclaimerBanner />

      {/* Draft Contract Modal */}
      <Modal
        isOpen={showDraftModal}
        onClose={() => setShowDraftModal(false)}
        title="Draft Tripartite Smart Contract"
        subtitle="Regulated e-NAM & NABARD Direct Off-take agreement"
      >
        <div className="space-y-3 text-xs text-[#204733]">
          <div>
            <label className="font-bold text-[#0D472B] block mb-1">Procuring Buyer</label>
            <select className="w-full bg-[#F4F9F6] border border-[#CFE4D7] p-2 rounded-lg text-xs">
              <option>Kissan Agro Foods (India) Pvt. Ltd.</option>
              <option>TastyBite Foods Ltd.</option>
              <option>Deccan Pure Agri-Tech</option>
              <option>Falcon Agritech Export Global</option>
            </select>
          </div>
          <div>
            <label className="font-bold text-[#0D472B] block mb-1">Target Lot &amp; Volume</label>
            <select className="w-full bg-[#F4F9F6] border border-[#CFE4D7] p-2 rounded-lg text-xs">
              <option>Lot #402 — 2,500 kg Grade A/B</option>
              <option>Lot #405 — 3,100 kg Grade B</option>
            </select>
          </div>
          <div>
            <label className="font-bold text-[#0D472B] block mb-1">Escrow Deposit Condition</label>
            <input
              type="text"
              readOnly
              value="100% Pre-funded into NABARD Tripartite Account"
              className="w-full bg-gray-100 border border-gray-300 p-2 rounded-lg text-xs font-mono"
            />
          </div>
          <button
            onClick={() => {
              alert('Smart Contract draft initialized! Contract Code: CNT-2024-NEW-099. Sent for buyer e-Signature.');
              setShowDraftModal(false);
            }}
            className="w-full py-2.5 bg-[#0D472B] text-white font-bold rounded-xl mt-2"
          >
            Create &amp; Sign Contract
          </button>
        </div>
      </Modal>
    </div>
  );
};

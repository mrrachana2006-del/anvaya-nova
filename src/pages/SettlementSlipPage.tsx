import React, { useState } from 'react';
import {
  ArrowLeft,
  Printer,
  Download,
  Share2,
  ShieldCheck,
  CheckCircle2,
  FileText,
  Building2,
  Scale,
  Sparkles,
  ExternalLink,
  Lock,
  QrCode,
} from 'lucide-react';
import { PageId } from '../data/types';
import agristackQr from '../assets/images/agristack_qr.png';
import slipInspection from '../assets/images/slip_inspection.png';

interface SettlementSlipProps {
  onNavigate: (page: PageId) => void;
}

export const SettlementSlipPage: React.FC<SettlementSlipProps> = ({
  onNavigate,
}) => {
  const [printSuccess, setPrintSuccess] = useState(false);

  const handlePrint = () => {
    window.print();
    setPrintSuccess(true);
    setTimeout(() => setPrintSuccess(false), 3000);
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div className="rounded-xl border-2 border-amber-400 bg-amber-50 px-4 py-3 text-center">
        <p className="text-sm font-extrabold text-amber-900">DEMONSTRATION DATA — NOT A REAL SETTLEMENT</p>
        <p className="text-[11px] text-amber-800 mt-1">
          This slip is a layout illustration. No payment, escrow transfer, e-NAM clearing, UPI/NEFT
          release, GST invoice or statutory declaration has occurred. Do not use as proof of payment.
        </p>
      </div>
      {/* Top Header Bar */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <button
            onClick={() => onNavigate('procurement')}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-50 text-indigo-600 hover:bg-slate-100 text-xs font-bold transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Back to Buyer Matching</span>
          </button>
          <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 text-xs font-bold border border-emerald-200">
            <span className="w-2 h-2 rounded-full bg-emerald-600" />
            DEMONSTRATION — no real payment occurred
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handlePrint}
            className="px-3.5 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold shadow-xs transition-all flex items-center gap-1.5"
          >
            <Printer className="w-3.5 h-3.5 text-indigo-200" />
            <span>Print / Save PDF</span>
          </button>
          <button
            onClick={() => alert('Downloading signed commercial settlement CSV (Ref: INV-KAF-2024-0892)...')}
            className="px-3 py-1.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 text-xs font-bold hover:bg-slate-100 transition-all flex items-center gap-1"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Download Signed CSV</span>
          </button>
          <button
            onClick={() => alert('Sharing verified settlement slip via encrypted WhatsApp notification to +91 9845X XXXXX...')}
            className="p-2 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 hover:bg-slate-100 transition-all"
            title="Share via WhatsApp/Email"
          >
            <Share2 className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Settlement Status Sub-bar */}
      <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <span className="px-2.5 py-1 rounded-md bg-emerald-600 text-white font-extrabold text-[11px] tracking-wide flex items-center gap-1">
            <span className="w-2 h-2 rounded-full bg-white animate-pulse" />
            ESCROW SETTLED &amp; DISBURSED
          </span>
          <span className="text-slate-600 font-mono">
            Txn Hash: <strong className="text-slate-900">0x9b3f4a7c8812e9b01</strong>
          </span>
          <span>•</span>
          <span className="text-slate-900">Instant UPI/NEFT Escrow Release</span>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => alert('Scale Ticket #WB-KLR-9942: Gross 5,420 kg, Tare 4,270 kg, Net 1,150 kg.')}
            className="px-2.5 py-1 bg-white hover:bg-slate-50 border border-slate-200 text-indigo-600 rounded-lg font-bold text-[11px]"
          >
            Weighbridge Ticket
          </button>
          <button
            onClick={() => alert('Biometric audit token verified: e-NAM UIDAI 8841-KLR-24.')}
            className="px-2.5 py-1 bg-white hover:bg-slate-50 border border-slate-200 text-indigo-600 rounded-lg font-bold text-[11px]"
          >
            Biometric Audit
          </button>
        </div>
      </div>

      {/* Official Settlement Slip Document Container */}
      <div className="bg-white rounded-3xl border border-slate-200 shadow-xl p-6 md:p-8 space-y-6 print:border-none print:shadow-none text-slate-900">
        {/* Document Header */}
        <div className="flex flex-col sm:flex-row justify-between gap-6 pb-6 border-b border-slate-100">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <div className="w-9 h-9 rounded-xl bg-indigo-600 text-white flex items-center justify-center font-bold">
                AN
              </div>
              <div>
                <h2 className="text-xl font-extrabold tracking-tight text-slate-900">ANVAYA NOVA</h2>
                <span className="text-[10px] font-bold text-emerald-700 uppercase tracking-wider block">
                  AGRITECH BIO-QUALITY
                </span>
              </div>
            </div>
            <p className="text-xs font-semibold text-slate-600 pt-1">
              National Mandate APMC Clearing Engine &amp; Escrow Settlement Protocol
            </p>
            <div className="flex flex-wrap gap-2 text-[10.5px] text-slate-500 font-mono pt-0.5">
              <span>GSTIN: <strong>29AAICA4901G1ZS</strong></span>
              <span>•</span>
              <span>Yard License: <strong>KLR-APMC-PROC-9912</strong></span>
              <span>•</span>
              <span>e-NAM Node ID: <strong>KAR-KOL-02</strong></span>
            </div>
          </div>

          <div className="flex items-start gap-4">
            <div className="text-right">
              <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-extrabold text-[10px] uppercase tracking-wider">
                COMMERCIAL SETTLEMENT SLIP
              </span>
              <span className="block text-[10px] text-slate-500 font-mono mt-1">
                ORIGINAL FOR BUYER • TRIPLICATE FOR GROWER
              </span>
              <div className="font-mono text-xs font-bold text-slate-900 mt-1.5">
                Invoice Ref: INV-KAF-2024-0892
              </div>
              <div className="text-[10.5px] text-slate-500">
                Date: <strong>24 Oct 2024, 02:45 PM IST</strong>
              </div>
            </div>

            <div className="w-20 h-20 bg-emerald-50 rounded-xl border border-slate-200 flex items-center justify-center shrink-0 p-1">
              <img
                src={agristackQr}
                alt="AgriStack Verified QR"
                className="w-full h-full object-contain"
              />
            </div>
          </div>
        </div>

        {/* Regulatory Clearance Badges */}
        <div className="flex flex-wrap items-center justify-between gap-2 p-3 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-700">
          <span className="flex items-center gap-1.5 font-medium">
            <ShieldCheck className="w-4 h-4 text-emerald-500" />
            NABARD Agri-Escrow Clearing Node: <strong>NAB-ESC-88219</strong>
          </span>
          <span className="flex items-center gap-1.5 font-medium">
            <span className="w-2 h-2 rounded-full bg-emerald-500" />
            e-NAM Unified Indian Agri-Mandi Clearing Protocol Compliant
          </span>
          <span className="text-[10.5px] text-slate-500 font-mono">
            Section 10(1) Tax Exemption Applicable (Produce)
          </span>
        </div>

        {/* Two Parties Box: Buyer & Farmer */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* Buyer */}
          <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">
                PROCURING BUYER (INSTITUTIONAL OFF-TAKER)
              </span>
              <span className="px-2 py-0.5 rounded bg-gray-100 text-gray-700 text-[10px] font-bold">
                Contract Off-Take
              </span>
            </div>
            <h3 className="font-extrabold text-sm text-slate-900">
              Kissan Agro Foods (India) Pvt. Ltd.
            </h3>
            <p className="text-xs text-slate-600 leading-snug">
              Processing Plant Unit #4, Hosakote Industrial Area<br />
              Bangalore Rural District, Karnataka – 562114
            </p>
            <div className="grid grid-cols-2 gap-2 text-[11px] pt-1 text-slate-700 border-t border-slate-200">
              <div>
                <span className="text-slate-500 block text-[10px]">Corporate GSTIN</span>
                <strong className="font-mono">29AAACK4920M1Z8</strong>
              </div>
              <div>
                <span className="text-slate-500 block text-[10px]">Procurement Officer</span>
                <strong>Rajesh V. (Proc-Ops #14)</strong>
              </div>
            </div>
          </div>

          {/* Farmer */}
          <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">
                REGISTERED FARMER / PRODUCER
              </span>
              <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 text-[10px] font-bold">
                e-NAM KYC Active
              </span>
            </div>
            <h3 className="font-extrabold text-sm text-slate-900">Ramesh Kumar</h3>
            <p className="text-xs text-slate-600 leading-snug">
              Farm Plot #3, Srinivaspur Horticultural Block<br />
              Kolar District, Karnataka – 563135
            </p>
            <div className="grid grid-cols-2 gap-2 text-[11px] pt-1 text-slate-700 border-t border-slate-200">
              <div>
                <span className="text-slate-500 block text-[10px]">AgriStack Farmer ID</span>
                <strong className="font-mono">KA-KLR-2024-8841</strong>
              </div>
              <div>
                <span className="text-slate-500 block text-[10px]">Escrow Linked Acc</span>
                <strong className="font-mono">SBI A/C ...8019 (DBT Ready)</strong>
              </div>
            </div>
          </div>
        </div>

        {/* Inward Dispatch & Weighbridge Metadata */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-4 bg-slate-50 border border-slate-200 rounded-2xl text-xs">
          <div>
            <span className="text-[10px] text-slate-500 font-semibold block uppercase">
              Commodity &amp; Variety
            </span>
            <span className="font-extrabold text-xs text-slate-900 block mt-0.5">
              Shivam / US-440 Tomato
            </span>
            <span className="text-[10.5px] text-slate-500">Lot Ref #402 • Fresh Harvest</span>
          </div>

          <div>
            <span className="text-[10px] text-slate-500 font-semibold block uppercase">
              Inward APMC Weighbridge
            </span>
            <span className="font-extrabold text-xs text-slate-900 block mt-0.5">
              Kolar Gate #02 Electronic
            </span>
            <span className="text-[10.5px] text-slate-500">Slip: WB-KLR-9942</span>
          </div>

          <div>
            <span className="text-[10px] text-slate-500 font-semibold block uppercase">
              Vehicle Log (Inward)
            </span>
            <span className="font-extrabold text-xs text-slate-900 block mt-0.5">
              KA-07-EA-4120
            </span>
            <span className="text-[10.5px] text-slate-500">Tata 407 (54 Crates)</span>
          </div>

          <div className="text-right sm:text-left">
            <span className="text-[10px] text-slate-500 font-semibold block uppercase">
              Net Certified Produce
            </span>
            <span className="font-black text-lg text-emerald-700 block mt-0.5">
              1,150.00 <span className="text-xs">kg</span>
            </span>
          </div>
        </div>

        {/* Bio-Quality Computer Vision Inspection Log */}
        <div className="p-5 bg-white rounded-2xl border border-slate-200 space-y-3">
          <div className="flex items-center justify-between border-b border-slate-100 pb-2 text-xs">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-emerald-500" />
              <h4 className="font-bold text-slate-900">
                Bio-Quality Computer Vision Inspection Log
              </h4>
              <span className="px-1.5 py-0.5 rounded bg-amber-50 text-amber-800 font-mono font-bold text-[10px] border border-amber-200">
                SIMULATED_DATA
              </span>
            </div>
            <span className="font-mono text-[10.5px] text-slate-500">
              Scan Engine: Anvaya Nova Spectral V4.2
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-center">
            {/* Thumbnail */}
            <div className="md:col-span-4 rounded-xl overflow-hidden border border-slate-200">
              <img
                src={slipInspection}
                alt="Computer Vision Inspection Log"
                className="w-full h-auto object-cover"
              />
            </div>

            {/* 6 Bio-Quality Metrics */}
            <div className="md:col-span-8 grid grid-cols-3 gap-2.5 text-xs">
              <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-200">
                <span className="text-[10px] text-slate-500 block">Avg. Firmness Index</span>
                <span className="text-base font-extrabold text-slate-900 block mt-0.5">
                  4.1 <span className="text-[10px] text-slate-500">kg/cm²</span>
                </span>
                <span className="text-[9.5px] text-emerald-700 font-bold">✓ Retail Grade B Standard</span>
              </div>

              <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-200">
                <span className="text-[10px] text-slate-500 block">Total Soluble Solids (Brix)</span>
                <span className="text-base font-extrabold text-slate-900 block mt-0.5">
                  4.8 <span className="text-[10px] text-slate-500">°Bx</span>
                </span>
                <span className="text-[9.5px] text-emerald-700 font-bold">✓ Optimal Puree Yield</span>
              </div>

              <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-200">
                <span className="text-[10px] text-slate-500 block">Surface Defect Ratio</span>
                <span className="text-base font-extrabold text-slate-900 block mt-0.5">2.1%</span>
                <span className="text-[9.5px] text-slate-500">Below 5% Rejection Threshold</span>
              </div>

              <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-200">
                <span className="text-[10px] text-slate-500 block">Moisture Content</span>
                <span className="text-base font-extrabold text-slate-900 block mt-0.5">94.2%</span>
                <span className="text-[9.5px] text-slate-500">Equilibrated Harvest Ambient</span>
              </div>

              <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-200">
                <span className="text-[10px] text-slate-500 block">Color Maturity (Hunter Lab)</span>
                <span className="text-base font-extrabold text-slate-900 block mt-0.5">a/b 2.2</span>
                <span className="text-[9.5px] text-slate-500">Deep Red Semi-Ripened</span>
              </div>

              <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-200">
                <span className="text-[10px] text-slate-500 block">Assigned Bio-Grade</span>
                <span className="text-base font-black text-emerald-700 block mt-0.5">Dual B+C</span>
                <span className="text-[9.5px] text-emerald-700 font-bold">Bifurcated Allocation</span>
              </div>
            </div>
          </div>
        </div>

        {/* Physical Weighbridge Custody Transfer Log (Gate #02) */}
        <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200 space-y-2">
          <div className="flex items-center justify-between text-xs">
            <span className="font-bold text-slate-900">
              Physical Weighbridge Custody Transfer Log (Gate #02)
            </span>
            <span className="text-[10.5px] font-mono text-slate-500">
              Tare Calibration Valid • ISO/IEC 17025
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs pt-1">
            <div className="p-2.5 bg-white rounded-xl border border-slate-200">
              <span className="text-[10px] text-slate-500 block">Gross Vehicle Mass</span>
              <span className="font-black text-sm text-slate-900 mt-0.5 block">5,420.00 kg</span>
            </div>
            <div className="p-2.5 bg-white rounded-xl border border-slate-200">
              <span className="text-[10px] text-slate-500 block">Tare Mass (Truck + Crates)</span>
              <span className="font-black text-sm text-slate-900 mt-0.5 block">4,270.00 kg</span>
            </div>
            <div className="p-2.5 bg-white rounded-xl border border-slate-200">
              <span className="text-[10px] text-slate-500 block">Calculated Net Inward</span>
              <span className="font-black text-sm text-emerald-700 mt-0.5 block">1,150.00 kg</span>
            </div>
            <div className="p-2.5 bg-white rounded-xl border border-slate-200">
              <span className="text-[10px] text-slate-500 block">Empty Crates Deposited</span>
              <span className="font-black text-sm text-slate-900 mt-0.5 block">54 Units</span>
            </div>
          </div>
        </div>

        {/* Line Item Billing Table */}
        <div className="overflow-x-auto rounded-2xl border border-slate-200">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-600 font-bold border-b border-slate-200">
              <tr>
                <th className="py-3 px-4">Item # / Bio-Grade Description</th>
                <th className="py-3 px-4">Quality Attribute Baseline</th>
                <th className="py-3 px-4 text-right">Net Qty (kg)</th>
                <th className="py-3 px-4 text-right">Agreed Rate (₹/kg)</th>
                <th className="py-3 px-4 text-right">Gross Value (INR)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-900">
              <tr className="hover:bg-slate-50">
                <td className="py-3 px-4">
                  <div className="font-bold text-slate-900">
                    Grade B: Table Retail / Semi-Processing Tomato
                  </div>
                  <div className="text-[10.5px] text-slate-500">
                    Contract Off-take Baseline Allocation
                  </div>
                </td>
                <td className="py-3 px-4 text-[11px] text-slate-600">
                  Firmness 4.1 kg/cm² • Brix 4.8°Bx<br />
                  <span className="text-emerald-700">Defect 2.1% (Within Tier 1 Limit)</span>
                </td>
                <td className="py-3 px-4 text-right font-mono font-bold">800.00</td>
                <td className="py-3 px-4 text-right font-mono">₹24.00</td>
                <td className="py-3 px-4 text-right font-mono font-extrabold text-slate-900">
                  ₹19,200.00
                </td>
              </tr>

              <tr className="hover:bg-slate-50">
                <td className="py-3 px-4">
                  <div className="font-bold text-slate-900">
                    Grade C: Direct Puree / Aseptic Processing Tomato
                  </div>
                  <div className="text-[10.5px] text-slate-500">
                    Off-take authorized industrial divergence
                  </div>
                </td>
                <td className="py-3 px-4 text-[11px] text-slate-600">
                  Firmness 3.0 kg/cm² • High Lycopene<br />
                  <span className="text-emerald-700">Sound Pulp • Zero Fermentation</span>
                </td>
                <td className="py-3 px-4 text-right font-mono font-bold">350.00</td>
                <td className="py-3 px-4 text-right font-mono">₹18.50</td>
                <td className="py-3 px-4 text-right font-mono font-extrabold text-slate-900">
                  ₹6,475.00
                </td>
              </tr>

              {/* Subtotal row */}
              <tr className="bg-slate-50 font-bold">
                <td colSpan={2} className="py-3 px-4 text-sm text-slate-900">
                  Gross Produce Subtotal (Weight Verified)
                </td>
                <td className="py-3 px-4 text-right font-mono text-sm text-slate-900">
                  1,150.00 kg
                </td>
                <td className="py-3 px-4 text-right font-mono text-sm">—</td>
                <td className="py-3 px-4 text-right font-mono text-base font-black text-slate-900">
                  ₹25,675.00
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        {/* Financial Reconciliation & Payout */}
        <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-stretch">
          {/* Statutory Mandate & Buyer Charges (7 cols) */}
          <div className="md:col-span-7 p-5 bg-slate-50 rounded-2xl border border-slate-200 space-y-3">
            <h4 className="font-bold text-xs text-slate-900 flex items-center gap-1.5 uppercase tracking-wider">
              <Building2 className="w-4 h-4 text-emerald-500" />
              Statutory Mandate &amp; Buyer Charges
            </h4>

            <div className="space-y-2 text-xs">
              <div className="flex justify-between">
                <div>
                  <span className="text-slate-600 block">
                    APMC Market User Fee / Mandi Cess (0.6% on ₹25,675)
                  </span>
                  <span className="text-[10px] text-emerald-700">
                    ✓ Borne fully by Kissan Agro Foods (Exempt from farmer payout under Karnataka APMC Contract Rules)
                  </span>
                </div>
                <span className="font-mono font-bold text-slate-900">+₹154.05</span>
              </div>

              <div className="flex justify-between border-t border-slate-200 pt-2">
                <div>
                  <span className="text-slate-600 block">
                    Plastic Crates Deposit Reconciliation (54 crates)
                  </span>
                  <span className="text-[10px] text-slate-500">
                    Circular exchange pool: 54 crates credited to farmer ledger for cycle #24
                  </span>
                </div>
                <span className="font-mono font-bold text-slate-900">₹0.00</span>
              </div>

              <div className="flex justify-between border-t border-slate-200 pt-2">
                <div>
                  <span className="text-slate-600 block">
                    NABARD Digital Loading &amp; Inward Logistics Grant
                  </span>
                </div>
                <span className="font-mono font-bold text-emerald-700">Waived (-₹0.00)</span>
              </div>

              <div className="flex justify-between border-t border-slate-200 pt-2 text-xs font-bold text-slate-900">
                <span>Total Obligation Borne by Buyer (incl. Mandi Cess):</span>
                <span className="font-mono text-sm">₹25,829.05</span>
              </div>
            </div>
          </div>

          {/* Farmer Net Payout Box (Dark Indigo 5 cols) */}
          <div className="md:col-span-5 p-5 bg-indigo-600 text-white rounded-2xl border border-indigo-700 shadow-md flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-1">
                <span className="text-[11px] font-bold uppercase tracking-wider text-indigo-200">
                  TOTAL NET PAYOUT TO FARMER
                </span>
                <span className="px-2 py-0.5 rounded-full bg-emerald-600 text-white text-[10px] font-bold">
                  Disbursed 100%
                </span>
              </div>
              <div className="text-3xl md:text-4xl font-black text-white mt-2 leading-none">
                ₹25,675.00
              </div>
              <p className="text-[11px] text-indigo-200 mt-1.5 font-medium italic">
                Twenty-Five Thousand Six Hundred Seventy-Five Rupees Only
              </p>
            </div>

            <div className="pt-4 border-t border-white/15 space-y-1 text-xs text-indigo-300 font-mono">
              <div className="flex justify-between">
                <span>Direct Benefit Transfer UTR:</span>
                <strong className="text-white">AXIS24108849201</strong>
              </div>
              <div className="flex justify-between">
                <span>Destination:</span>
                <span className="text-white">Ramesh Kumar (SBI Kolar - A/C ...8019)</span>
              </div>
              <div className="flex justify-between">
                <span>Disbursement Timestamp:</span>
                <span className="text-white">24-Oct-2024, 14:42:18 IST</span>
              </div>
            </div>
          </div>
        </div>

        {/* Tripartite Regulatory & Quality Sign-Off */}
        <div className="p-5 bg-slate-50 rounded-2xl border border-slate-200 space-y-3">
          <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">
            TRIPARTITE REGULATORY &amp; QUALITY SIGN-OFF
          </span>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-center">
            {/* QA Inspector */}
            <div className="p-3 bg-white rounded-xl border border-slate-200 space-y-1">
              <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-mono text-[9px] font-bold uppercase block">
                CERTIFIED QA INWARD • KISSAN AGRO LABS #04
              </span>
              <h5 className="font-extrabold text-xs text-slate-900 pt-1">N. Swaminathan</h5>
              <p className="text-[10.5px] text-slate-500">Lead QA Inspector • Kissan Agro Foods</p>
            </div>

            {/* AI Gatekeeper */}
            <div className="p-3 bg-white rounded-xl border border-slate-200 space-y-1">
              <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-mono text-[9px] font-bold uppercase block">
                AI GATEKEEPER CLEARED • ANVAYA NOVA CORE #KA02
              </span>
              <h5 className="font-extrabold text-xs text-slate-900 pt-1">Dr. K. Rathore</h5>
              <p className="text-[10.5px] text-slate-500">APMC Tech Clearing Registrar • Kolar Mandi</p>
            </div>

            {/* Farmer */}
            <div className="p-3 bg-white rounded-xl border border-slate-200 space-y-1">
              <span className="px-2 py-0.5 rounded bg-amber-50 text-amber-800 font-mono text-[9px] font-bold uppercase block">
                e-NAM OTP VERIFIED • TOKEN: 8841-KLR-24
              </span>
              <h5 className="font-extrabold text-xs text-slate-900 pt-1">Ramesh Kumar (Farmer)</h5>
              <p className="text-[10.5px] text-slate-500">Digital Acknowledgment Accepted</p>
            </div>
          </div>
        </div>

        {/* Legal Disclaimers & Escrow Assurance */}
        <div className="space-y-2 text-[10.5px] text-slate-500 leading-relaxed border-t border-slate-200 pt-4">
          <p>
            <strong>Statutory Declaration:</strong> This document represents an electronic tax invoice and digital escrow commercial settlement slip generated automatically via the Anvaya Nova Clearing Engine under the Unified e-NAM Framework &amp; NABARD Direct Farmer Payout Guidelines. Income from the sale of unprocessed agricultural produce is exempt from Income Tax in India under Section 10(1) of the Income-tax Act, 1961.
          </p>
          <p>
            <strong>Escrow Assurance:</strong> Total buyer reserve committed was ₹1,50,000.00. Post disbursement of ₹25,829.05, remaining institutional off-take reserve balance for Kissan Agro Foods stands at <strong>₹1,24,170.95</strong> held in NABARD Escrow Account #ESC-KAF-009.
          </p>
        </div>

        {/* Footer Audit Stamp */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-2 border-t border-slate-200 pt-3 text-[10.5px] text-slate-500">
          <span>Institutional Agri-Trade Settlement Gateway • Encrypted Audit Node</span>
          <span>Verified via APMC National Mandate &amp; NABARD Unified Framework</span>
        </div>
      </div>
    </div>
  );
};
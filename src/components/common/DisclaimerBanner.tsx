import React from 'react';
import { Info } from 'lucide-react';

interface DisclaimerBannerProps {
  variant?: 'full' | 'compact' | 'statutory';
  className?: string;
}

export const DisclaimerBanner: React.FC<DisclaimerBannerProps> = ({
  variant = 'full',
  className = '',
}) => {
  if (variant === 'compact') {
    return (
      <div
        className={`flex items-start gap-2 bg-[#E7F3EC] border border-[#CFE7D8] text-[#244C37] rounded-xl p-3 text-xs leading-relaxed ${className}`}
      >
        <Info className="w-4 h-4 text-[#166534] shrink-0 mt-0.5" />
        <p>
          <span className="font-semibold">Data notice:</span> Market prices are reported Agmarknet observations where labelled. Prices may not represent live spot bidding.
        </p>
      </div>
    );
  }

  if (variant === 'statutory') {
    return (
      <div
        className={`bg-[#E8F3EC] border border-[#D2E7DB] rounded-2xl p-4 flex flex-col md:flex-row items-start md:items-center justify-between gap-4 text-xs text-[#2A4D3B] ${className}`}
      >
        <div className="flex items-start gap-3">
          <div className="w-8 h-8 rounded-lg bg-white/70 border border-[#BEDECB] flex items-center justify-center shrink-0 text-[#125835]">
            <Info className="w-4 h-4" />
          </div>
          <div>
            <h4 className="font-bold text-[11px] tracking-wider uppercase text-[#124B2E] mb-0.5">
              Statutory Technical Disclaimer
            </h4>
            <p className="text-[#3F5E4E] leading-relaxed max-w-4xl">
              Image-based AI computer vision analysis evaluates visible external morphological characteristics and spectral surface signatures only. It does not establish internal quality, hidden core microbial contamination, pest larvae colonization, or chemical/pesticide residue levels. Adhere to official FSSAI/ICAR lab testing protocols before commercial dispatch.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0 self-end md:self-center">
          <span className="px-2.5 py-1 bg-white/80 border border-[#CBE0D3] rounded-md font-mono text-[10px] text-[#275940]">
            Not a lab test
          </span>
          <span className="px-2.5 py-1 bg-white/80 border border-[#CBE0D3] rounded-md font-mono text-[10px] text-[#275940]">
            Not AGMARK certified
          </span>
        </div>
      </div>
    );
  }

  return (
    <footer
      className={`bg-[#E6F3EB] border border-[#CCE4D5] rounded-2xl p-3.5 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[#2F5441] ${className}`}
    >
      <div className="flex items-center gap-2 text-center sm:text-left">
        <Info className="w-4 h-4 text-[#156E3B] shrink-0" />
        <span>
          <strong className="text-[#134D2C]">Data & demonstration notice:</strong> Market prices are
          official Agmarknet observations where labelled. Computer-vision classifications, processing
          estimates and other prototype outputs are demonstration results — not laboratory tests,
          price guarantees or financial advice.
        </span>
      </div>
      <div className="text-[11px] text-[#3E6551] font-mono shrink-0">
        Sources labelled per module
      </div>
    </footer>
  );
};


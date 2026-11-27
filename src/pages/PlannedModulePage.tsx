import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Construction, ListChecks, ShieldCheck } from 'lucide-react';
import { PageHeader, SectionCard, Notice, Button } from '../components/ui';
import { PageId } from '../data/types';
import { PAGE_PATHS } from '../app/paths';
import { useNavigate } from 'react-router-dom';

export interface LiveCapability {
  label: string;
  description: string;
  /** Where the working implementation lives, if it is already built. */
  page?: PageId;
}

export interface PlannedModuleProps {
  title: string;
  eyebrow: string;
  subtitle: string;
  phase: string;
  summary: string;
  icon: React.ReactNode;
  planned: string[];
  live: LiveCapability[];
  /** Optional related module the user can open right now. */
  related?: { label: string; page: PageId };
  /** Extra, module-specific honesty note. */
  caveat?: React.ReactNode;
}

/**
 * Honest placeholder for a module whose backend is scheduled for a later phase.
 *
 * It deliberately shows **no** sample prices, buyers or certificates: a stub that looked complete
 * would be indistinguishable from fabricated data. Instead it states what is already live and what
 * will be built, and links to the parts that work today.
 */
export const PlannedModulePage: React.FC<PlannedModuleProps> = ({
  title,
  eyebrow,
  subtitle,
  phase,
  summary,
  icon,
  planned,
  live,
  related,
  caveat,
}) => {
  const navigate = useNavigate();

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={eyebrow}
        title={title}
        subtitle={subtitle}
        icon={icon}
        actions={
          related && (
            <Button
              onClick={() => navigate(PAGE_PATHS[related.page])}
              trailingIcon={<ArrowRight className="h-4 w-4" />}
            >
              {related.label}
            </Button>
          )
        }
        meta={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#FDE68A] bg-[#FEF3C7] px-2.5 py-1 text-[10.5px] font-extrabold uppercase tracking-wider text-[#92400E]">
            <Construction className="h-3 w-3" aria-hidden />
            Scheduled · {phase}
          </span>
        }
      />

      <Notice tone="neutral" title="This page is intentionally empty of sample records">
        {summary}
      </Notice>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard
          title="Already working in this build"
          subtitle="Verified functionality you can use right now"
          icon={<ShieldCheck className="h-5 w-5" />}
          flushBody
        >
          <ul className="divide-y divide-[#EEF5F0]">
            {live.map((item) => (
              <li key={item.label} className="px-5 py-3">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-bold text-[#0D3B23]">{item.label}</p>
                    <p className="mt-0.5 text-[11px] leading-relaxed text-[#527663]">
                      {item.description}
                    </p>
                  </div>
                  {item.page && (
                    <Link
                      to={PAGE_PATHS[item.page]}
                      className="shrink-0 rounded-lg border border-[#C6EAD3] bg-[#E7F6ED] px-2 py-1 text-[10.5px] font-bold text-[#0F6E38] hover:bg-[#D9F0E3]"
                    >
                      Open
                    </Link>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </SectionCard>

        <SectionCard
          title="Planned in the delivery roadmap"
          subtitle="No mock values will stand in for these capabilities"
          icon={<ListChecks className="h-5 w-5" />}
          flushBody
        >
          <ul className="space-y-2.5 p-5">
            {planned.map((item) => (
              <li key={item} className="flex items-start gap-2 text-xs leading-relaxed text-[#3D5B4B]">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#10B981]" aria-hidden />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </SectionCard>
      </div>

      {caveat && <Notice tone="warning" title="Data honesty note">{caveat}</Notice>}
    </div>
  );
};

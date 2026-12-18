import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Leaf, Scan, ShieldCheck, Sparkles } from 'lucide-react';
import { ROUTES } from '../app/paths';

interface AuthLayoutProps {
  title: string;
  subtitle: string;
  /** Small label above the title, e.g. "Farmer registration". */
  eyebrow?: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
  /** Right-hand form width; registration forms need more room. */
  wide?: boolean;
}

const HIGHLIGHTS = [
  {
    icon: Scan,
    title: 'Computer-vision quality grading',
    body: 'Tomato RGB analysis with a published model fingerprint. Experimental, never presented as AGMARK certification.',
  },
  {
    icon: Leaf,
    title: '11-crop agronomy library',
    body: 'Post-harvest protocols and value-addition methods, each with a citation status you can inspect.',
  },
  {
    icon: ShieldCheck,
    title: 'Provenance on every number',
    body: 'Live, delayed, historical and demonstration market data are labelled and never mixed.',
  },
];

/**
 * Shared shell for sign-in and registration. Kept outside the protected app so it renders without a
 * session, and deliberately free of fabricated statistics or testimonial copy.
 */
export const AuthLayout: React.FC<AuthLayoutProps> = ({
  title,
  subtitle,
  eyebrow,
  children,
  footer,
  wide = false,
}) => (
  <div className="min-h-screen bg-slate-50 lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
    {/* Brand panel */}
    <aside className="relative hidden overflow-hidden bg-indigo-900 px-10 py-12 text-white lg:flex lg:flex-col lg:justify-between">
      <div
        className="pointer-events-none absolute inset-0 opacity-[0.18]"
        style={{
          backgroundImage:
            'radial-gradient(circle at 20% 20%, #34D399 0, transparent 45%), radial-gradient(circle at 80% 70%, #86EFAC 0, transparent 40%)',
        }}
        aria-hidden
      />
      <div className="relative">
        <Link to={ROUTES.login} className="inline-flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-white/10 ring-1 ring-white/20">
            <Leaf className="h-6 w-6 text-indigo-300" aria-hidden />
          </span>
          <span>
            <span className="block text-lg font-extrabold tracking-tight">ANVAYA NOVA</span>
            <span className="block text-[10px] font-semibold uppercase tracking-[0.18em] text-indigo-200">
              Bio-Quality AI Core
            </span>
          </span>
        </Link>

        <h2 className="mt-12 max-w-md text-3xl font-extrabold leading-tight tracking-tight">
          Farm-gate produce intelligence,
          <span className="text-indigo-300"> with the evidence attached.</span>
        </h2>
        <p className="mt-3 max-w-md text-sm leading-relaxed text-slate-300">
          Grade a lot, compare mandi prices, model six selling strategies, and settle with verified
          buyers — on one record trail.
        </p>

        <ul className="mt-10 space-y-5">
          {HIGHLIGHTS.map((item) => {
            const Icon = item.icon;
            return (
              <li key={item.title} className="flex gap-3.5">
                <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white/10 ring-1 ring-white/15">
                  <Icon className="h-4 w-4 text-indigo-300" aria-hidden />
                </span>
                <div>
                  <p className="text-sm font-bold text-white">{item.title}</p>
                  <p className="mt-0.5 text-xs leading-relaxed text-slate-400">{item.body}</p>
                </div>
              </li>
            );
          })}
        </ul>
      </div>

      <div className="relative mt-10 flex items-start gap-2.5 rounded-xl border border-white/15 bg-white/5 p-3.5">
        <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" aria-hidden />
        <p className="text-[11px] leading-relaxed text-slate-300">
          AI grades are <strong className="text-white">experimental decision support</strong>. RGB
          imaging cannot measure Brix, firmness, pesticide residue or microbial safety. Official
          grading remains an AGMARK / FSSAI process.
        </p>
      </div>
    </aside>

    {/* Form panel */}
    <main className="flex min-h-screen flex-col">
      <div className="flex items-center justify-between px-5 py-5 sm:px-8">
        <Link
          to="/"
          className="inline-flex items-center gap-2 rounded-lg px-2 py-1 text-xs font-bold text-slate-700 transition-colors hover:bg-slate-100"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden />
          Back to app
        </Link>
        <span className="inline-flex items-center gap-2 text-[10.5px] font-extrabold uppercase tracking-[0.16em] text-slate-500 lg:hidden">
          <Leaf className="h-4 w-4" aria-hidden />
          ANVAYA NOVA
        </span>
      </div>

      <div className="flex flex-1 items-start justify-center px-5 pb-12 pt-2 sm:px-8 lg:items-center lg:pt-0">
        <div className={wide ? 'w-full max-w-xl' : 'w-full max-w-md'}>
          <div className="mb-6">
            {eyebrow && (
              <p className="mb-1.5 text-[10.5px] font-extrabold uppercase tracking-[0.16em] text-slate-500">
                {eyebrow}
              </p>
            )}
            <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">{title}</h1>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-500">{subtitle}</p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-7">
            {children}
          </div>
          {footer && <div className="mt-5 text-center text-xs text-slate-500">{footer}</div>}
        </div>
      </div>
    </main>
  </div>
);

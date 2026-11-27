import React from 'react';
import {
  BarChart3,
  ClipboardList,
  FileText,
  FlaskConical,
  ListChecks,
  ShieldCheck,
  Sliders,
  Sprout,
  Store,
  Users,
  Wallet,
} from 'lucide-react';
import { PlannedModulePage } from '../PlannedModulePage';
import { BuyerProfilePage as BuyerProfileView } from '../ProfilePage';

export const ValueAdditionPage: React.FC = () => (
  <PlannedModulePage
    title="Value Addition Workspace"
    eyebrow="Farmer module"
    subtitle="Processing methods, equipment and product economics for all 11 crops."
    phase="Phase 4"
    icon={<FlaskConical className="h-6 w-6" />}
    summary="The 11-crop value-addition catalogue is being compiled from primary sources. Yield figures and FSSAI clause references will only appear once verified; anything unconfirmed is shown as PENDING_VERIFICATION."
    live={[
      {
        label: 'Quality analysis before processing',
        description: 'Grade and freshness results from the tomato analyser are stored and can inform which lots to process versus sell fresh.',
        page: 'quality-analyzer',
      },
      {
        label: 'Decision support comparison',
        description: 'The six-strategy model already compares selling fresh, storing, and processing under stated assumptions.',
        page: 'decision-support',
      },
    ]}
    planned={[
      'Per-crop product cards: product, raw material grade, process steps and required equipment.',
      'Costing sheet: raw material, processing, packaging and transport with a stated yield assumption.',
      'FSSAI reference column with verification status per product.',
      'Potential buyer categories without inventing company names or contact details.',
    ]}
    caveat="Processing yields vary by variety, maturity and equipment. The platform will show the source and the assumption behind every yield number, not a single unexplained figure."
    related={{ label: 'Open Decision Support', page: 'decision-support' }}
  />
);

export const ReportsPage: React.FC = () => (
  <PlannedModulePage
    title="Reports & Downloads"
    eyebrow="Verification centre"
    subtitle="Quality certificates, settlement slips, market history and audit exports."
    phase="Phase 5"
    icon={<FileText className="h-6 w-6" />}
    summary="Reports are generated from stored database rows, never from the screen state. The catalogue will list only documents that actually exist for your account."
    live={[
      {
        label: 'Data provenance ledger',
        description: 'Every crop, grading standard and market source record carries a provenance and verification status.',
        page: 'admin-market',
      },
      {
        label: 'Experimental quality reports',
        description: 'The analyser produces an experimental grade summary for tomato lots, explicitly not an AGMARK certificate.',
        page: 'quality-analyzer',
      },
    ]}
    planned={[
      'Quality analysis PDF with model name, weights SHA-256 and non-capability statement.',
      'Settlement slip PDF tied to a paid or pending transaction.',
      'Market price CSV export with provenance labels on every row.',
      'Full audit-log export for administrators.',
    ]}
    caveat="An experimental AI report will never be titled or formatted as an official AGMARK or FSSAI certificate."
  />
);

export const BuyerDashboardPage: React.FC = () => (
  <PlannedModulePage
    title="Buyer Dashboard"
    eyebrow="Buyer workspace"
    subtitle="Your organization’s verification state, requirements, offers and settlements."
    phase="Phase 3"
    icon={<Store className="h-6 w-6" />}
    summary="Buyer procurement tools activate after administrator approval of your organization. This dashboard shows no sample demand or offers in the meantime."
    live={[
      {
        label: 'Account and organization record',
        description: 'Your registration details are stored and visible on the organization page.',
        page: 'buyer-profile',
      },
      {
        label: 'Farmer-side market context',
        description: 'You can inspect the market intelligence layout that farmers use.',
        page: 'mandi-analysis',
      },
    ]}
    planned={[
      'Verification status with the reason for any rejection or request for documents.',
      'Open requirements with matched produce listings.',
      'Offer inbox with accept/reject actions and audit trail.',
      'Contract and settlement status by delivery.',
    ]}
    related={{ label: 'View organization', page: 'buyer-profile' }}
  />
);

export const BuyerRequirementsPage: React.FC = () => (
  <PlannedModulePage
    title="Procurement Requirements"
    eyebrow="Buyer workspace"
    subtitle="Publish what you need: crop, grade, freshness floor, quantity band and delivery window."
    phase="Phase 3"
    icon={<ListChecks className="h-6 w-6" />}
    summary="Requirement publishing is disabled until your organization is approved and the procurement API is deployed. No placeholder requirements are shown."
    live={[
      {
        label: 'Registration categories',
        description: 'Your organization category (mill, processor, wholesaler, retailer) is captured at registration.',
        page: 'buyer-profile',
      },
    ]}
    planned={[
      'Create, pause and expire requirements.',
      'Grade and freshness constraints validated by the server.',
      'Matched farmer listings ranked by fit, never by an invented score.',
      'Full history of changes for audit.',
    ]}
    related={{ label: 'View organization', page: 'buyer-profile' }}
  />
);

export const AdminOverviewPage: React.FC = () => (
  <PlannedModulePage
    title="Platform Overview"
    eyebrow="Administration"
    subtitle="Runtime health, registry counts, approval queues and provenance control."
    phase="Phase 5"
    icon={<Sliders className="h-6 w-6" />}
    summary="Administrative write actions (user roles, buyer approval, crop editing, market ingestion) are scheduled for Phase 5. This page reports only facts the backend already exposes."
    live={[
      {
        label: 'Crop registry',
        description: 'The crops endpoint returns the seeded registry of 11 crops with category and AI capability flags.',
        page: 'admin-crops',
      },
      {
        label: 'Market source registry',
        description: 'Source records include agency, licence and verification status; ingestion is blocked without an OGD key.',
        page: 'admin-market',
      },
    ]}
    planned={[
      'Live health and database table inspector.',
      'User management: activate, deactivate and change role.',
      'Buyer approval and rejection with a recorded reason.',
      'Ingestion run history and failure diagnostics.',
    ]}
    related={{ label: 'Open crop registry', page: 'admin-crops' }}
  />
);

export const AdminUsersPage: React.FC = () => (
  <PlannedModulePage
    title="User Management"
    eyebrow="Administration"
    subtitle="Accounts, roles and account status across farmers, buyers and administrators."
    phase="Phase 5"
    icon={<Users className="h-6 w-6" />}
    summary="The user list endpoint is admin-only and not yet deployed. No account records are displayed here."
    live={[
      {
        label: 'Role-based access control',
        description: 'Every protected route and API call already enforces farmer, buyer and admin roles.',
      },
    ]}
    planned={[
      'Paginated user list with role and verification filters.',
      'Activate or deactivate an account with a reason.',
      'Change a role with an audit entry.',
      'Password reset issuance without exposing hashes.',
    ]}
  />
);

export const AdminBuyersPage: React.FC = () => (
  <PlannedModulePage
    title="Buyer Approvals"
    eyebrow="Administration"
    subtitle="Review organization registrations before procurement is enabled."
    phase="Phase 5"
    icon={<ShieldCheck className="h-6 w-6" />}
    summary="The approval queue is stored in the database but the review interface is scheduled for Phase 5. Pending buyers cannot transact in the meantime."
    live={[
      {
        label: 'Pending state enforced',
        description: 'A newly registered buyer is created with is_approved = false and cannot create offers.',
        page: 'buyer-dashboard',
      },
    ]}
    planned={[
      'Queue of pending organizations with GSTIN and contact details.',
      'Approve with one click, recorded against the administrator.',
      'Reject with a mandatory reason shown to the buyer.',
      'Email-free notification in the in-app inbox.',
    ]}
  />
);

export const AdminCropsPage: React.FC = () => (
  <PlannedModulePage
    title="Crops & Grading Standards"
    eyebrow="Administration"
    subtitle="Registry of 11 crops, grading standards and AI capability flags."
    phase="Phase 5"
    icon={<Sprout className="h-6 w-6" />}
    summary="Crop editing is scheduled for Phase 5. The registry itself is seeded and read by the working pages."
    live={[
      {
        label: '11-crop registry',
        description: 'Cereals, fruits and vegetables with scientific names, agronomic group and default grading standard.',
      },
      {
        label: 'AI capability flags',
        description: 'Only tomato currently has trained weights; the other ten crops report MODEL_UNAVAILABLE and fall back to farmer-declared grades.',
        page: 'quality-analyzer',
      },
      {
        label: 'Grading standards',
        description: 'Three grading standards are seeded and used by the rule-based assessment endpoint.',
      },
    ]}
    planned={[
      'Create and edit crops with an audit entry.',
      'Toggle AI support only when weights are registered.',
      'Attach varieties with a source reference.',
      'Deactivate a crop without deleting historical analyses.',
    ]}
  />
);

export const AdminMarketPage: React.FC = () => (
  <PlannedModulePage
    title="Market Sources & Ingestion"
    eyebrow="Administration"
    subtitle="Official price sources, licence terms, ingestion runs and provenance rules."
    phase="Phase 5"
    icon={<BarChart3 className="h-6 w-6" />}
    summary="Live Agmarknet ingestion requires a free OGD API key. Without it the system reports NO_CREDENTIALS and never substitutes synthetic prices."
    live={[
      {
        label: 'Honest configuration state',
        description: 'The market status endpoint reports whether a key is configured before any price is shown.',
        page: 'mandi-analysis',
      },
      {
        label: 'Provenance labels',
        description: 'Prices are labelled LIVE, DELAYED, HISTORICAL, CACHED or DEMONSTRATION throughout the UI.',
      },
    ]}
    planned={[
      'Source registry with licence and update frequency.',
      'Ingestion run log with fetched/inserted/skipped counts.',
      'Admin CSV import of the public Agmarknet download.',
      'Duplicate detection on crop, market, variety and arrival date.',
    ]}
    caveat="Market prices will only ever come from the official source or an admin import of that same public dataset."
  />
);

export const AdminAuditPage: React.FC = () => (
  <PlannedModulePage
    title="Audit Log"
    eyebrow="Administration"
    subtitle="Append-only record of sign-ins, approvals, ingestion runs and state changes."
    phase="Phase 5"
    icon={<FileText className="h-6 w-6" />}
    summary="Audit entries are already written for authentication events. The viewer is scheduled for Phase 5."
    live={[
      {
        label: 'Authentication audit',
        description: 'Sign-in, refresh, logout and password changes are written to the audit table by the backend.',
      },
    ]}
    planned={[
      'Filterable audit list by actor, action and entity.',
      'Immutable entries: no edit or delete endpoint.',
      'Export to CSV for compliance review.',
      'Correlation with ingestion runs and buyer approvals.',
    ]}
  />
);

export const BuyerProfilePage: React.FC = () => <BuyerProfileView />;

export const SettlementsLandingNote: React.FC = () => (
  <div className="flex items-start gap-2 rounded-xl border border-[#DDE8E1] bg-[#F7FAF8] p-3 text-[11px] text-[#4F7360]">
    <Wallet className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
    Settlement records are created from verified deliveries. The slip below is a layout preview generated
    from the active lot, not a financial document.
  </div>
);

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocation } from 'react-router-dom';
import {
  CalendarDays,
  CheckCircle2,
  Clock,
  FileText,
  Handshake,
  History,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { useAuth } from '../lib/auth';
import type { Enquiry } from '../lib/enquiries';
import type { Tone } from '../lib/industries';
import {
  AGREEMENT_DISCLAIMER,
  AGREEMENT_STATUS_OPTIONS,
  NEGOTIATION_DISCLAIMER,
  NEGOTIATION_STATUS_OPTIONS,
  NEGOTIATION_UNITS,
  actorLabel,
  agreementEventLabel,
  agreementReasonRequired,
  agreementStatusLabel,
  agreementStatusTone,
  canCancelNegotiation,
  canCreateAgreement,
  canRespondToProposal,
  canSubmitNewProposal,
  canUpdateAgreement,
  canWithdrawProposal,
  formatDate,
  formatDateTime,
  formatInr,
  formatNumber,
  formatQuantity,
  negotiationEventLabel,
  negotiationStatusHint,
  negotiationStatusLabel,
  negotiationStatusTone,
  nextAgreementStatuses,
  proposalStatusLabel,
  proposalStatusTone,
  validateProposalForm,
} from '../lib/negotiations';
import type {
  Agreement,
  AgreementEvent,
  Negotiation,
  NegotiationEvent,
  NegotiationProposal,
  ProposalFormValues,
} from '../lib/negotiations';
import {
  acceptProposal,
  cancelNegotiation,
  createAgreement,
  createNegotiation,
  getAgreement,
  getAgreementHistory,
  getNegotiationHistory,
  listIncomingAgreements,
  listIncomingNegotiations,
  listMyAgreements,
  listMyNegotiations,
  rejectProposal,
  submitProposal,
  updateAgreementStatus,
  withdrawProposal,
} from '../services/negotiationsApi';
import { listIncomingEnquiries, listMyEnquiries } from '../services/enquiriesApi';
import {
  Button,
  Checkbox,
  EmptyState,
  ErrorState,
  Input,
  LoadingState,
  Notice,
  PageHeader,
  Select,
  StatCard,
  Tabs,
  Textarea,
} from '../components/ui';
import { Modal } from '../components/common/Modal';

type TabId = 'negotiations' | 'agreements';
type NoticeState = { kind: 'success' | 'error'; text: string } | null;

type ActionKind =
  | 'submit-proposal'
  | 'counter-proposal'
  | 'accept-proposal'
  | 'reject-proposal'
  | 'withdraw-proposal'
  | 'cancel-negotiation'
  | 'create-agreement'
  | 'agreement-status';

interface ActionState {
  kind: ActionKind;
  proposalId?: number;
  targetStatus?: string;
}

const EMPTY_PROPOSAL: ProposalFormValues = {
  quantity: '',
  unit: 'kg',
  price_per_unit: '',
  collection_or_delivery_date: '',
  location: '',
  terms: '',
};

const TONE_CLASSES: Record<Tone, string> = {
  success: 'border-[#C6EAD3] bg-[#E7F6ED] text-[#0A6B38]',
  warning: 'border-[#FDE68A] bg-[#FEF3C7] text-[#92400E]',
  danger: 'border-[#FECACA] bg-[#FEE2E2] text-[#991B1B]',
  info: 'border-[#BAE6FD] bg-[#F0F9FF] text-[#0C4A6E]',
  neutral: 'border-[#DDE8E1] bg-[#F7FAF8] text-[#3D5B4B]',
};

const StatusBadge: React.FC<{ label: string; tone: Tone }> = ({ label, tone }) => (
  <span
    className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-extrabold ${TONE_CLASSES[tone]}`}
  >
    {label}
  </span>
);

function errorMessage(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return 'The request could not be completed. Please try again.';
}

function todayIso(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${now.getFullYear()}-${month}-${day}`;
}

function expiryValue(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toISOString();
}

function proposalToForm(proposal: NegotiationProposal | null): ProposalFormValues {
  if (!proposal) return { ...EMPTY_PROPOSAL };
  return {
    quantity: String(proposal.quantity),
    unit: proposal.unit || 'kg',
    price_per_unit: String(proposal.price_per_unit),
    collection_or_delivery_date: proposal.collection_or_delivery_date ?? '',
    location: proposal.location ?? '',
    terms: proposal.terms ?? '',
  };
}

function sameTermsAsProposal(
  values: ProposalFormValues,
  proposal: NegotiationProposal,
): boolean {
  return (
    Number(values.quantity) === Number(proposal.quantity) &&
    (values.unit === 'ton' ? 'tonne' : values.unit) === proposal.unit &&
    Number(values.price_per_unit) === Number(proposal.price_per_unit) &&
    (values.collection_or_delivery_date || null) ===
      (proposal.collection_or_delivery_date || null) &&
    (values.location.trim() || null) === (proposal.location || null) &&
    (values.terms.trim() || null) === (proposal.terms || null)
  );
}

function roleIsParty(role: string | null | undefined): boolean {
  return role === 'farmer' || role === 'buyer';
}

function listPathForRole<T>(
  role: string | null | undefined,
  farmer: () => Promise<T>,
  incoming: () => Promise<T>,
): Promise<T> {
  return role === 'farmer' ? farmer() : incoming();
}

export const NegotiationWorkspacePage: React.FC = () => {
  const { user } = useAuth();
  const role = user?.role ?? null;
  const isParty = roleIsParty(role);

  const location = useLocation();
  const requestedTab = new URLSearchParams(location.search).get('tab');

  const [tab, setTab] = useState<TabId>(
    requestedTab === 'agreements' ? 'agreements' : 'negotiations',
  );
  const [notice, setNotice] = useState<NoticeState>(null);

  // Notification links deep-link to the agreements tab, e.g. /negotiations?tab=agreements.
  useEffect(() => {
    if (requestedTab === 'agreements' || requestedTab === 'negotiations') {
      setTab(requestedTab);
    }
  }, [requestedTab]);

  // Negotiation list
  const [negotiations, setNegotiations] = useState<Negotiation[]>([]);
  const [negotiationCounts, setNegotiationCounts] = useState<Record<string, number>>({});
  const [negotiationLoading, setNegotiationLoading] = useState(true);
  const [negotiationError, setNegotiationError] = useState<string | null>(null);
  const [negotiationStatus, setNegotiationStatus] = useState('');

  // Negotiation detail
  const [selectedNegotiation, setSelectedNegotiation] = useState<Negotiation | null>(null);
  const [negotiationHistory, setNegotiationHistory] = useState<NegotiationEvent[]>([]);
  const [negotiationHistoryLoading, setNegotiationHistoryLoading] = useState(false);
  const [negotiationHistoryError, setNegotiationHistoryError] = useState<string | null>(null);

  // Agreements
  const [agreements, setAgreements] = useState<Agreement[]>([]);
  const [agreementCounts, setAgreementCounts] = useState<Record<string, number>>({});
  const [agreementLoading, setAgreementLoading] = useState(true);
  const [agreementError, setAgreementError] = useState<string | null>(null);
  const [agreementStatus, setAgreementStatus] = useState('');
  const [selectedAgreement, setSelectedAgreement] = useState<Agreement | null>(null);
  const [agreementHistory, setAgreementHistory] = useState<AgreementEvent[]>([]);
  const [agreementHistoryLoading, setAgreementHistoryLoading] = useState(false);
  const [agreementHistoryError, setAgreementHistoryError] = useState<string | null>(null);

  // Start negotiation
  const [startOpen, setStartOpen] = useState(false);
  const [acceptedEnquiries, setAcceptedEnquiries] = useState<Enquiry[]>([]);
  const [acceptedLoading, setAcceptedLoading] = useState(false);
  const [acceptedError, setAcceptedError] = useState<string | null>(null);
  const [startEnquiryId, setStartEnquiryId] = useState('');
  const [startMessage, setStartMessage] = useState('');
  const [startExpiresAt, setStartExpiresAt] = useState('');
  const [startProposal, setStartProposal] = useState<ProposalFormValues>(EMPTY_PROPOSAL);
  const [startErrors, setStartErrors] = useState<Record<string, string>>({});
  const [startFormError, setStartFormError] = useState<string | null>(null);
  const [startSaving, setStartSaving] = useState(false);

  // Action dialog
  const [action, setAction] = useState<ActionState | null>(null);
  const [actionProposal, setActionProposal] = useState<ProposalFormValues>(EMPTY_PROPOSAL);
  const [actionMessage, setActionMessage] = useState('');
  const [actionReason, setActionReason] = useState('');
  const [actionConfirmed, setActionConfirmed] = useState(false);
  const [actionErrors, setActionErrors] = useState<Record<string, string>>({});
  const [actionFormError, setActionFormError] = useState<string | null>(null);
  const [actionSaving, setActionSaving] = useState(false);

  const loadNegotiations = useCallback(async () => {
    setNegotiationLoading(true);
    setNegotiationError(null);
    try {
      const response = await listPathForRole(
        role,
        () => listMyNegotiations({ status: negotiationStatus || undefined, page_size: 100 }),
        () => listIncomingNegotiations({ status: negotiationStatus || undefined, page_size: 100 }),
      );
      setNegotiations(response.items ?? []);
      setNegotiationCounts(response.status_counts ?? {});
    } catch (error) {
      setNegotiationError(errorMessage(error));
    } finally {
      setNegotiationLoading(false);
    }
  }, [role, negotiationStatus]);

  const loadAgreements = useCallback(async () => {
    setAgreementLoading(true);
    setAgreementError(null);
    try {
      const response = await listPathForRole(
        role,
        () => listMyAgreements({ status: agreementStatus || undefined, page_size: 100 }),
        () => listIncomingAgreements({ status: agreementStatus || undefined, page_size: 100 }),
      );
      setAgreements(response.items ?? []);
      setAgreementCounts(response.status_counts ?? {});
    } catch (error) {
      setAgreementError(errorMessage(error));
    } finally {
      setAgreementLoading(false);
    }
  }, [role, agreementStatus]);

  useEffect(() => {
    void loadNegotiations();
  }, [loadNegotiations]);

  useEffect(() => {
    void loadAgreements();
  }, [loadAgreements]);

  const negotiationStats = useMemo(() => {
    const active =
      (negotiationCounts.initiated ?? 0) +
      (negotiationCounts.negotiating ?? 0) +
      (negotiationCounts.proposal_submitted ?? 0) +
      (negotiationCounts.counter_proposed ?? 0);
    return {
      active,
      pending: (negotiationCounts.proposal_submitted ?? 0) + (negotiationCounts.counter_proposed ?? 0),
      agreed: negotiationCounts.agreed ?? 0,
      closed:
        (negotiationCounts.rejected ?? 0) +
        (negotiationCounts.cancelled ?? 0) +
        (negotiationCounts.expired ?? 0),
    };
  }, [negotiationCounts]);

  const agreementStats = useMemo(
    () => ({
      draft: agreementCounts.draft ?? 0,
      active: (agreementCounts.confirmed ?? 0) + (agreementCounts.in_progress ?? 0),
      completed: agreementCounts.completed ?? 0,
      closed: (agreementCounts.cancelled ?? 0) + (agreementCounts.disputed ?? 0),
    }),
    [agreementCounts],
  );

  const upcoming = useMemo(() => {
    const today = todayIso();
    const items: Array<{
      key: string;
      code: string;
      party: string;
      date: string;
      kind: string;
      status: string;
    }> = [];
    for (const negotiation of negotiations) {
      const proposal = negotiation.latest_proposal;
      if (
        proposal?.collection_or_delivery_date &&
        proposal.collection_or_delivery_date >= today &&
        !negotiation.is_terminal
      ) {
        items.push({
          key: `n-${negotiation.id}`,
          code: negotiation.negotiation_code,
          party:
            role === 'farmer'
              ? negotiation.industry_name || 'Industry'
              : negotiation.farmer_name || 'Farmer',
          date: proposal.collection_or_delivery_date,
          kind: 'Proposed date',
          status: negotiationStatusLabel(negotiation.status),
        });
      }
    }
    for (const agreement of agreements) {
      if (
        agreement.collection_or_delivery_date &&
        agreement.collection_or_delivery_date >= today &&
        !['completed', 'cancelled'].includes(agreement.status)
      ) {
        items.push({
          key: `a-${agreement.id}`,
          code: agreement.agreement_code,
          party:
            role === 'farmer'
              ? agreement.industry_name || 'Industry'
              : agreement.farmer_name || 'Farmer',
          date: agreement.collection_or_delivery_date,
          kind: 'Agreed date',
          status: agreementStatusLabel(agreement.status),
        });
      }
    }
    return items.sort((a, b) => a.date.localeCompare(b.date)).slice(0, 5);
  }, [agreements, negotiations, role]);

  const applyNegotiation = (updated: Negotiation) => {
    setNegotiations((current) => {
      const exists = current.some((item) => item.id === updated.id);
      if (!exists) return [updated, ...current];
      return current.map((item) => (item.id === updated.id ? updated : item));
    });
    setSelectedNegotiation((current) =>
      current && current.id === updated.id ? updated : current,
    );
  };

  const applyAgreement = (updated: Agreement) => {
    setAgreements((current) => {
      const exists = current.some((item) => item.id === updated.id);
      if (!exists) return [updated, ...current];
      return current.map((item) => (item.id === updated.id ? updated : item));
    });
    setSelectedAgreement((current) =>
      current && current.id === updated.id ? updated : current,
    );
  };

  const refreshNegotiationHistory = async (negotiationId: number) => {
    setNegotiationHistoryLoading(true);
    setNegotiationHistoryError(null);
    try {
      const response = await getNegotiationHistory(negotiationId);
      setNegotiationHistory(response.items ?? []);
    } catch (error) {
      setNegotiationHistoryError(errorMessage(error));
    } finally {
      setNegotiationHistoryLoading(false);
    }
  };

  const refreshAgreementHistory = async (agreementId: number) => {
    setAgreementHistoryLoading(true);
    setAgreementHistoryError(null);
    try {
      const response = await getAgreementHistory(agreementId);
      setAgreementHistory(response.items ?? []);
    } catch (error) {
      setAgreementHistoryError(errorMessage(error));
    } finally {
      setAgreementHistoryLoading(false);
    }
  };

  const openNegotiation = (negotiation: Negotiation) => {
    setSelectedNegotiation(negotiation);
    setNegotiationHistory([]);
    void refreshNegotiationHistory(negotiation.id);
  };

  const openAgreement = (agreement: Agreement) => {
    setSelectedAgreement(agreement);
    setAgreementHistory([]);
    void refreshAgreementHistory(agreement.id);
  };

  const openAgreementById = async (agreementId: number) => {
    const existing = agreements.find((item) => item.id === agreementId);
    if (existing) {
      openAgreement(existing);
      return;
    }
    try {
      const agreement = await getAgreement(agreementId);
      applyAgreement(agreement);
      openAgreement(agreement);
    } catch (error) {
      setNotice({ kind: 'error', text: errorMessage(error) });
    }
  };

  const loadAcceptedEnquiries = async () => {
    if (!isParty) return;
    setAcceptedLoading(true);
    setAcceptedError(null);
    try {
      const response = await listPathForRole(
        role,
        () => listMyEnquiries({ status: 'accepted', page_size: 100 }),
        () => listIncomingEnquiries({ status: 'accepted', page_size: 100 }),
      );
      setAcceptedEnquiries(response.items ?? []);
    } catch (error) {
      setAcceptedError(errorMessage(error));
    } finally {
      setAcceptedLoading(false);
    }
  };

  const openStart = () => {
    setStartOpen(true);
    setStartEnquiryId('');
    setStartMessage('');
    setStartExpiresAt('');
    setStartProposal(EMPTY_PROPOSAL);
    setStartErrors({});
    setStartFormError(null);
    setAcceptedError(null);
    void loadAcceptedEnquiries();
  };

  const selectStartEnquiry = (value: string) => {
    setStartEnquiryId(value);
    const enquiry = acceptedEnquiries.find((item) => String(item.id) === value);
    if (!enquiry) return;
    setStartProposal((current) => ({
      ...current,
      quantity:
        enquiry.quantity_kg != null ? String(enquiry.quantity_kg) : current.quantity,
      price_per_unit:
        enquiry.requirement.offered_price_per_kg != null
          ? String(enquiry.requirement.offered_price_per_kg)
          : current.price_per_unit,
      location:
        enquiry.listing.collection_location ||
        enquiry.listing.district ||
        current.location,
    }));
  };

  const submitStart = async () => {
    setStartFormError(null);
    setStartErrors({});
    if (!startEnquiryId) {
      setStartFormError('Select an accepted enquiry to start a negotiation.');
      return;
    }
    if (startExpiresAt) {
      const parsed = new Date(startExpiresAt);
      if (Number.isNaN(parsed.getTime()) || parsed.getTime() <= Date.now()) {
        setStartFormError('The negotiation expiry must be in the future.');
        return;
      }
    }
    const validation = validateProposalForm(startProposal);
    if (Object.keys(validation.errors).length > 0) {
      setStartErrors(validation.errors);
      return;
    }
    setStartSaving(true);
    try {
      const created = await createNegotiation({
        enquiry_id: Number(startEnquiryId),
        message: startMessage.trim() || null,
        expires_at: startExpiresAt ? expiryValue(startExpiresAt) : null,
        initial_proposal: validation.payload ?? null,
      });
      applyNegotiation(created);
      setStartOpen(false);
      setTab('negotiations');
      setNotice({
        kind: 'success',
        text: `Negotiation ${created.negotiation_code} is ready. Every proposal is preserved in its history.`,
      });
      await loadNegotiations();
    } catch (error) {
      setStartFormError(errorMessage(error));
    } finally {
      setStartSaving(false);
    }
  };

  const openAction = (
    kind: ActionKind,
    options: { proposalId?: number; targetStatus?: string } = {},
  ) => {
    setAction({ kind, ...options });
    setActionMessage('');
    setActionReason('');
    setActionConfirmed(false);
    setActionErrors({});
    setActionFormError(null);
    if (kind === 'submit-proposal') {
      setActionProposal({ ...EMPTY_PROPOSAL });
    } else if (kind === 'counter-proposal') {
      const latest = selectedNegotiation?.latest_proposal ?? null;
      setActionProposal(proposalToForm(latest));
    } else {
      setActionProposal({ ...EMPTY_PROPOSAL });
    }
  };

  const closeAction = () => {
    if (actionSaving) return;
    setAction(null);
    setActionFormError(null);
  };

  const submitAction = async () => {
    const currentAction = action;
    if (!currentAction) return;
    setActionFormError(null);
    setActionErrors({});

    try {
      setActionSaving(true);

      if (currentAction.kind === 'agreement-status') {
        const target = currentAction.targetStatus;
        const agreement = selectedAgreement;
        if (!target || !agreement) return;
        if (agreementReasonRequired(target) && !actionReason.trim()) {
          setActionFormError(
            `A reason is required to mark this agreement ${agreementStatusLabel(target).toLowerCase()}.`,
          );
          return;
        }
        if (['completed', 'cancelled', 'disputed'].includes(target) && !actionConfirmed) {
          setActionFormError(
            'Confirm that this recorded change is understood by both parties.',
          );
          return;
        }
        const updated = await updateAgreementStatus(agreement.id, {
          status: target,
          reason: actionReason.trim() || null,
          message: actionMessage.trim() || null,
          expected_version: agreement.version,
        });
        applyAgreement(updated);
        setAction(null);
        setNotice({
          kind: 'success',
          text: `Agreement marked ${agreementStatusLabel(updated.status).toLowerCase()}.`,
        });
        void refreshAgreementHistory(agreement.id);
        await loadAgreements();
        return;
      }

      const negotiation = selectedNegotiation;
      if (!negotiation) return;

      if (
        currentAction.kind === 'submit-proposal' ||
        currentAction.kind === 'counter-proposal'
      ) {
        const parentProposalId =
          currentAction.kind === 'counter-proposal'
            ? currentAction.proposalId ?? null
            : null;
        const validation = validateProposalForm(actionProposal, {
          parentProposalId,
        });
        if (Object.keys(validation.errors).length > 0) {
          setActionErrors(validation.errors);
          return;
        }
        if (
          currentAction.kind === 'counter-proposal' &&
          negotiation.latest_proposal &&
          sameTermsAsProposal(actionProposal, negotiation.latest_proposal)
        ) {
          setActionFormError(
            'Change at least one term. An identical counterproposal is not a counteroffer; accept the pending proposal explicitly instead.',
          );
          return;
        }
        const updated = await submitProposal(negotiation.id, validation.payload!);
        applyNegotiation(updated);
        setAction(null);
        setNotice({
          kind: 'success',
          text:
            currentAction.kind === 'counter-proposal'
              ? 'Counterproposal recorded. The earlier terms remain in history.'
              : 'Proposal recorded.',
        });
        void refreshNegotiationHistory(negotiation.id);
        await loadNegotiations();
        return;
      }

      if (currentAction.kind === 'accept-proposal') {
        if (!actionConfirmed) {
          setActionFormError(
            'Confirm that you explicitly accept the recorded terms before continuing.',
          );
          return;
        }
        const updated = await acceptProposal(
          negotiation.id,
          currentAction.proposalId!,
          { message: actionMessage.trim() || null, expected_version: negotiation.version },
        );
        applyNegotiation(updated);
        setAction(null);
        setNotice({
          kind: 'success',
          text: 'Proposal accepted. Create an agreement explicitly to record the negotiated terms.',
        });
        void refreshNegotiationHistory(negotiation.id);
        await loadNegotiations();
        return;
      }

      if (currentAction.kind === 'reject-proposal') {
        if (!actionReason.trim()) {
          setActionFormError('A reason is required to reject a proposal.');
          return;
        }
        const updated = await rejectProposal(
          negotiation.id,
          currentAction.proposalId!,
          {
            reason: actionReason.trim(),
            message: actionMessage.trim() || null,
            expected_version: negotiation.version,
          },
        );
        applyNegotiation(updated);
        setAction(null);
        setNotice({ kind: 'success', text: 'Proposal rejected. The reason is preserved.' });
        void refreshNegotiationHistory(negotiation.id);
        await loadNegotiations();
        return;
      }

      if (currentAction.kind === 'withdraw-proposal') {
        const updated = await withdrawProposal(
          negotiation.id,
          currentAction.proposalId!,
          {
            reason: actionReason.trim() || null,
            message: actionMessage.trim() || null,
            expected_version: negotiation.version,
          },
        );
        applyNegotiation(updated);
        setAction(null);
        setNotice({ kind: 'success', text: 'Proposal withdrawn. Its terms remain in history.' });
        void refreshNegotiationHistory(negotiation.id);
        await loadNegotiations();
        return;
      }

      if (currentAction.kind === 'cancel-negotiation') {
        if (!actionReason.trim()) {
          setActionFormError('A reason is required to cancel a negotiation.');
          return;
        }
        if (!actionConfirmed) {
          setActionFormError('Confirm that you understand this cancellation is recorded.');
          return;
        }
        const updated = await cancelNegotiation(negotiation.id, {
          reason: actionReason.trim(),
          message: actionMessage.trim() || null,
          expected_version: negotiation.version,
        });
        applyNegotiation(updated);
        setAction(null);
        setNotice({ kind: 'success', text: 'Negotiation cancelled. The reason is preserved.' });
        void refreshNegotiationHistory(negotiation.id);
        await loadNegotiations();
        return;
      }

      if (currentAction.kind === 'create-agreement') {
        if (!actionConfirmed) {
          setActionFormError(
            'Confirm that both parties understand the recorded terms before creating the agreement.',
          );
          return;
        }
        const created = await createAgreement({
          negotiation_id: negotiation.id,
          note: actionMessage.trim() || null,
          expected_version: negotiation.version,
        });
        applyAgreement(created);
        applyNegotiation({
          ...negotiation,
          agreement_id: created.id,
          agreement_code: created.agreement_code,
        });
        setAction(null);
        setNotice({
          kind: 'success',
          text: `Agreement ${created.agreement_code} recorded as a draft. It does not confirm payment or delivery.`,
        });
        await loadAgreements();
        await loadNegotiations();
        return;
      }
    } catch (error) {
      setActionFormError(errorMessage(error));
    } finally {
      setActionSaving(false);
    }
  };

  const actionTargetAgreement =
    action?.kind === 'agreement-status' ? selectedAgreement : null;
  const actionProposalTarget =
    action && ['accept-proposal', 'reject-proposal', 'withdraw-proposal'].includes(action.kind)
      ? selectedNegotiation?.proposals.find((item) => item.id === action.proposalId) ??
        selectedNegotiation?.latest_proposal ??
        null
      : null;

  const actionTitle = (() => {
    if (!action) return '';
    switch (action.kind) {
      case 'submit-proposal':
        return 'Submit a proposal';
      case 'counter-proposal':
        return 'Send a counterproposal';
      case 'accept-proposal':
        return 'Accept proposal';
      case 'reject-proposal':
        return 'Reject proposal';
      case 'withdraw-proposal':
        return 'Withdraw proposal';
      case 'cancel-negotiation':
        return 'Cancel negotiation';
      case 'create-agreement':
        return 'Record an agreement';
      case 'agreement-status':
        return 'Update agreement status';
      default:
        return 'Action';
    }
  })();

  const renderProposalForm = (
    values: ProposalFormValues,
    setValues: React.Dispatch<React.SetStateAction<ProposalFormValues>>,
    errors: Record<string, string>,
    idPrefix: string,
  ) => (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <Input
          id={`${idPrefix}-quantity`}
          label="Quantity"
          type="number"
          min="0"
          step="0.001"
          inputMode="decimal"
          value={values.quantity}
          error={errors.quantity}
          onChange={(event) =>
            setValues((current) => ({ ...current, quantity: event.target.value }))
          }
        />
        <Select
          id={`${idPrefix}-unit`}
          label="Unit"
          value={values.unit}
          error={errors.unit}
          options={NEGOTIATION_UNITS.map((unit) => ({ value: unit, label: unit }))}
          onChange={(event) =>
            setValues((current) => ({ ...current, unit: event.target.value }))
          }
        />
        <Input
          id={`${idPrefix}-price`}
          label="Price per unit (INR)"
          type="number"
          min="0"
          step="0.01"
          inputMode="decimal"
          value={values.price_per_unit}
          error={errors.price_per_unit}
          hint="Only INR is supported. The total value is calculated from quantity × price."
          onChange={(event) =>
            setValues((current) => ({ ...current, price_per_unit: event.target.value }))
          }
        />
        <Input
          id={`${idPrefix}-date`}
          label="Collection or delivery date"
          type="date"
          min={todayIso()}
          value={values.collection_or_delivery_date}
          error={errors.collection_or_delivery_date}
          onChange={(event) =>
            setValues((current) => ({
              ...current,
              collection_or_delivery_date: event.target.value,
            }))
          }
        />
      </div>
      <Input
        id={`${idPrefix}-location`}
        label="Location"
        value={values.location}
        onChange={(event) =>
          setValues((current) => ({ ...current, location: event.target.value }))
        }
      />
      <Textarea
        id={`${idPrefix}-terms`}
        label="Terms"
        rows={3}
        value={values.terms}
        hint="Recorded exactly as written. Proposal terms cannot be edited after submission."
        onChange={(event) =>
          setValues((current) => ({ ...current, terms: event.target.value }))
        }
      />
    </div>
  );

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Stage 6.6 · Negotiation tracking"
        title="Negotiations & agreements"
        subtitle="Proposals, counterproposals and recorded procurement agreements between farmers and industry organisations."
        icon={<Handshake className="h-6 w-6" aria-hidden />}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              icon={<RefreshCw className="h-3.5 w-3.5" />}
              onClick={() => {
                void loadNegotiations();
                void loadAgreements();
              }}
            >
              Refresh
            </Button>
            {isParty && (
              <Button
                size="sm"
                icon={<Handshake className="h-3.5 w-3.5" />}
                onClick={openStart}
              >
                Start negotiation
              </Button>
            )}
          </div>
        }
      />

      {notice && (
        <Notice
          tone={notice.kind === 'success' ? 'success' : 'warning'}
          title={notice.kind === 'success' ? 'Recorded' : 'Action could not be completed'}
          action={
            <Button
              size="sm"
              variant="ghost"
              aria-label="Dismiss notice"
              onClick={() => setNotice(null)}
            >
              Dismiss
            </Button>
          }
        >
          {notice.text}
        </Notice>
      )}

      <Tabs
        items={[
          {
            id: 'negotiations',
            label: 'Negotiations',
            badge: negotiations.length || undefined,
          },
          {
            id: 'agreements',
            label: 'Agreements',
            badge: agreements.length || undefined,
          },
        ]}
        active={tab}
        onChange={(id) => setTab(id as TabId)}
      />

      {tab === 'negotiations' ? (
        <div className="space-y-5" role="tabpanel" id="panel-negotiations">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Active negotiations"
              value={negotiationStats.active}
              hint="Open threads needing a response or a recorded outcome"
              tone="positive"
              icon={<Handshake className="h-4 w-4" />}
            />
            <StatCard
              label="Pending proposals"
              value={negotiationStats.pending}
              hint="Awaiting the other party's response"
              tone="warning"
              icon={<Clock className="h-4 w-4" />}
            />
            <StatCard
              label="Agreed terms"
              value={negotiationStats.agreed}
              hint="Accepted proposals; an agreement may still be unrecorded"
              icon={<CheckCircle2 className="h-4 w-4" />}
            />
            <StatCard
              label="Closed negotiations"
              value={negotiationStats.closed}
              hint="Rejected, cancelled or expired"
              tone="danger"
              icon={<XCircle className="h-4 w-4" />}
            />
          </div>

          {upcoming.length > 0 && (
            <div className="rounded-2xl border border-[#DFEBE3] bg-white p-4 shadow-soft">
              <div className="mb-3 flex items-center gap-2">
                <CalendarDays className="h-4 w-4 text-[#0F6E38]" aria-hidden />
                <h2 className="text-sm font-extrabold text-[#0B3D23]">
                  Upcoming collection or delivery dates
                </h2>
              </div>
              <ul className="grid gap-2 md:grid-cols-2">
                {upcoming.map((item) => (
                  <li
                    key={item.key}
                    className="flex items-center justify-between gap-3 rounded-xl border border-[#E3EDE6] bg-[#FAFDFB] px-3 py-2 text-xs"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-bold text-[#204836]">{item.code}</p>
                      <p className="truncate text-[11px] text-[#64806F]">
                        {item.party} · {item.kind} · {item.status}
                      </p>
                    </div>
                    <span className="shrink-0 font-extrabold text-[#0D472B]">
                      {formatDate(item.date)}
                    </span>
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-[11px] text-[#64806F]">
                These are proposed or agreed dates, not delivery tracking or proof of collection.
              </p>
            </div>
          )}

          <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
            <Select
              label="Filter by negotiation status"
              value={negotiationStatus}
              options={[
                { value: '', label: 'All statuses' },
                ...NEGOTIATION_STATUS_OPTIONS,
              ]}
              onChange={(event) => setNegotiationStatus(event.target.value)}
              className="sm:max-w-xs"
            />
            <p className="text-xs text-[#64806F]">
              {negotiationLoading ? 'Loading…' : `${negotiations.length} shown`}
            </p>
          </div>

          {negotiationError ? (
            <ErrorState
              title="Could not load negotiations"
              message={negotiationError}
              onRetry={() => void loadNegotiations()}
            />
          ) : negotiationLoading ? (
            <LoadingState label="Loading negotiations." skeleton rows={4} />
          ) : negotiations.length === 0 ? (
            <EmptyState
              icon={<Handshake className="h-5 w-5" aria-hidden />}
              title="No negotiations to show"
              message={
                isParty
                  ? 'A negotiation starts from an accepted enquiry. Use “Start negotiation” to begin one from an accepted enquiry.'
                  : 'No negotiations match this status filter.'
              }
              action={
                isParty ? (
                  <Button size="sm" onClick={openStart}>
                    Start negotiation
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <ul className="space-y-3">
              {negotiations.map((negotiation) => {
                const latest = negotiation.latest_proposal;
                const counterparty =
                  role === 'farmer'
                    ? negotiation.industry_name || 'Industry'
                    : negotiation.farmer_name || 'Farmer';
                return (
                  <li
                    key={negotiation.id}
                    className="rounded-2xl border border-[#DFEBE3] bg-white p-4 shadow-soft"
                  >
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                      <div className="min-w-0 space-y-1.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="text-sm font-extrabold text-[#0B3D23]">
                            {negotiation.negotiation_code}
                          </p>
                          <StatusBadge
                            label={negotiationStatusLabel(negotiation.status)}
                            tone={negotiationStatusTone(negotiation.status)}
                          />
                          {negotiation.awaiting_party && (
                            <span className="rounded-full bg-[#FEF3C7] px-2 py-0.5 text-[10px] font-bold text-[#92400E]">
                              Awaiting {actorLabel(negotiation.awaiting_party)}
                            </span>
                          )}
                          {negotiation.agreement_code && (
                            <span className="rounded-full bg-[#E7F6ED] px-2 py-0.5 text-[10px] font-bold text-[#0A6B38]">
                              {negotiation.agreement_code}
                            </span>
                          )}
                        </div>
                        <p className="text-xs font-semibold text-[#204836]">
                          {counterparty}
                          {negotiation.listing_title
                            ? ` · ${negotiation.listing_title}`
                            : ` · ${negotiation.listing_code}`}
                        </p>
                        <p className="text-[11px] text-[#64806F]">
                          Enquiry {negotiation.enquiry_code || negotiation.enquiry_id}
                          {negotiation.requirement_title
                            ? ` · ${negotiation.requirement_title}`
                            : ''}
                        </p>
                        {latest ? (
                          <p className="text-xs text-[#204836]">
                            <span className="font-bold">
                              {formatQuantity(latest.quantity, latest.unit)}
                            </span>{' '}
                            at <span className="font-bold">{formatInr(latest.price_per_unit)}</span>{' '}
                            per {latest.unit} · total{' '}
                            <span className="font-bold">{formatInr(latest.total_value)}</span> ·{' '}
                            {proposalStatusLabel(latest.status)}
                          </p>
                        ) : (
                          <p className="text-xs text-[#64806F]">No proposal yet.</p>
                        )}
                        <p className="text-[11px] text-[#64806F]">
                          Updated {formatDateTime(negotiation.updated_at)}
                          {negotiation.expires_at
                            ? ` · Expires ${formatDateTime(negotiation.expires_at)}`
                            : ''}
                        </p>
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        aria-label={`Open negotiation ${negotiation.negotiation_code}`}
                        onClick={() => openNegotiation(negotiation)}
                      >
                        Open
                      </Button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}

          <Notice tone="info" title="What this record means">
            {NEGOTIATION_DISCLAIMER}
          </Notice>
        </div>
      ) : (
        <div className="space-y-5" role="tabpanel" id="panel-agreements">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Draft agreements"
              value={agreementStats.draft}
              hint="Recorded but not yet confirmed by the parties"
              tone="warning"
              icon={<FileText className="h-4 w-4" />}
            />
            <StatCard
              label="Confirmed or in progress"
              value={agreementStats.active}
              hint="Recorded arrangements; not proof of payment or delivery"
              icon={<ShieldCheck className="h-4 w-4" />}
            />
            <StatCard
              label="Completed"
              value={agreementStats.completed}
              hint="Marked complete by an authorised party"
              tone="positive"
              icon={<CheckCircle2 className="h-4 w-4" />}
            />
            <StatCard
              label="Cancelled or disputed"
              value={agreementStats.closed}
              hint="Reasons are preserved in the agreement history"
              tone="danger"
              icon={<XCircle className="h-4 w-4" />}
            />
          </div>

          <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
            <Select
              label="Filter by agreement status"
              value={agreementStatus}
              options={[
                { value: '', label: 'All statuses' },
                ...AGREEMENT_STATUS_OPTIONS,
              ]}
              onChange={(event) => setAgreementStatus(event.target.value)}
              className="sm:max-w-xs"
            />
            <p className="text-xs text-[#64806F]">
              {agreementLoading ? 'Loading…' : `${agreements.length} shown`}
            </p>
          </div>

          {agreementError ? (
            <ErrorState
              title="Could not load agreements"
              message={agreementError}
              onRetry={() => void loadAgreements()}
            />
          ) : agreementLoading ? (
            <LoadingState label="Loading agreements." skeleton rows={4} />
          ) : agreements.length === 0 ? (
            <EmptyState
              icon={<FileText className="h-5 w-5" aria-hidden />}
              title="No agreements to show"
              message="An agreement can be recorded only from a negotiation whose proposal both parties accepted. Open an agreed negotiation to record one."
            />
          ) : (
            <ul className="space-y-3">
              {agreements.map((agreement) => {
                const counterparty =
                  role === 'farmer'
                    ? agreement.industry_name || 'Industry'
                    : agreement.farmer_name || 'Farmer';
                return (
                  <li
                    key={agreement.id}
                    className="rounded-2xl border border-[#DFEBE3] bg-white p-4 shadow-soft"
                  >
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                      <div className="min-w-0 space-y-1.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="text-sm font-extrabold text-[#0B3D23]">
                            {agreement.agreement_code}
                          </p>
                          <StatusBadge
                            label={agreementStatusLabel(agreement.status)}
                            tone={agreementStatusTone(agreement.status)}
                          />
                          {agreement.negotiation_code && (
                            <span className="rounded-full bg-[#F0F9FF] px-2 py-0.5 text-[10px] font-bold text-[#0C4A6E]">
                              {agreement.negotiation_code}
                            </span>
                          )}
                        </div>
                        <p className="text-xs font-semibold text-[#204836]">
                          {counterparty} · {agreement.listing_code}
                        </p>
                        <p className="text-xs text-[#204836]">
                          <span className="font-bold">
                            {formatQuantity(agreement.quantity, agreement.unit)}
                          </span>{' '}
                          at <span className="font-bold">{formatInr(agreement.price_per_unit)}</span>{' '}
                          per {agreement.unit} · total{' '}
                          <span className="font-bold">{formatInr(agreement.total_value)}</span>
                        </p>
                        <p className="text-[11px] text-[#64806F]">
                          {agreement.collection_or_delivery_date
                            ? `Agreed date ${formatDate(agreement.collection_or_delivery_date)}`
                            : 'No collection or delivery date recorded'}
                          {' · '}Updated {formatDateTime(agreement.updated_at)}
                        </p>
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        aria-label={`Open agreement ${agreement.agreement_code}`}
                        onClick={() => openAgreement(agreement)}
                      >
                        Open
                      </Button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}

          <Notice tone="info" title="What this record means">
            {AGREEMENT_DISCLAIMER}
          </Notice>
        </div>
      )}

      {/* Start negotiation */}
      <Modal
        isOpen={startOpen}
        onClose={() => !startSaving && setStartOpen(false)}
        title="Start a negotiation"
        subtitle="Choose an accepted enquiry, then record the opening proposal."
        maxWidth="max-w-2xl"
      >
        <div className="space-y-4">
          {acceptedLoading ? (
            <LoadingState label="Loading accepted enquiries." />
          ) : acceptedError ? (
            <ErrorState
              title="Could not load accepted enquiries"
              message={acceptedError}
              onRetry={() => void loadAcceptedEnquiries()}
            />
          ) : acceptedEnquiries.length === 0 ? (
            <EmptyState
              title="No accepted enquiries"
              message="A negotiation starts only after an industry accepts one of your enquiries. Accepted enquiries appear here."
            />
          ) : (
            <Select
              label="Accepted enquiry"
              required
              value={startEnquiryId}
              placeholder="Choose an accepted enquiry"
              options={acceptedEnquiries.map((enquiry) => ({
                value: String(enquiry.id),
                label: `${enquiry.enquiry_code} · ${
                  enquiry.listing.title || enquiry.listing.listing_code
                } · ${enquiry.industry_name || 'Industry'}`,
              }))}
              onChange={(event) => selectStartEnquiry(event.target.value)}
            />
          )}

          <Textarea
            label="Opening message"
            rows={2}
            value={startMessage}
            hint="Optional context. Proposal terms are recorded separately and never edited."
            onChange={(event) => setStartMessage(event.target.value)}
          />

          {renderProposalForm(startProposal, setStartProposal, startErrors, 'start')}

          <Input
            label="Negotiation expiry (optional)"
            type="datetime-local"
            value={startExpiresAt}
            hint="The server expires the thread after this time; pending proposals are marked expired."
            onChange={(event) => setStartExpiresAt(event.target.value)}
          />

          {startFormError && (
            <p className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-3 py-2 text-xs font-semibold text-[#991B1B]" role="alert">
              {startFormError}
            </p>
          )}

          <div className="flex justify-end gap-2">
            <Button
              variant="ghost"
              onClick={() => setStartOpen(false)}
              disabled={startSaving}
            >
              Cancel
            </Button>
            <Button
              onClick={() => void submitStart()}
              loading={startSaving}
              disabled={acceptedEnquiries.length === 0}
            >
              Open negotiation thread
            </Button>
          </div>
        </div>
      </Modal>

      {/* Negotiation detail */}
      <Modal
        isOpen={Boolean(selectedNegotiation)}
        onClose={() => setSelectedNegotiation(null)}
        title={
          selectedNegotiation
            ? `Negotiation ${selectedNegotiation.negotiation_code}`
            : 'Negotiation'
        }
        subtitle={
          selectedNegotiation
            ? `${selectedNegotiation.listing_title || selectedNegotiation.listing_code} · ${
                selectedNegotiation.industry_name || 'Industry'
              }`
            : undefined
        }
        maxWidth="max-w-3xl"
      >
        {selectedNegotiation && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge
                label={negotiationStatusLabel(selectedNegotiation.status)}
                tone={negotiationStatusTone(selectedNegotiation.status)}
              />
              {selectedNegotiation.awaiting_party && (
                <span className="rounded-full bg-[#FEF3C7] px-2 py-0.5 text-[10px] font-bold text-[#92400E]">
                  Awaiting {actorLabel(selectedNegotiation.awaiting_party)}
                </span>
              )}
              {selectedNegotiation.agreement_code && (
                <span className="rounded-full bg-[#E7F6ED] px-2 py-0.5 text-[10px] font-bold text-[#0A6B38]">
                  Agreement {selectedNegotiation.agreement_code}
                </span>
              )}
              <span className="text-[11px] text-[#64806F]">
                Version {selectedNegotiation.version}
              </span>
            </div>

            <Notice tone="neutral">{negotiationStatusHint(selectedNegotiation.status)}</Notice>

            <dl className="grid gap-3 text-xs sm:grid-cols-2">
              <div>
                <dt className="font-bold text-[#64806F]">Farmer</dt>
                <dd className="text-[#204836]">
                  {selectedNegotiation.farmer_name || 'Farmer'}{' '}
                  {selectedNegotiation.farmer_code
                    ? `(${selectedNegotiation.farmer_code})`
                    : ''}
                </dd>
              </div>
              <div>
                <dt className="font-bold text-[#64806F]">Industry</dt>
                <dd className="text-[#204836]">
                  {selectedNegotiation.industry_name || 'Industry'}
                </dd>
              </div>
              <div>
                <dt className="font-bold text-[#64806F]">Enquiry</dt>
                <dd className="text-[#204836]">
                  {selectedNegotiation.enquiry_code || selectedNegotiation.enquiry_id}
                </dd>
              </div>
              <div>
                <dt className="font-bold text-[#64806F]">Listing</dt>
                <dd className="text-[#204836]">
                  {selectedNegotiation.listing_title || selectedNegotiation.listing_code} ·{' '}
                  {selectedNegotiation.listing_code}
                </dd>
              </div>
              <div>
                <dt className="font-bold text-[#64806F]">Created</dt>
                <dd className="text-[#204836]">
                  {formatDateTime(selectedNegotiation.created_at)}
                </dd>
              </div>
              <div>
                <dt className="font-bold text-[#64806F]">Expiry</dt>
                <dd className="text-[#204836]">
                  {selectedNegotiation.expires_at
                    ? formatDateTime(selectedNegotiation.expires_at)
                    : 'No expiry recorded'}
                </dd>
              </div>
            </dl>

            <section>
              <div className="mb-2 flex items-center gap-2">
                <History className="h-4 w-4 text-[#0F6E38]" aria-hidden />
                <h4 className="text-sm font-extrabold text-[#0B3D23]">
                  Proposals ({selectedNegotiation.proposals.length})
                </h4>
              </div>
              {selectedNegotiation.proposals.length === 0 ? (
                <p className="rounded-xl border border-dashed border-[#CFE0D5] bg-[#FAFDFB] px-3 py-4 text-xs text-[#64806F]">
                  No proposal has been submitted yet.
                </p>
              ) : (
                <ol className="space-y-3">
                  {selectedNegotiation.proposals.map((proposal) => {
                    const isLatest =
                      selectedNegotiation.latest_proposal?.id === proposal.id;
                    return (
                      <li
                        key={proposal.id}
                        className={`rounded-xl border p-3 ${
                          isLatest
                            ? 'border-[#B9D3C3] bg-[#F7FBF8]'
                            : 'border-[#E3EDE6] bg-white'
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-xs font-extrabold text-[#204836]">
                              {actorLabel(proposal.actor_role)} proposal
                            </span>
                            <StatusBadge
                              label={proposalStatusLabel(proposal.status)}
                              tone={proposalStatusTone(proposal.status)}
                            />
                            {isLatest && (
                              <span className="text-[10px] font-bold text-[#0F6E38]">
                                Latest
                              </span>
                            )}
                          </div>
                          <span className="text-[11px] text-[#64806F]">
                            {formatDateTime(proposal.created_at)}
                          </span>
                        </div>
                        <p className="mt-1.5 text-xs font-semibold text-[#0B3D23]">
                          {formatQuantity(proposal.quantity, proposal.unit)} at{' '}
                          {formatInr(proposal.price_per_unit)} per {proposal.unit}
                        </p>
                        <p className="text-[11px] text-[#4F7360]">
                          {formatNumber(proposal.quantity_kg)} kg ·{' '}
                          {formatInr(proposal.price_per_kg)} per kg · total{' '}
                          {formatInr(proposal.total_value)} · {proposal.currency}
                        </p>
                        <p className="mt-1 text-[11px] text-[#4F7360]">
                          {proposal.collection_or_delivery_date
                            ? `Date ${formatDate(proposal.collection_or_delivery_date)}`
                            : 'No collection or delivery date'}
                          {proposal.location ? ` · ${proposal.location}` : ''}
                        </p>
                        {proposal.terms && (
                          <p className="mt-1 rounded-lg bg-[#F7FAF8] px-2 py-1.5 text-[11px] leading-relaxed text-[#3D5B4B]">
                            {proposal.terms}
                          </p>
                        )}
                        {proposal.status === 'pending' &&
                          isLatest &&
                          canRespondToProposal(selectedNegotiation, role) && (
                            <div className="mt-2 flex flex-wrap gap-2">
                              <Button
                                size="sm"
                                onClick={() =>
                                  openAction('accept-proposal', {
                                    proposalId: proposal.id,
                                  })
                                }
                              >
                                Accept proposal
                              </Button>
                              <Button
                                size="sm"
                                variant="secondary"
                                onClick={() =>
                                  openAction('counter-proposal', {
                                    proposalId: proposal.id,
                                  })
                                }
                              >
                                Counterproposal
                              </Button>
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() =>
                                  openAction('reject-proposal', {
                                    proposalId: proposal.id,
                                  })
                                }
                              >
                                Reject
                              </Button>
                            </div>
                          )}
                        {proposal.status === 'pending' &&
                          isLatest &&
                          canWithdrawProposal(selectedNegotiation, role) && (
                            <div className="mt-2">
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() =>
                                  openAction('withdraw-proposal', {
                                    proposalId: proposal.id,
                                  })
                                }
                              >
                                Withdraw
                              </Button>
                            </div>
                          )}
                      </li>
                    );
                  })}
                </ol>
              )}
              {canSubmitNewProposal(selectedNegotiation, role) && (
                <div className="mt-3">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => openAction('submit-proposal')}
                  >
                    Submit a proposal
                  </Button>
                </div>
              )}
            </section>

            <section>
              <h4 className="mb-2 text-sm font-extrabold text-[#0B3D23]">History</h4>
              {negotiationHistoryError ? (
                <ErrorState
                  title="Could not load history"
                  message={negotiationHistoryError}
                  onRetry={() =>
                    void refreshNegotiationHistory(selectedNegotiation.id)
                  }
                />
              ) : negotiationHistoryLoading ? (
                <LoadingState label="Loading negotiation history." skeleton rows={3} />
              ) : negotiationHistory.length === 0 ? (
                <p className="text-xs text-[#64806F]">No history recorded yet.</p>
              ) : (
                <ol className="space-y-2">
                  {negotiationHistory.map((event) => (
                    <li
                      key={event.id}
                      className="rounded-xl border border-[#E3EDE6] bg-white px-3 py-2 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-bold text-[#204836]">
                          {negotiationEventLabel(event.action)}
                        </span>
                        <span className="text-[11px] text-[#64806F]">
                          {formatDateTime(event.created_at)}
                        </span>
                      </div>
                      <p className="text-[11px] text-[#64806F]">
                        {actorLabel(event.actor_role)}
                        {event.reason ? ` · ${event.reason}` : ''}
                        {event.message ? ` · ${event.message}` : ''}
                      </p>
                    </li>
                  ))}
                </ol>
              )}
            </section>

            <div className="flex flex-wrap justify-end gap-2 border-t border-[#E3EDE6] pt-4">
              {selectedNegotiation.agreement_id && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => void openAgreementById(selectedNegotiation.agreement_id!)}
                >
                  View agreement
                </Button>
              )}
              {canCreateAgreement(selectedNegotiation, role) && (
                <Button
                  size="sm"
                  icon={<FileText className="h-3.5 w-3.5" />}
                  onClick={() => openAction('create-agreement')}
                >
                  Create agreement
                </Button>
              )}
              {canCancelNegotiation(selectedNegotiation, role) && (
                <Button
                  size="sm"
                  variant="danger"
                  onClick={() => openAction('cancel-negotiation')}
                >
                  Cancel negotiation
                </Button>
              )}
            </div>
          </div>
        )}
      </Modal>

      {/* Agreement detail */}
      <Modal
        isOpen={Boolean(selectedAgreement)}
        onClose={() => setSelectedAgreement(null)}
        title={
          selectedAgreement
            ? `Agreement ${selectedAgreement.agreement_code}`
            : 'Agreement'
        }
        subtitle={
          selectedAgreement
            ? `${selectedAgreement.listing_code} · ${
                selectedAgreement.industry_name || 'Industry'
              }`
            : undefined
        }
        maxWidth="max-w-3xl"
      >
        {selectedAgreement && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge
                label={agreementStatusLabel(selectedAgreement.status)}
                tone={agreementStatusTone(selectedAgreement.status)}
              />
              <span className="text-[11px] text-[#64806F]">
                Version {selectedAgreement.version}
              </span>
              {selectedAgreement.negotiation_code && (
                <span className="rounded-full bg-[#F0F9FF] px-2 py-0.5 text-[10px] font-bold text-[#0C4A6E]">
                  {selectedAgreement.negotiation_code}
                </span>
              )}
            </div>

            <Notice tone="warning">{AGREEMENT_DISCLAIMER}</Notice>

            <dl className="grid gap-3 text-xs sm:grid-cols-2">
              <div>
                <dt className="font-bold text-[#64806F]">Farmer</dt>
                <dd className="text-[#204836]">
                  {selectedAgreement.farmer_name || 'Farmer'}{' '}
                  {selectedAgreement.farmer_code
                    ? `(${selectedAgreement.farmer_code})`
                    : ''}
                </dd>
              </div>
              <div>
                <dt className="font-bold text-[#64806F]">Industry</dt>
                <dd className="text-[#204836]">
                  {selectedAgreement.industry_name || 'Industry'}
                </dd>
              </div>
              <div>
                <dt className="font-bold text-[#64806F]">Terms</dt>
                <dd className="text-[#204836]">
                  {formatQuantity(selectedAgreement.quantity, selectedAgreement.unit)} at{' '}
                  {formatInr(selectedAgreement.price_per_unit)} per unit
                </dd>
              </div>
              <div>
                <dt className="font-bold text-[#64806F]">Total value</dt>
                <dd className="text-[#204836]">
                  {formatInr(selectedAgreement.total_value)} ({selectedAgreement.currency})
                </dd>
              </div>
              <div>
                <dt className="font-bold text-[#64806F]">Agreed date</dt>
                <dd className="text-[#204836]">
                  {selectedAgreement.collection_or_delivery_date
                    ? formatDate(selectedAgreement.collection_or_delivery_date)
                    : 'Not recorded'}
                </dd>
              </div>
              <div>
                <dt className="font-bold text-[#64806F]">Location</dt>
                <dd className="text-[#204836]">
                  {selectedAgreement.location || 'Not recorded'}
                </dd>
              </div>
            </dl>

            {selectedAgreement.terms && (
              <div>
                <h4 className="text-xs font-bold text-[#64806F]">Recorded terms</h4>
                <p className="mt-1 rounded-xl bg-[#F7FAF8] px-3 py-2 text-xs leading-relaxed text-[#3D5B4B]">
                  {selectedAgreement.terms}
                </p>
              </div>
            )}

            {selectedAgreement.cancellation_reason && (
              <Notice tone="warning" title="Cancellation reason">
                {selectedAgreement.cancellation_reason}
              </Notice>
            )}
            {selectedAgreement.dispute_reason && (
              <Notice tone="warning" title="Dispute reason">
                {selectedAgreement.dispute_reason}
              </Notice>
            )}

            <section>
              <h4 className="mb-2 text-sm font-extrabold text-[#0B3D23]">History</h4>
              {agreementHistoryError ? (
                <ErrorState
                  title="Could not load history"
                  message={agreementHistoryError}
                  onRetry={() => void refreshAgreementHistory(selectedAgreement.id)}
                />
              ) : agreementHistoryLoading ? (
                <LoadingState label="Loading agreement history." skeleton rows={3} />
              ) : agreementHistory.length === 0 ? (
                <p className="text-xs text-[#64806F]">No history recorded yet.</p>
              ) : (
                <ol className="space-y-2">
                  {agreementHistory.map((event) => (
                    <li
                      key={event.id}
                      className="rounded-xl border border-[#E3EDE6] bg-white px-3 py-2 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-bold text-[#204836]">
                          {agreementEventLabel(event.action)}
                        </span>
                        <span className="text-[11px] text-[#64806F]">
                          {formatDateTime(event.created_at)}
                        </span>
                      </div>
                      <p className="text-[11px] text-[#64806F]">
                        {actorLabel(event.actor_role)}
                        {event.reason ? ` · ${event.reason}` : ''}
                        {event.message ? ` · ${event.message}` : ''}
                      </p>
                    </li>
                  ))}
                </ol>
              )}
            </section>

            {canUpdateAgreement(selectedAgreement, role) ? (
              <div className="flex flex-wrap gap-2 border-t border-[#E3EDE6] pt-4">
                {nextAgreementStatuses(selectedAgreement.status).map((status) => (
                  <Button
                    key={status}
                    size="sm"
                    variant={
                      status === 'cancelled' || status === 'disputed'
                        ? 'outline'
                        : status === 'completed'
                          ? 'primary'
                          : 'secondary'
                    }
                    onClick={() =>
                      openAction('agreement-status', { targetStatus: status })
                    }
                  >
                    Mark {agreementStatusLabel(status).toLowerCase()}
                  </Button>
                ))}
              </div>
            ) : (
              <Notice tone="neutral">
                {selectedAgreement.is_terminal
                  ? 'This agreement is closed. Its history remains available for both parties.'
                  : 'Administrators can read agreement history but cannot change its status.'}
              </Notice>
            )}
          </div>
        )}
      </Modal>

      {/* Action dialog */}
      <Modal
        isOpen={Boolean(action)}
        onClose={closeAction}
        title={actionTitle}
        subtitle={
          action?.kind === 'create-agreement' || action?.kind === 'agreement-status'
            ? 'This recorded action is appended to the history and cannot be erased.'
            : 'Every proposal and response is preserved in the negotiation history.'
        }
        maxWidth="max-w-2xl"
      >
        {action && (
          <div className="space-y-4">
            {actionTargetAgreement && (
              <Notice tone="neutral">
                <span className="font-bold">{actionTargetAgreement.agreement_code}</span> ·{' '}
                {formatQuantity(
                  actionTargetAgreement.quantity,
                  actionTargetAgreement.unit,
                )}{' '}
                at {formatInr(actionTargetAgreement.price_per_unit)} per unit ·{' '}
                {formatInr(actionTargetAgreement.total_value)} total
              </Notice>
            )}
            {actionProposalTarget && (
              <Notice tone="neutral">
                <span className="font-bold">
                  {actorLabel(actionProposalTarget.actor_role)} proposal
                </span>{' '}
                · {formatQuantity(actionProposalTarget.quantity, actionProposalTarget.unit)} at{' '}
                {formatInr(actionProposalTarget.price_per_unit)} per unit ·{' '}
                {actionProposalTarget.currency}
              </Notice>
            )}

            {(action.kind === 'submit-proposal' ||
              action.kind === 'counter-proposal') &&
              renderProposalForm(
                actionProposal,
                setActionProposal,
                actionErrors,
                'action',
              )}

            {action.kind === 'accept-proposal' && (
              <Checkbox
                checked={actionConfirmed}
                onChange={(event) => setActionConfirmed(event.target.checked)}
                label="I explicitly accept the recorded quantity, price, date, location and terms."
                hint="Acceptance is attributed to you and cannot be undone. Create the agreement separately."
              />
            )}

            {action.kind === 'create-agreement' && (
              <>
                <Textarea
                  label="Agreement note"
                  rows={2}
                  value={actionMessage}
                  hint="Optional internal note. It is stored in the agreement history."
                  onChange={(event) => setActionMessage(event.target.value)}
                />
                <Checkbox
                  checked={actionConfirmed}
                  onChange={(event) => setActionConfirmed(event.target.checked)}
                  label="I confirm both parties understand these recorded terms."
                  hint="The agreement is created as a draft. It does not confirm payment or delivery."
                />
              </>
            )}

            {action.kind === 'cancel-negotiation' && (
              <Textarea
                label="Cancellation reason"
                rows={3}
                required
                value={actionReason}
                error={
                  actionFormError && !actionReason.trim()
                    ? 'A cancellation reason is required.'
                    : undefined
                }
                onChange={(event) => setActionReason(event.target.value)}
              />
            )}

            {action.kind === 'reject-proposal' && (
              <Textarea
                label="Rejection reason"
                rows={3}
                required
                value={actionReason}
                error={
                  actionFormError && !actionReason.trim()
                    ? 'A rejection reason is required.'
                    : undefined
                }
                onChange={(event) => setActionReason(event.target.value)}
              />
            )}

            {action.kind === 'withdraw-proposal' && (
              <Textarea
                label="Withdrawal reason (optional)"
                rows={2}
                value={actionReason}
                onChange={(event) => setActionReason(event.target.value)}
              />
            )}

            {['accept-proposal', 'reject-proposal', 'withdraw-proposal', 'cancel-negotiation'].includes(
              action.kind,
            ) && (
              <Textarea
                label="Message (optional)"
                rows={2}
                value={actionMessage}
                onChange={(event) => setActionMessage(event.target.value)}
              />
            )}

            {action.kind === 'cancel-negotiation' && (
              <Checkbox
                checked={actionConfirmed}
                onChange={(event) => setActionConfirmed(event.target.checked)}
                label="I understand this cancels the negotiation and withdraws any pending proposal."
              />
            )}

            {action.kind === 'agreement-status' && (
              <>
                <p className="text-xs text-[#4F7360]">
                  {action.targetStatus
                    ? `Change ${actionTargetAgreement?.agreement_code ?? 'agreement'} to ${agreementStatusLabel(
                        action.targetStatus,
                      ).toLowerCase()}.`
                    : 'Choose a status.'}
                </p>
                <Textarea
                  label={
                    action.targetStatus && agreementReasonRequired(action.targetStatus)
                      ? 'Reason (required)'
                      : 'Reason or message (optional)'
                  }
                  rows={3}
                  value={actionReason}
                  error={
                    actionFormError &&
                    action.targetStatus &&
                    agreementReasonRequired(action.targetStatus) &&
                    !actionReason.trim()
                      ? 'A reason is required for this status.'
                      : undefined
                  }
                  onChange={(event) => setActionReason(event.target.value)}
                />
                {['completed', 'cancelled', 'disputed'].includes(
                  action.targetStatus ?? '',
                ) && (
                  <Checkbox
                    checked={actionConfirmed}
                    onChange={(event) => setActionConfirmed(event.target.checked)}
                    label="I confirm this recorded status change is understood by both parties."
                  />
                )}
              </>
            )}

            {actionFormError && (
              <p
                className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-3 py-2 text-xs font-semibold text-[#991B1B]"
                role="alert"
              >
                {actionFormError}
              </p>
            )}

            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={closeAction} disabled={actionSaving}>
                Cancel
              </Button>
              <Button
                onClick={() => void submitAction()}
                loading={actionSaving}
                variant={
                  ['cancel-negotiation', 'reject-proposal'].includes(action.kind)
                    ? 'danger'
                    : 'primary'
                }
              >
                {action.kind === 'submit-proposal'
                  ? 'Submit proposal'
                  : action.kind === 'counter-proposal'
                    ? 'Send counterproposal'
                    : action.kind === 'accept-proposal'
                      ? 'Confirm acceptance'
                      : action.kind === 'reject-proposal'
                        ? 'Reject proposal'
                        : action.kind === 'withdraw-proposal'
                          ? 'Confirm withdrawal'
                          : action.kind === 'cancel-negotiation'
                            ? 'Confirm cancellation'
                            : action.kind === 'create-agreement'
                              ? 'Record agreement'
                              : 'Update agreement'}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};

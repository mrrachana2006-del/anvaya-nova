/**
 * Contract presentation helpers (Phase 3.2.2.3).
 *
 * Kept pure and framework-free so the labels and action rules can be unit-tested without a DOM.
 */
import type { ContractRecord } from '../data/types';

export type ContractRole = 'buyer' | 'farmer';
export type ContractTone = 'success' | 'warning' | 'info' | 'neutral' | 'danger';

export const CONTRACT_STATUS_LABELS: Record<string, string> = {
  generated: 'Generated',
  pending_confirmation: 'Pending confirmation',
  partially_confirmed: 'Partially confirmed',
  confirmed: 'Confirmed',
  cancelled: 'Cancelled',
  draft: 'Draft',
  active: 'Active',
  in_transit: 'In transit',
  delivered: 'Delivered',
  settled: 'Settled',
};

export function contractStatusLabel(status: string): string {
  return CONTRACT_STATUS_LABELS[status] ?? status.replace(/_/g, ' ');
}

export function contractStatusTone(status: string): ContractTone {
  switch (status) {
    case 'confirmed':
      return 'success';
    case 'partially_confirmed':
      return 'info';
    case 'pending_confirmation':
    case 'generated':
      return 'warning';
    case 'cancelled':
      return 'danger';
    default:
      return 'neutral';
  }
}

/** True while either party still has to act. */
export function isAwaitingConfirmation(status: string): boolean {
  return status === 'generated' || status === 'pending_confirmation' || status === 'partially_confirmed';
}

/** A party may confirm only its own side, and only while the contract is open. */
export function canConfirmContract(contract: ContractRecord, role: ContractRole): boolean {
  if (!isAwaitingConfirmation(contract.status)) return false;
  return role === 'buyer' ? !contract.buyer_confirmed : !contract.farmer_confirmed;
}

/** Cancellation stays possible until the record is already cancelled or has moved past trade. */
export function canCancelContract(contract: ContractRecord): boolean {
  return !['cancelled', 'delivered', 'settled', 'in_transit'].includes(contract.status);
}

/** Which party the current state is waiting on, or null when nothing is pending. */
export function awaitingParty(contract: ContractRecord): ContractRole | 'both' | null {
  if (!isAwaitingConfirmation(contract.status)) return null;
  if (!contract.buyer_confirmed && !contract.farmer_confirmed) return 'both';
  if (!contract.buyer_confirmed) return 'buyer';
  if (!contract.farmer_confirmed) return 'farmer';
  return null;
}

/** Short, honest sentence describing the next step for the signed-in party. */
export function contractNextAction(contract: ContractRecord, role: ContractRole): string {
  if (contract.status === 'cancelled') return 'This contract was cancelled and cannot be confirmed.';
  if (contract.status === 'confirmed') return 'Both parties have confirmed this contract.';
  const waiting = awaitingParty(contract);
  if (waiting === null) return 'No action is required.';
  if (waiting === 'both') return 'Both parties still need to confirm.';
  return waiting === role ? 'Your confirmation is required.' : 'Waiting for the other party to confirm.';
}

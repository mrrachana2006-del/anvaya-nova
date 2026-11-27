/**
 * Delivery presentation helpers (Phase 3.2.2.4).
 *
 * Pure and framework-free so labels and action rules can be unit-tested.
 */
import type { DeliveryRecord } from '../data/types';

export type DeliveryRole = 'buyer' | 'farmer';
export type DeliveryTone = 'success' | 'warning' | 'info' | 'neutral' | 'danger';

export const DELIVERY_STATUS_LABELS: Record<string, string> = {
  scheduled: 'Scheduled',
  ready_for_dispatch: 'Ready for dispatch',
  dispatched: 'Dispatched',
  in_transit: 'In transit',
  delivered: 'Delivered',
  partially_received: 'Partially received',
  received: 'Received',
  rejected: 'Rejected',
  cancelled: 'Cancelled',
};

export function deliveryStatusLabel(status: string): string {
  return DELIVERY_STATUS_LABELS[status] ?? status.replace(/_/g, ' ');
}

export function deliveryStatusTone(status: string): DeliveryTone {
  switch (status) {
    case 'delivered':
      return 'success';
    case 'partially_received':
    case 'dispatched':
    case 'in_transit':
      return 'info';
    case 'ready_for_dispatch':
    case 'scheduled':
      return 'warning';
    case 'rejected':
    case 'cancelled':
      return 'danger';
    default:
      return 'neutral';
  }
}

export function canScheduleDelivery(delivery: DeliveryRecord, role: DeliveryRole): boolean {
  return role === 'farmer' && delivery.status === 'scheduled';
}

export function canMarkReady(delivery: DeliveryRecord, role: DeliveryRole): boolean {
  return role === 'farmer' && delivery.status === 'scheduled';
}

export function canDispatch(delivery: DeliveryRecord, role: DeliveryRole): boolean {
  return role === 'farmer' && delivery.status === 'ready_for_dispatch';
}

export function canTransit(delivery: DeliveryRecord, role: DeliveryRole): boolean {
  return role === 'farmer' && delivery.status === 'dispatched';
}

export function canCancelDelivery(delivery: DeliveryRecord, role: DeliveryRole): boolean {
  if (role !== 'farmer') return false;
  return !['delivered', 'rejected', 'cancelled'].includes(delivery.status);
}

export function canAcknowledge(delivery: DeliveryRecord, role: DeliveryRole): boolean {
  return role === 'buyer' && (delivery.status === 'in_transit' || delivery.status === 'partially_received');
}

export function deliveryNextAction(delivery: DeliveryRecord, role: DeliveryRole): string {
  if (role === 'farmer') {
    switch (delivery.status) {
      case 'scheduled':
        return 'Mark ready for dispatch';
      case 'ready_for_dispatch':
        return 'Record dispatch details';
      case 'dispatched':
        return 'Update to in transit';
      default:
        return 'No farmer action required';
    }
  }
  if (delivery.status === 'in_transit' || delivery.status === 'partially_received') {
    return 'Acknowledge receipt';
  }
  return 'No buyer action required';
}

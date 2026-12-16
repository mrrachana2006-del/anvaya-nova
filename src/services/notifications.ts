/**
 * Stage 6.7 — recipient-scoped in-app notifications.
 *
 * Every call resolves the signed-in user on the server from the bearer token;
 * the client never sends a recipient id.
 */
import { api } from '../lib/apiClient';

export interface NotificationItem {
  id: number;
  event_type: string;
  category: string | null;
  severity: string;
  title: string;
  message: string | null;
  link: string | null;
  entity_type: string | null;
  entity_id: string | null;
  is_read: boolean;
  created_at: string | null;
  read_at: string | null;
}

export interface NotificationListResponse {
  total: number;
  page: number;
  page_size: number;
  unread_count: number;
  items: NotificationItem[];
}

export interface NotificationUnreadCountResponse {
  unread_count: number;
}

export interface MarkAllReadResponse {
  marked_read: number;
  unread_count: number;
}

export interface NotificationQuery {
  page?: number;
  page_size?: number;
  unread_only?: boolean;
}

export function fetchNotifications(
  query: NotificationQuery = {},
): Promise<NotificationListResponse> {
  return api.get<NotificationListResponse>('/notifications', {
    page: query.page ?? 1,
    page_size: query.page_size ?? 20,
    unread_only: query.unread_only ?? false,
  });
}

export function fetchUnreadCount(): Promise<NotificationUnreadCountResponse> {
  return api.get<NotificationUnreadCountResponse>('/notifications/unread-count');
}

export function markNotificationRead(id: number): Promise<NotificationItem> {
  return api.post<NotificationItem>(`/notifications/${id}/read`);
}

export function markAllNotificationsRead(): Promise<MarkAllReadResponse> {
  return api.post<MarkAllReadResponse>('/notifications/read-all');
}

/**
 * Shared notification state for the authenticated shell.
 *
 * The provider is mounted once per authenticated session. It keeps the header
 * badge, the dropdown/modal and the notifications page in agreement, and only
 * reads from the recipient-scoped API — no mock activity is ever injected.
 */
import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import { useAuth } from './auth';
import {
  fetchNotifications,
  markAllNotificationsRead as apiMarkAllRead,
  markNotificationRead as apiMarkRead,
  type NotificationItem,
} from '../services/notifications';

const RECENT_LIMIT = 8;

interface NotificationsContextValue {
  items: NotificationItem[];
  unreadCount: number;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  markRead: (id: number) => Promise<void>;
  markAllRead: () => Promise<void>;
}

const NotificationsContext = createContext<NotificationsContextValue | undefined>(undefined);

function errorMessage(error: unknown): string {
  if (error && typeof error === 'object' && 'message' in error) {
    return String((error as { message?: unknown }).message ?? 'Notifications could not be loaded.');
  }
  return 'Notifications could not be loaded.';
}

export const NotificationsProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user } = useAuth();
  // Depend on the stable user id, not the user object identity. Auth consumers
  // may legitimately return a fresh object per render; keying the refresh
  // callback on that object would recreate it and re-run the effect endlessly.
  const userId = user?.id ?? null;
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (userId === null) {
      setItems([]);
      setUnreadCount(0);
      setError(null);
      return;
    }
    setLoading(true);
    try {
      const data = await fetchNotifications({ page: 1, page_size: RECENT_LIMIT });
      setItems(data.items);
      setUnreadCount(data.unread_count);
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [userId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  // A signed-in user returning to the tab sees the current badge without a
  // polling loop or background worker.
  useEffect(() => {
    if (userId === null) return undefined;
    const onVisible = () => {
      if (document.visibilityState === 'visible') void refresh();
    };
    document.addEventListener('visibilitychange', onVisible);
    return () => document.removeEventListener('visibilitychange', onVisible);
  }, [refresh, userId]);

  const markRead = useCallback(async (id: number) => {
    const target = items.find((item) => item.id === id);
    if (target?.is_read) return;
    try {
      const updated = await apiMarkRead(id);
      setItems((current) => current.map((item) => (item.id === id ? updated : item)));
      setUnreadCount((count) => Math.max(0, count - 1));
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
      throw err;
    }
  }, [items]);

  const markAllRead = useCallback(async () => {
    try {
      await apiMarkAllRead();
      setItems((current) => current.map((item) => ({ ...item, is_read: true })));
      setUnreadCount(0);
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
      throw err;
    }
  }, []);

  const value = useMemo(
    () => ({ items, unreadCount, loading, error, refresh, markRead, markAllRead }),
    [error, items, loading, markAllRead, markRead, refresh, unreadCount],
  );

  return <NotificationsContext.Provider value={value}>{children}</NotificationsContext.Provider>;
};

export function useNotifications(): NotificationsContextValue {
  const context = useContext(NotificationsContext);
  if (!context) {
    throw new Error('useNotifications must be used inside a <NotificationsProvider>.');
  }
  return context;
}

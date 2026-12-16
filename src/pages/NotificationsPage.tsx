/**
 * Stage 6.7 — full in-app notification inbox.
 *
 * Only the signed-in recipient's rows are listed. Items are created by real
 * business events on the server; this page never fabricates an entry.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, CheckCheck, ChevronLeft, ChevronRight, RefreshCw } from 'lucide-react';
import { useNotifications } from '../lib/notifications';
import {
  fetchNotifications,
  type NotificationItem,
  type NotificationListResponse,
} from '../services/notifications';
import { dateTimeLabel, humanize, relativeTime } from '../lib/format';

const PAGE_SIZE = 20;

function severityClasses(severity: string): string {
  switch (severity) {
    case 'critical':
      return 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]';
    case 'warning':
      return 'border-[#FDE68A] bg-[#FFFBEB] text-[#92400E]';
    case 'success':
      return 'border-[#BBF7D0] bg-[#F0FDF4] text-[#166534]';
    default:
      return 'border-[#DCEBE0] bg-[#F7FAF8] text-[#355845]';
  }
}

export const NotificationsPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    unreadCount,
    refresh: refreshBadge,
    markRead,
    markAllRead,
  } = useNotifications();
  const [page, setPage] = useState(1);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [data, setData] = useState<NotificationListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const body = await fetchNotifications({
        page,
        page_size: PAGE_SIZE,
        unread_only: unreadOnly,
      });
      setData(body);
      setError(null);
    } catch (err) {
      setError(
        err && typeof err === 'object' && 'message' in err
          ? String((err as { message?: unknown }).message ?? 'Notifications could not be loaded.')
          : 'Notifications could not be loaded.',
      );
    } finally {
      setLoading(false);
    }
  }, [page, unreadOnly]);

  useEffect(() => {
    void load();
  }, [load]);

  const openItem = async (item: NotificationItem) => {
    if (!item.is_read) {
      try {
        await markRead(item.id);
      } catch {
        /* The business link is still safe to open. */
      }
    }
    if (item.link) {
      navigate(item.link);
    } else {
      await load();
    }
  };

  const markItemRead = async (item: NotificationItem) => {
    try {
      await markRead(item.id);
    } catch {
      /* The reload below surfaces the shared error state. */
    }
    await load();
  };

  const handleMarkAll = async () => {
    try {
      await markAllRead();
      setPage(1);
      await load();
    } catch {
      /* The shared error is rendered by the context refresh below. */
      await load();
    }
  };

  const total = data?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const hasPrevious = page > 1;
  const hasNext = page < pageCount;

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 rounded-2xl border border-[#DFEBE3] bg-white p-5 shadow-soft sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-[9.5px] font-bold uppercase tracking-[0.18em] text-[#4F8B68]">
            In-app inbox
          </p>
          <h1 className="mt-1 flex items-center gap-2 text-xl font-extrabold text-[#0B3D23]">
            <Bell className="h-5 w-5" aria-hidden />
            Notifications
          </h1>
          <p className="mt-1 text-xs text-[#527663]">
            {unreadCount > 0
              ? `${unreadCount} unread notification${unreadCount === 1 ? '' : 's'}`
              : 'You are up to date.'}
            {data ? ` ${total} total in this view.` : ''}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => {
              setPage(1);
              void load();
              void refreshBadge();
            }}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#CFE4D7] bg-[#F0F7F2] px-3 py-2 text-xs font-bold text-[#134D2E] transition-colors hover:bg-[#E3EFE7]"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden />
            Refresh
          </button>
          <button
            onClick={() => void handleMarkAll()}
            disabled={unreadCount === 0}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#0D472B] px-3 py-2 text-xs font-bold text-white transition-colors hover:bg-[#07331E] disabled:cursor-not-allowed disabled:bg-[#9AB3A4]"
          >
            <CheckCheck className="h-3.5 w-3.5" aria-hidden />
            Mark all read
          </button>
        </div>
      </div>

      <div className="flex items-center gap-2">
        {[
          { label: 'All notifications', value: false },
          { label: 'Unread only', value: true },
        ].map((filter) => (
          <button
            key={String(filter.value)}
            onClick={() => {
              setUnreadOnly(filter.value);
              setPage(1);
            }}
            className={`rounded-full border px-3 py-1.5 text-[11px] font-bold transition-colors ${
              unreadOnly === filter.value
                ? 'border-[#0D472B] bg-[#0D472B] text-white'
                : 'border-[#D5E5DA] bg-white text-[#355845] hover:bg-[#F2F8F4]'
            }`}
          >
            {filter.label}
          </button>
        ))}
      </div>

      {error ? (
        <div className="rounded-2xl border border-[#FDE68A] bg-[#FFFBEB] p-5 text-center">
          <p className="text-sm font-bold text-[#92400E]">Notifications could not be loaded</p>
          <p className="mt-1 text-xs text-[#7C5A1E]">{error}</p>
          <button
            onClick={() => void load()}
            className="mt-3 rounded-xl bg-[#92400E] px-3 py-2 text-xs font-bold text-white"
          >
            Try again
          </button>
        </div>
      ) : loading && !data ? (
        <div className="rounded-2xl border border-[#DFEBE3] bg-white p-6 text-center text-xs text-[#64806F]">
          Loading notifications…
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="rounded-2xl border border-[#DFEBE3] bg-white p-8 text-center">
          <Bell className="mx-auto h-8 w-8 text-[#9AB3A4]" aria-hidden />
          <p className="mt-3 text-sm font-bold text-[#204836]">
            {unreadOnly ? 'No unread notifications' : 'No notifications yet'}
          </p>
          <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-[#64806F]">
            Notifications appear when an enquiry, proposal, agreement or verification decision
            actually happens. Nothing is generated for demonstration purposes.
          </p>
        </div>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-[#DFEBE3] bg-white shadow-soft">
          <ul className="divide-y divide-[#EEF5F0]">
            {data.items.map((item) => (
              <li key={item.id}>
                <div
                  className={`flex flex-col gap-2 p-4 transition-colors sm:flex-row sm:items-start ${
                    item.is_read ? 'bg-white' : 'bg-[#F7FCF9]'
                  }`}
                >
                  <span
                    className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${
                      item.is_read ? 'bg-[#C9DCCF]' : 'bg-[#10B981]'
                    }`}
                    aria-label={item.is_read ? 'Read' : 'Unread'}
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-full border border-[#DCEBE0] bg-[#F7FAF8] px-2 py-0.5 text-[9.5px] font-bold uppercase tracking-wide text-[#4F7360]">
                        {humanize(item.event_type)}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[9.5px] font-bold uppercase tracking-wide ${severityClasses(item.severity)}`}
                      >
                        {item.severity}
                      </span>
                      <span
                        className="text-[10.5px] text-[#6E907E]"
                        title={dateTimeLabel(item.created_at)}
                      >
                        {relativeTime(item.created_at)}
                      </span>
                    </div>
                    <p
                      className={`mt-1.5 text-sm ${
                        item.is_read
                          ? 'font-semibold text-[#355845]'
                          : 'font-extrabold text-[#0D3A24]'
                      }`}
                    >
                      {item.title}
                    </p>
                    {item.message && (
                      <p className="mt-1 text-xs leading-relaxed text-[#527663]">{item.message}</p>
                    )}
                    <div className="mt-2 flex flex-wrap items-center gap-3 text-[11px] font-bold">
                      {item.link && (
                        <button
                          onClick={() => void openItem(item)}
                          className="text-[#0D6F39] underline-offset-2 hover:underline"
                        >
                          Open related record
                        </button>
                      )}
                      {!item.is_read && (
                        <button
                          onClick={() => void markItemRead(item)}
                          className="text-[#527663] underline-offset-2 hover:underline"
                        >
                          Mark read
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              </li>
            ))}
          </ul>
          <div className="flex items-center justify-between border-t border-[#EEF5F0] px-4 py-3 text-xs text-[#527663]">
            <span>
              Page {page} of {pageCount} · {total} notification{total === 1 ? '' : 's'}
            </span>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setPage((current) => Math.max(1, current - 1))}
                disabled={!hasPrevious || loading}
                className="inline-flex items-center gap-1 rounded-lg border border-[#D5E5DA] px-2.5 py-1.5 font-bold text-[#355845] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden />
                Previous
              </button>
              <button
                onClick={() => setPage((current) => current + 1)}
                disabled={!hasNext || loading}
                className="inline-flex items-center gap-1 rounded-lg border border-[#D5E5DA] px-2.5 py-1.5 font-bold text-[#355845] disabled:cursor-not-allowed disabled:opacity-50"
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" aria-hidden />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

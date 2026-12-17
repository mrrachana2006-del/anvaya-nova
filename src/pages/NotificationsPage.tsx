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
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  ProvenanceBadge,
  SectionCard,
  StatusBadge,
} from '../components/ui';

const PAGE_SIZE = 20;

function severityTone(severity: string): 'danger' | 'warning' | 'success' | 'info' | 'neutral' {
  switch (severity) {
    case 'critical':
      return 'danger';
    case 'warning':
      return 'warning';
    case 'success':
      return 'success';
    case 'info':
      return 'info';
    default:
      return 'neutral';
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
    <div className="space-y-6">
      <PageHeader
        title="Notifications"
        subtitle={unreadCount > 0
          ? `${unreadCount} unread notification${unreadCount === 1 ? '' : 's'}${data ? ` · ${total} total` : ''}`
          : data
          ? `You are up to date. ${total} total in this view.`
          : 'You are up to date.'}
        eyebrow="In-app inbox"
        icon={<Bell className="h-6 w-6" />}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setPage(1);
                void load();
                void refreshBadge();
              }}
              icon={<RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />}
              disabled={loading}
            >
              Refresh
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => void handleMarkAll()}
              disabled={unreadCount === 0}
              icon={<CheckCheck className="w-3.5 h-3.5" />}
            >
              Mark all read
            </Button>
          </div>
        }
        meta={
          <div className="flex flex-wrap items-center gap-2">
            {[
              { label: 'All notifications', value: false },
              { label: 'Unread only', value: true },
            ].map((filter) => (
              <Button
                key={String(filter.value)}
                variant={unreadOnly === filter.value ? 'primary' : 'outline'}
                size="sm"
                onClick={() => {
                  setUnreadOnly(filter.value);
                  setPage(1);
                }}
              >
                {filter.label}
              </Button>
            ))}
          </div>
        }
      />

      {error ? (
        <ErrorState
          title="Notifications could not be loaded"
          message={error}
          onRetry={() => void load()}
        />
      ) : loading && !data ? (
        <LoadingState label="Loading notifications…" />
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          title={unreadOnly ? 'No unread notifications' : 'No notifications yet'}
          message="Notifications appear when an enquiry, proposal, agreement or verification decision actually happens. Nothing is generated for demonstration purposes."
          icon={<Bell className="h-5 w-5" />}
        />
      ) : (
        <SectionCard
          title="Notification inbox"
          subtitle={`${total} notification${total === 1 ? '' : 's'} · Page ${page} of ${pageCount}`}
          icon={<Bell className="h-5 w-5" />}
        >
          <ul className="divide-y divide-slate-100">
            {data.items.map((item) => (
              <li key={item.id}>
                <div
                  className={`flex flex-col gap-2 p-4 transition-colors sm:flex-row sm:items-start ${
                    item.is_read ? 'bg-white' : 'bg-slate-50'
                  }`}
                >
                  <StatusBadge
                    tone={item.is_read ? 'neutral' : 'success'}
                    size="xs"
                    className="mt-1.5 shrink-0"
                  >
                    {item.is_read ? 'Read' : 'Unread'}
                  </StatusBadge>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge
                        tone="neutral"
                        size="xs"
                        dot={false}
                      >
                        {humanize(item.event_type)}
                      </StatusBadge>
                      <StatusBadge
                        tone={severityTone(item.severity)}
                        size="xs"
                      >
                        {item.severity}
                      </StatusBadge>
                      <span
                        className="text-[10.5px] text-slate-500"
                        title={dateTimeLabel(item.created_at)}
                      >
                        {relativeTime(item.created_at)}
                      </span>
                    </div>
                    <p
                      className={`mt-1.5 text-sm ${
                        item.is_read
                          ? 'font-semibold text-slate-700'
                          : 'font-extrabold text-slate-900'
                      }`}
                    >
                      {item.title}
                    </p>
                    {item.message && (
                      <p className="mt-1 text-xs leading-relaxed text-slate-500">{item.message}</p>
                    )}
                    <div className="mt-2 flex flex-wrap items-center gap-3 text-[11px] font-bold">
                      {item.link && (
                        <Button
                          variant="ghost"
                          size="sm"
                          className="p-0 h-auto"
                          onClick={() => void openItem(item)}
                        >
                          Open related record
                        </Button>
                      )}
                      {!item.is_read && (
                        <Button
                          variant="ghost"
                          size="sm"
                          className="p-0 h-auto"
                          onClick={() => void markItemRead(item)}
                        >
                          Mark read
                        </Button>
                      )}
                    </div>
                  </div>
                </div>
              </li>
            ))}
          </ul>
          <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3 text-xs text-slate-500">
            <span>
              Page {page} of {pageCount} · {total} notification{total === 1 ? '' : 's'}
            </span>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setPage((current) => Math.max(1, current - 1))}
                disabled={!hasPrevious || loading}
                icon={<ChevronLeft className="w-3.5 h-3.5" />}
              >
                Previous
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setPage((current) => current + 1)}
                disabled={!hasNext || loading}
                trailingIcon={<ChevronRight className="w-3.5 h-3.5" />}
              >
                Next
              </Button>
            </div>
          </div>
        </SectionCard>
      )}
    </div>
  );
};

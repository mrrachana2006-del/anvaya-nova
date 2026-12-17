import React from 'react';
import { ArrowDown, ArrowUp, ChevronsUpDown } from 'lucide-react';
import { cx } from '../../lib/format';
import { EmptyState, ErrorState, LoadingState } from './States';

export interface Column<T> {
  /** Stable key used for sorting and React keys. */
  key: string;
  header: React.ReactNode;
  /** Cell renderer. Receives the row and its index. */
  render: (row: T, index: number) => React.ReactNode;
  align?: 'left' | 'right' | 'center';
  className?: string;
  headerClassName?: string;
  /** Value used when `sortable` is on. Return a string or number. */
  sortValue?: (row: T) => string | number;
  sortable?: boolean;
  /** Tailwind width hint, e.g. "w-28". */
  width?: string;
}

export type SortDirection = 'asc' | 'desc';

export interface DataTableProps<T> {
  columns: Column<T>[];
  rows: T[] | null | undefined;
  rowKey: (row: T, index: number) => string | number;
  loading?: boolean;
  error?: { message: string; retry?: () => void; offline?: boolean } | null;
  emptyTitle?: string;
  emptyMessage?: string;
  emptyAction?: React.ReactNode;
  onRowClick?: (row: T) => void;
  className?: string;
  /** Caption for screen readers; required for accessible tables. */
  caption?: string;
  footer?: React.ReactNode;
  /** Enables client-side sorting via column headers. */
  clientSort?: boolean;
  initialSort?: { key: string; direction: SortDirection };
  dense?: boolean;
  /** Sticky header */
  stickyHeader?: boolean;
}

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  loading = false,
  error = null,
  emptyTitle = 'No records yet',
  emptyMessage,
  emptyAction,
  onRowClick,
  className,
  caption,
  footer,
  clientSort = false,
  initialSort,
  dense = false,
  stickyHeader = true,
}: DataTableProps<T>) {
  const [sort, setSort] = React.useState<{ key: string; direction: SortDirection } | null>(
    initialSort ?? null,
  );

  const sortedRows = React.useMemo(() => {
    if (!clientSort || !sort || !rows) return rows ?? [];
    const column = columns.find((item) => item.key === sort.key);
    if (!column?.sortValue) return rows;
    const factor = sort.direction === 'asc' ? 1 : -1;
    return [...rows].sort((a, b) => {
      const av = column.sortValue!(a);
      const bv = column.sortValue!(b);
      if (typeof av === 'number' && typeof bv === 'number') return (av - bv) * factor;
      return String(av).localeCompare(String(bv), 'en-IN') * factor;
    });
  }, [clientSort, sort, rows, columns]);

  const toggleSort = (column: Column<T>) => {
    if (!column.sortable) return;
    setSort((current) => {
      if (current?.key !== column.key) return { key: column.key, direction: 'asc' };
      if (current.direction === 'asc') return { key: column.key, direction: 'desc' };
      return null;
    });
  };

  if (loading) {
    return (
      <div className={cx('p-4', className)}>
        <LoadingState skeleton rows={5} />
      </div>
    );
  }

  if (error) {
    return (
      <div className={cx('p-4', className)}>
        <ErrorState
          title="Could not load this table"
          message={error.message}
          onRetry={error.retry}
          offline={error.offline}
        />
      </div>
    );
  }

  if (!rows || rows.length === 0) {
    return (
      <div className={cx('p-4', className)}>
        <EmptyState title={emptyTitle} message={emptyMessage} action={emptyAction} />
      </div>
    );
  }

  const alignClass = (align?: Column<T>['align']) =>
    align === 'right' ? 'text-right' : align === 'center' ? 'text-center' : 'text-left';

  return (
    <div className={cx('overflow-x-auto', className)}>
      <table className="w-full border-collapse text-xs">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead className={stickyHeader ? 'sticky top-0 z-10' : ''}>
          <tr className="border-y border-slate-200 bg-slate-50">
            {columns.map((column) => {
              const isSorted = sort?.key === column.key;
              const canSort = clientSort && column.sortable;
              return (
                <th
                  key={column.key}
                  scope="col"
                  aria-sort={
                    isSorted ? (sort!.direction === 'asc' ? 'ascending' : 'descending') : undefined
                  }
                  className={cx(
                    'whitespace-nowrap px-4 py-2.5 text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500',
                    alignClass(column.align),
                    column.width,
                    column.headerClassName,
                  )}
                >
                  {canSort ? (
                    <button
                      type="button"
                      onClick={() => toggleSort(column)}
                      className={cx(
                        'inline-flex items-center gap-1 transition-colors hover:text-slate-900',
                        column.align === 'right' && 'flex-row-reverse',
                      )}
                    >
                      {column.header}
                      {isSorted ? (
                        sort!.direction === 'asc' ? (
                          <ArrowUp className="h-3 w-3" aria-hidden />
                        ) : (
                          <ArrowDown className="h-3 w-3" aria-hidden />
                        )
                      ) : (
                        <ChevronsUpDown className="h-3 w-3 opacity-40" aria-hidden />
                      )}
                    </button>
                  ) : (
                    column.header
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {sortedRows.map((row, index) => (
            <tr
              key={rowKey(row, index)}
              onClick={onRowClick ? () => onRowClick(row) : undefined}
              tabIndex={onRowClick ? 0 : undefined}
              onKeyDown={
                onRowClick
                  ? (event) => {
                      if (event.key === 'Enter' || event.key === ' ') {
                        event.preventDefault();
                        onRowClick(row);
                      }
                    }
                  : undefined
              }
              className={cx(
                'transition-colors',
                onRowClick && 'cursor-pointer hover:bg-slate-100/50 focus:bg-slate-100/50 focus:outline-none',
              )}
            >
              {columns.map((column) => (
                <td
                  key={column.key}
                  className={cx(
                    'px-4 text-slate-700',
                    dense ? 'py-2' : 'py-2.5',
                    alignClass(column.align),
                    column.className,
                  )}
                >
                  {column.render(row, index)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
        {footer && (
          <tfoot>
            <tr className="border-t-2 border-slate-200 bg-slate-50">
              <td colSpan={columns.length} className="px-4 py-3">
                {footer}
              </td>
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  );
}
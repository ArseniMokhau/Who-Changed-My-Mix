'use client';

import { useVerifications } from '@/api/hooks';
import { checkBadge, checkDetail, formatClock } from '@/lib/format';
import { useNow } from '@/lib/use-now';
import { Badge, EmptyState, ErrorState, focusClass, LoadingState } from './ui';

const SHOWN = 6;

export function RecentChecks({
  selectedId,
  onSelect,
}: {
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const { data, isPending, isError, error, refetch } = useVerifications();
  const now = useNow(5_000);

  return (
    <section id="recent-checks" aria-labelledby="recent-checks-title" className="scroll-mt-4 space-y-3">
      <h2 id="recent-checks-title" className="text-lg font-semibold">
        Recent checks
      </h2>
      {isPending && <LoadingState label="Loading recent checks" />}
      {isError && <ErrorState error={error} onRetry={() => refetch()} />}
      {data && data.items.length === 0 && <EmptyState>No checks yet. Drop a file above to run the first one.</EmptyState>}
      {data && data.items.length > 0 && (
        <ul className="space-y-2">
          {data.items.slice(0, SHOWN).map((verification) => {
            const badge = checkBadge(verification, now);
            const selected = verification.id === selectedId;
            return (
              <li key={verification.id}>
                <button
                  type="button"
                  aria-current={selected ? 'true' : undefined}
                  onClick={() => onSelect(verification.id)}
                  className={`flex min-h-16 w-full items-center gap-3 rounded-xl border bg-surface px-4 py-3 text-left transition-colors hover:border-border-strong ${focusClass} ${
                    selected ? 'border-link ring-1 ring-link' : 'border-border'
                  }`}
                >
                  <Badge tone={badge.tone} icon={badge.icon}>
                    {badge.label}
                  </Badge>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-medium">{verification.fileName}</span>
                    <span className="block text-sm text-muted">{checkDetail(verification, now)}</span>
                  </span>
                  <time dateTime={verification.createdAt} className="text-sm text-muted">
                    {formatClock(verification.createdAt)}
                  </time>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

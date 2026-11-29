'use client';

import { useSongs, useVerifications } from '@/api/hooks';
import { songsInFlight } from '@/lib/format';

function Stat({ value, label }: { value: number | undefined; label: string }) {
  return (
    <div className="flex flex-col rounded-xl border border-border bg-surface p-4 sm:p-5">
      <dt className="order-last mt-1 text-sm text-muted">{label}</dt>
      <dd className="text-3xl font-semibold tabular-nums">
        {value === undefined ? <span className="text-muted">–</span> : value.toLocaleString('en-US')}
      </dd>
    </div>
  );
}

export function StatsRow() {
  const songs = useSongs();
  const verifications = useVerifications();
  const counts = songs.data?.counts;

  return (
    <section aria-label="Totals">
      <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4" aria-busy={songs.isPending || verifications.isPending}>
        <Stat value={counts?.CONFIRMED} label="originals on chain" />
        <Stat value={counts && songsInFlight(counts)} label="on their way to chain" />
        <Stat value={verifications.data?.total} label="files checked" />
        <Stat value={verifications.data?.manipulated} label="looked modified" />
      </dl>
    </section>
  );
}

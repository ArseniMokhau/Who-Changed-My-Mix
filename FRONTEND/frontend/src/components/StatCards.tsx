'use client';

import { useSongs, useVerifications } from '@/api/hooks';
import { songsInFlight } from '@/lib/format';

function Stat({ label, value, note }: { label: string; value: number | undefined; note?: string }) {
  return (
    <div className="rounded-xl border border-border bg-surface p-4 shadow-sm">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="mt-1 text-2xl font-semibold tabular-nums">
        {value === undefined ? <span className="text-muted">–</span> : value}
      </dd>
      {note && <dd className="mt-0.5 text-xs text-muted">{note}</dd>}
    </div>
  );
}

export function StatCards() {
  const songs = useSongs();
  const verifications = useVerifications();
  const counts = songs.data?.counts;

  return (
    <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4" aria-busy={songs.isPending || verifications.isPending}>
      <Stat label="Registered originals" value={counts?.CONFIRMED} note="Confirmed on the chain" />
      <Stat label="On their way" value={counts && songsInFlight(counts)} note="Pending or submitted" />
      <Stat label="Failed registrations" value={counts?.FAILED} />
      <Stat
        label="Verifications"
        value={verifications.data?.total}
        note={verifications.data ? `${verifications.data.manipulated} likely edited` : undefined}
      />
    </dl>
  );
}

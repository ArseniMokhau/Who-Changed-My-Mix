import { SongStatus } from './song.entity';

export type SongCounts = Record<SongStatus, number>;

/** Turns `GROUP BY status` rows (Postgres returns counts as strings) into a count for every status. */
export function countByStatus(
  rows: { status: SongStatus; count: string }[],
): SongCounts {
  const counts: SongCounts = {
    [SongStatus.Pending]: 0,
    [SongStatus.Submitted]: 0,
    [SongStatus.Confirmed]: 0,
    [SongStatus.Failed]: 0,
  };
  for (const row of rows) {
    counts[row.status] = Number(row.count);
  }
  return counts;
}

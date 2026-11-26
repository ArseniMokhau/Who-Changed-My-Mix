import type { SongCounts } from './song-counts';
import { Song, SongStatus } from './song.entity';

export interface RegisterSongBody {
  title?: string;
  artist?: string;
}

export interface SongResponse {
  id: string;
  title: string;
  artist: string | null;
  fileHash: string;
  status: SongStatus;
  txHash: string | null;
  blockNumber: number | null;
  registeredAt: string | null;
  lastError: string | null;
  createdAt: string;
}

export interface SongListResponse {
  items: SongResponse[];
  /** Number of songs in each status, over the whole table. */
  counts: SongCounts;
}

export function toSongResponse(song: Song): SongResponse {
  return {
    id: song.id,
    title: song.title,
    artist: song.artist,
    fileHash: song.fileHash,
    status: song.status,
    txHash: song.txHash,
    blockNumber: song.blockNumber,
    registeredAt: song.registeredAt?.toISOString() ?? null,
    lastError: song.lastError,
    createdAt: song.createdAt.toISOString(),
  };
}

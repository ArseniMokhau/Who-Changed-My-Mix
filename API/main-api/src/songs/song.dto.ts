import { confirmationsOf } from '../blockchain/registration-rules';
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
  /** Block that mined the registration; set before the song is confirmed. */
  blockNumber: number | null;
  /** Blocks on top of blockNumber, counting it; null while not mined or the chain is unknown. */
  confirmations: number | null;
  requiredConfirmations: number;
  registeredAt: string | null;
  registrant: string | null;
  lastError: string | null;
  createdAt: string;
}

export interface SongListResponse {
  items: SongResponse[];
  /** Number of songs in each status, over the whole table. */
  counts: SongCounts;
}

export function toSongResponse(
  song: Song,
  currentBlock: number | null,
  requiredConfirmations: number,
): SongResponse {
  return {
    id: song.id,
    title: song.title,
    artist: song.artist,
    fileHash: song.fileHash,
    status: song.status,
    txHash: song.txHash,
    blockNumber: song.blockNumber,
    confirmations:
      song.blockNumber !== null && currentBlock !== null
        ? confirmationsOf(song.blockNumber, currentBlock)
        : null,
    requiredConfirmations,
    registeredAt: song.registeredAt?.toISOString() ?? null,
    registrant: song.registrant,
    lastError: song.lastError,
    createdAt: song.createdAt.toISOString(),
  };
}

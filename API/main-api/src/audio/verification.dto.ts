import type { BlockchainMatch } from '../songs/registration-rules';
import type { Song } from '../songs/song.entity';
import type { AudioMetadata } from './audio.entity';

export type AiState = 'PENDING' | 'COMPLETED' | 'FAILED';

export interface VerificationResponse {
  id: string;
  fileName: string;
  createdAt: string;
  blockchain: {
    fileHash: string | null;
    match: BlockchainMatch | null;
    matchedSong: { id: string; title: string; artist: string | null } | null;
  };
  ai: {
    status: AiState;
    score: number | null;
    isManipulated: boolean | null;
    error: string | null;
  };
}

export interface VerificationListResponse {
  items: VerificationResponse[];
  total: number;
  manipulated: number;
}

/** The worker stores 'completed' or 'failed'; everything else is still waiting. */
export function toAiState(status: string): AiState {
  if (status === 'completed') return 'COMPLETED';
  if (status === 'failed') return 'FAILED';
  return 'PENDING';
}

export function toVerificationResponse(
  record: AudioMetadata,
  matchedSong: Song | null,
): VerificationResponse {
  return {
    id: record.id,
    fileName: record.originalFileName,
    createdAt: record.createdAt.toISOString(),
    blockchain: {
      fileHash: record.blockchainHash ?? null,
      match: record.blockchainMatch,
      matchedSong: matchedSong
        ? {
            id: matchedSong.id,
            title: matchedSong.title,
            artist: matchedSong.artist,
          }
        : null,
    },
    ai: {
      status: toAiState(record.status),
      score: record.manipulationScore,
      isManipulated: record.isManipulated,
      error: record.aiError,
    },
  };
}

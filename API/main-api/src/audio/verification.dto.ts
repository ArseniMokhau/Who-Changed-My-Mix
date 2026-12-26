import { confirmationsOf } from '../blockchain/registration-rules';
import type { BlockchainMatch } from '../blockchain/registration-rules';
import type { Song } from '../songs/song.entity';
import type { AiLabel, AiSegment } from './ai-result';
import type { AudioMetadata } from './audio.entity';

export type AiState = 'PENDING' | 'COMPLETED' | 'FAILED';

/** What the chain proves for a registered file: these exact bytes, at that time, by that account. */
export interface ChainProof {
  blockNumber: number;
  /** Current block - blockNumber + 1; null when the chain cannot be reached. */
  confirmations: number | null;
  txHash: string | null;
  registrar: string | null;
  registeredAt: string | null;
}

export interface VerificationResponse {
  id: string;
  fileName: string;
  createdAt: string;
  /** Last change to the record, e.g. when the AI result arrived. */
  updatedAt: string;
  blockchain: {
    fileHash: string | null;
    match: BlockchainMatch | null;
    matchedSong: { id: string; title: string; artist: string | null } | null;
    /** Only when match is REGISTERED. */
    proof: ChainProof | null;
  };
  ai: {
    status: AiState;
    score: number | null;
    isManipulated: boolean | null;
    error: string | null;
    label: AiLabel | null;
    segments: AiSegment[] | null;
    modelVersion: string | null;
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

function toProof(
  match: BlockchainMatch | null,
  song: Song | null,
  currentBlock: number | null,
): ChainProof | null {
  if (match !== 'REGISTERED' || !song || song.blockNumber === null) {
    return null;
  }
  return {
    blockNumber: song.blockNumber,
    confirmations:
      currentBlock === null
        ? null
        : confirmationsOf(song.blockNumber, currentBlock),
    txHash: song.txHash,
    registrar: song.registrant,
    registeredAt: song.registeredAt?.toISOString() ?? null,
  };
}

export function toVerificationResponse(
  record: AudioMetadata,
  matchedSong: Song | null,
  currentBlock: number | null,
): VerificationResponse {
  return {
    id: record.id,
    fileName: record.originalFileName,
    createdAt: record.createdAt.toISOString(),
    updatedAt: record.updatedAt.toISOString(),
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
      proof: toProof(record.blockchainMatch, matchedSong, currentBlock),
    },
    ai: {
      status: toAiState(record.status),
      score: record.manipulationScore,
      isManipulated: record.isManipulated,
      error: record.aiError,
      label: record.label,
      segments: record.segments,
      modelVersion: record.modelVersion,
    },
  };
}

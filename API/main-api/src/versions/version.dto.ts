import type { RegistrationStatus } from '../blockchain/chain-entry.entity';
import type { SignatureRequest } from '../blockchain/version-signature';
import { confirmationsOf } from '../blockchain/registration-rules';
import type { HistoryPosition } from './history';
import type { Track } from './track.entity';
import type { ArtifactType, ChangeType, Version } from './version.entity';

export interface VersionResponse {
  id: string;
  trackId: string;
  artifactType: ArtifactType;
  changeType: ChangeType;
  description: string | null;
  source: string | null;
  author: { name: string; address: string };
  fileName: string;
  fileHash: string;
  audioHash: string;
  metadataHash: string;
  durationSec: number;
  parentHashes: string[];
  status: 'AWAITING_SIGNATURE' | RegistrationStatus;
  /** What the author's wallet has to sign. Null once signed, or while no contract is deployed. */
  signatureRequest: SignatureRequest | null;
  signedAt: string | null;
  txHash: string | null;
  blockNumber: number | null;
  confirmations: number | null;
  requiredConfirmations: number;
  registeredAt: string | null;
  lastError: string | null;
  createdAt: string;
}

export interface TrackResponse {
  id: string;
  title: string;
  artist: string | null;
  createdAt: string;
}

export interface TrackListResponse {
  items: TrackResponse[];
}

/** A track with its whole history, oldest version first. */
export interface TrackHistoryResponse extends TrackResponse {
  versions: (VersionResponse & { history: HistoryPosition })[];
}

export function toTrackResponse(track: Track): TrackResponse {
  return {
    id: track.id,
    title: track.title,
    artist: track.artist,
    createdAt: track.createdAt.toISOString(),
  };
}

export function toVersionResponse(
  version: Version,
  chain: {
    currentBlock: number | null;
    requiredConfirmations: number;
    signatureRequest: SignatureRequest | null;
  },
): VersionResponse {
  return {
    id: version.id,
    trackId: version.trackId,
    artifactType: version.artifactType,
    changeType: version.changeType,
    description: version.description,
    source: version.source,
    author: { name: version.authorName, address: version.authorAddress },
    fileName: version.originalFileName,
    fileHash: version.fileHash,
    audioHash: version.audioHash,
    metadataHash: version.metadataHash,
    durationSec: version.durationSec,
    parentHashes: version.parentHashes,
    status: version.signature === null ? 'AWAITING_SIGNATURE' : version.status,
    signatureRequest: chain.signatureRequest,
    signedAt: version.signedAt?.toISOString() ?? null,
    txHash: version.txHash,
    blockNumber: version.blockNumber,
    confirmations:
      version.blockNumber !== null && chain.currentBlock !== null
        ? confirmationsOf(version.blockNumber, chain.currentBlock)
        : null,
    requiredConfirmations: chain.requiredConfirmations,
    registeredAt: version.registeredAt?.toISOString() ?? null,
    lastError: version.lastError,
    createdAt: version.createdAt.toISOString(),
  };
}

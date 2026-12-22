// Shapes returned by the API (API/main-api/src/**/*.dto.ts and blockchain.service.ts).

export type SongStatus = 'PENDING' | 'SUBMITTED' | 'CONFIRMED' | 'FAILED';

export type SongCounts = Record<SongStatus, number>;

export interface Song {
  id: string;
  title: string;
  artist: string | null;
  fileHash: string;
  status: SongStatus;
  txHash: string | null;
  /** Block that mined the registration; set before the song is confirmed. */
  blockNumber: number | null;
  confirmations: number | null;
  requiredConfirmations: number;
  registeredAt: string | null;
  registrant: string | null;
  lastError: string | null;
  createdAt: string;
}

export interface SongList {
  items: Song[];
  counts: SongCounts;
}

export type BlockchainMatch =
  | 'REGISTERED'
  | 'PENDING'
  | 'NOT_REGISTERED'
  | 'CHAIN_MISMATCH'
  | 'CHAIN_UNAVAILABLE';

export type AiStatus = 'PENDING' | 'COMPLETED' | 'FAILED';

export type EditLabel = 'time_stretch' | 'pitch_shift' | 'resample' | 'reverb';

export type AiLabel = 'original' | EditLabel;

export interface AiSegment {
  index: number;
  startSec: number;
  endSec: number;
  /** Model v1 only knows time_stretch and pitch_shift. */
  probs: { original: number } & Partial<Record<EditLabel, number>>;
}

export interface AiResult {
  status: AiStatus;
  score: number | null;
  isManipulated: boolean | null;
  error: string | null;
  label: AiLabel | null;
  segments: AiSegment[] | null;
  modelVersion: string | null;
}

export interface ChainProof {
  blockNumber: number;
  confirmations: number | null;
  txHash: string | null;
  registrar: string | null;
  registeredAt: string | null;
}

export interface Verification {
  id: string;
  fileName: string;
  createdAt: string;
  updatedAt: string;
  blockchain: {
    fileHash: string | null;
    match: BlockchainMatch | null;
    matchedSong: { id: string; title: string; artist: string | null } | null;
    proof: ChainProof | null;
  };
  ai: AiResult;
}

export interface VerificationList {
  items: Verification[];
  total: number;
  manipulated: number;
}

export interface ChainStatus {
  reachable: boolean;
  chainId: number | null;
  contractAddress: string | null;
  contractDeployed: boolean;
  blockNumber: number | null;
  error: string | null;
}

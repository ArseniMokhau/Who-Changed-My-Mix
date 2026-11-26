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
  blockNumber: number | null;
  registeredAt: string | null;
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

export interface AiResult {
  status: AiStatus;
  score: number | null;
  isManipulated: boolean | null;
  error: string | null;
}

export interface Verification {
  id: string;
  fileName: string;
  createdAt: string;
  blockchain: {
    fileHash: string | null;
    match: BlockchainMatch | null;
    matchedSong: { id: string; title: string; artist: string | null } | null;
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

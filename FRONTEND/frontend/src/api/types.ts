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

export type EditLabel = 'time_stretch' | 'pitch_shift' | 'resample';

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

export interface WorkerStatus {
  alive: boolean;
  /** Null when the worker never ran, or when the queue cannot be reached. */
  lastSeenAt: string | null;
  modelVersion: string | null;
  jobsWaiting: number | null;
  error: string | null;
}

export type ArtifactType = 'stem' | 'mix' | 'master' | 'draft';

export type ChangeType = 'initial' | 'edit' | 'mix' | 'master' | 'metadata' | 'other';

export type VersionStatus = 'AWAITING_SIGNATURE' | SongStatus;

/** What the wallet signs (EIP-712), without the EIP712Domain type. */
export interface SignatureRequest {
  domain: { name: string; version: string; chainId: number; verifyingContract: string };
  types: Record<string, { name: string; type: string }[]>;
  primaryType: string;
  message: { fileHash: string; parents: string[]; metadataHash: string; author: string };
}

export interface Track {
  id: string;
  title: string;
  artist: string | null;
  createdAt: string;
}

export interface Version {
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
  status: VersionStatus;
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

export interface HistoryPosition {
  /** 1 for a version without parents, otherwise one more than its deepest parent. */
  generation: number;
  parentIds: string[];
  childIds: string[];
  isLatest: boolean;
}

export type TrackVersion = Version & { history: HistoryPosition };

export interface TrackHistory extends Track {
  versions: TrackVersion[];
}

/** Edit: cuts, tempo and pitch. Mix: single stems. Master: the whole sound. */
export type Scope = 'edit' | 'mix' | 'master';

export interface FoundChange {
  type: string;
  scope: Scope;
  confidence: number;
  stem: string | null;
  amount: number | null;
  detail: string | null;
  /** No rule named it, but its value was measured. Missing in reports made before December 29, 2026. */
  measured?: boolean;
}

export interface Loudness {
  lufs: number;
  range_lu: number;
  crest_db: number;
}

/** Written by AI/ai-worker/report.py. */
export interface ComparisonReport {
  changes: FoundChange[];
  scopes: Partial<Record<Scope, number>>;
  /** How sure the yes/no model is that anything was changed. Null when the stems were not separated. */
  changed: number | null;
  /** True when something was changed that has no name in the program. */
  unnamed_change: boolean;
  /** False when the files share too little, as two different songs do. Missing in reports made before December 24, 2026. */
  comparable?: boolean;
  /** Seconds in the compared file. `missing` is below 0 when something was added. */
  regions: { different: { start: number; end: number }[]; cuts: { at: number; missing: number }[] };
  metrics: {
    tempo_ratio: number;
    pitch_semitones: number;
    similarity: number;
    loudness: { original: Loudness; suspect: Loudness };
    stems: Record<string, { share_before_db: number; share_after_db: number }>;
  };
}

export interface ReportSentence {
  text: string;
  /** The part of the report that the sentence is about. */
  source: string;
  confidence: number;
  written_by: string;
}

export interface ComparedFile {
  /** Null for an uploaded file that is not registered. */
  versionId: string | null;
  fileName: string;
  authorName: string | null;
  changeType: ChangeType | null;
  durationSec: number;
}

export interface Comparison {
  id: string;
  trackId: string;
  original: ComparedFile;
  suspect: ComparedFile;
  /** True when the compared version names the original as a parent. */
  isDirectChild: boolean;
  status: AiStatus;
  error: string | null;
  report: ComparisonReport | null;
  text: { text: string; sentences: ReportSentence[] } | null;
  /** FIXED: our own sentences. WRITING: the language model is asked. CHECKED: its sentences passed the check. */
  textStatus: 'FIXED' | 'WRITING' | 'CHECKED';
  createdAt: string;
}

export type StoredState = 'VALID' | 'CHANGED' | 'MISSING' | 'UNAVAILABLE';

export interface IntegrityMatch {
  version: Version;
  track: Track;
  history: HistoryPosition & { versionsInTrack: number };
  chain: BlockchainMatch;
  storage: { original: StoredState; standard: StoredState; metadata: StoredState };
  /** Does the database still say what the author signed? UNAVAILABLE: the signed metadata cannot be used. */
  record: 'VALID' | 'CHANGED' | 'UNAVAILABLE';
  /** The fields of the database that differ from the signed metadata. */
  changedFields: string[];
}

export interface IntegrityCheck {
  fileHash: string;
  fileName: string;
  /** SAME_AUDIO: the sound is registered, but the file differs, for example in its tags. */
  match: 'EXACT_FILE' | 'SAME_AUDIO' | 'NONE';
  matches: IntegrityMatch[];
}

import { Injectable, Logger } from '@nestjs/common';
import { BlockchainService } from '../blockchain/blockchain.service';
import { RegistrationStatus } from '../blockchain/chain-entry.entity';
import { sha256Hex } from '../blockchain/file-hash';
import { resolveBlockchainMatch } from '../blockchain/registration-rules';
import type {
  BlockchainMatch,
  ChainCheck,
} from '../blockchain/registration-rules';
import type { StoredKind } from '../storage/storage-address';
import { StorageService } from '../storage/storage.service';
import { describeHistory } from './history';
import type { HistoryPosition } from './history';
import { StandardCopyService } from './standard-copy.service';
import { TracksService } from './tracks.service';
import { toTrackResponse } from './version.dto';
import type { TrackResponse, VersionResponse } from './version.dto';
import { Version } from './version.entity';
import { matchesChain } from './version-rules';
import { VersionsService } from './versions.service';

/** VALID: the stored object still has the hash in its name. */
export type StoredState = 'VALID' | 'CHANGED' | 'MISSING' | 'UNAVAILABLE';

export interface IntegrityMatch {
  version: VersionResponse;
  track: TrackResponse;
  history: HistoryPosition & { versionsInTrack: number };
  /** CHAIN_MISMATCH also when author, metadata or parents differ from the chain. */
  chain: BlockchainMatch;
  storage: Record<StoredKind, StoredState>;
}

export interface IntegrityResponse {
  fileName: string;
  fileHash: string;
  audioHash: string;
  /** SAME_AUDIO: the sound is registered, but the file differs, for example in its tags. */
  match: 'EXACT_FILE' | 'SAME_AUDIO' | 'NONE';
  matches: IntegrityMatch[];
}

@Injectable()
export class IntegrityService {
  private readonly logger = new Logger(IntegrityService.name);

  constructor(
    private readonly versions: VersionsService,
    private readonly tracks: TracksService,
    private readonly blockchain: BlockchainService,
    private readonly storage: StorageService,
    private readonly standardCopies: StandardCopyService,
  ) {}

  async check(file: Express.Multer.File): Promise<IntegrityResponse> {
    const fileHash = sha256Hex(file.buffer);
    const { copy } = await this.standardCopies.make(file.buffer);
    const exact = await this.versions.findSigned({ fileHash });
    const found =
      exact.length > 0
        ? exact
        : await this.versions.findSigned({ audioHash: copy.sha256 });
    return {
      fileName: file.originalname,
      fileHash,
      audioHash: copy.sha256,
      match:
        exact.length > 0
          ? 'EXACT_FILE'
          : found.length > 0
            ? 'SAME_AUDIO'
            : 'NONE',
      matches: await Promise.all(found.map((v) => this.examine(v))),
    };
  }

  private async examine(version: Version): Promise<IntegrityMatch> {
    const [track, family, [response], chain, original, standard, metadata] =
      await Promise.all([
        this.tracks.get(version.trackId),
        this.versions.ofTrack(version.trackId),
        this.versions.describe([version]),
        this.checkChain(version),
        this.checkStored('original', version.fileHash),
        this.checkStored('standard', version.audioHash),
        this.checkStored('metadata', version.metadataHash),
      ]);
    return {
      version: response,
      track: toTrackResponse(track),
      history: {
        ...describeHistory(family).get(version.id)!,
        versionsInTrack: family.filter((v) => v.signature !== null).length,
      },
      chain,
      storage: { original, standard, metadata },
    };
  }

  private async checkChain(version: Version): Promise<BlockchainMatch> {
    if (version.status !== RegistrationStatus.Confirmed) {
      return resolveBlockchainMatch(version.status);
    }
    let chain: ChainCheck;
    try {
      const record = await this.blockchain.getVersion(version.fileHash);
      chain =
        record && matchesChain(version, record)
          ? 'registered'
          : 'not-registered';
    } catch (error) {
      this.logger.warn(`Chain check failed: ${(error as Error).message}`);
      chain = 'unavailable';
    }
    return resolveBlockchainMatch(version.status, chain);
  }

  private async checkStored(
    kind: StoredKind,
    hash: string,
  ): Promise<StoredState> {
    try {
      const current = await this.storage.currentHash(kind, hash);
      if (current === null) return 'MISSING';
      return current === hash ? 'VALID' : 'CHANGED';
    } catch (error) {
      this.logger.warn(`Storage check failed: ${(error as Error).message}`);
      return 'UNAVAILABLE';
    }
  }
}

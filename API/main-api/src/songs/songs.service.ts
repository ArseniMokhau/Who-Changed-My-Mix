import { Inject, Injectable, Logger } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { In, Repository } from 'typeorm';
import { BLOCKCHAIN_CONFIG } from '../blockchain/blockchain.config';
import type { BlockchainConfig } from '../blockchain/blockchain.config';
import { BlockchainService } from '../blockchain/blockchain.service';
import { sha256Hex } from '../blockchain/file-hash';
import {
  BlockchainMatch,
  ChainCheck,
  resolveBlockchainMatch,
} from '../blockchain/registration-rules';
import { countByStatus, SongCounts } from './song-counts';
import { toSongResponse } from './song.dto';
import type { SongResponse } from './song.dto';
import { Song, SongStatus } from './song.entity';

export interface SongDetails {
  title: string;
  artist: string | null;
  originalFileName: string;
}

@Injectable()
export class SongsService {
  private readonly logger = new Logger(SongsService.name);

  constructor(
    @InjectRepository(Song) private readonly songs: Repository<Song>,
    private readonly blockchain: BlockchainService,
    @Inject(BLOCKCHAIN_CONFIG) private readonly config: BlockchainConfig,
  ) {}

  /** The current block, or null when the chain cannot be reached. */
  async currentBlock(): Promise<number | null> {
    try {
      return await this.blockchain.getBlockNumber();
    } catch {
      return null;
    }
  }

  /** Response DTOs, with confirmations counted against the current block. */
  async describe(songs: Song[]): Promise<SongResponse[]> {
    const block = songs.some((song) => song.blockNumber !== null)
      ? await this.currentBlock()
      : null;
    return songs.map((song) =>
      toSongResponse(song, block, this.config.confirmations),
    );
  }

  /**
   * Saves the song as PENDING. The registration batcher puts it on the chain later.
   * Registering the same file twice returns the existing song.
   */
  async register(
    file: Buffer,
    details: SongDetails,
  ): Promise<{ song: Song; created: boolean }> {
    const fileHash = sha256Hex(file);
    const existing = await this.songs.findOne({ where: { fileHash } });
    if (existing) {
      return { song: existing, created: false };
    }
    const song = await this.songs.save(
      this.songs.create({ ...details, fileHash }),
    );
    return { song, created: true };
  }

  findById(id: string): Promise<Song | null> {
    return this.songs.findOne({ where: { id } });
  }

  findByIds(ids: string[]): Promise<Song[]> {
    return ids.length === 0
      ? Promise.resolve([])
      : this.songs.findBy({ id: In(ids) });
  }

  /** The newest songs, plus how many songs are in each status overall. */
  async list(limit: number): Promise<{ items: Song[]; counts: SongCounts }> {
    const [items, rows] = await Promise.all([
      this.songs.find({ order: { createdAt: 'DESC' }, take: limit }),
      this.songs
        .createQueryBuilder('song')
        .select('song.status', 'status')
        .addSelect('COUNT(*)', 'count')
        .groupBy('song.status')
        .getRawMany<{ status: SongStatus; count: string }>(),
    ]);
    return { items, counts: countByStatus(rows) };
  }

  /** Fast lookup in the index; a confirmed match is double-checked with a free chain read. */
  async findMatch(
    fileHash: string,
  ): Promise<{ match: BlockchainMatch; song: Song | null }> {
    const song = await this.songs.findOne({ where: { fileHash } });
    if (song?.status !== SongStatus.Confirmed) {
      return { match: resolveBlockchainMatch(song?.status ?? null), song };
    }

    let chain: ChainCheck;
    try {
      chain = (await this.blockchain.getRecord(fileHash))
        ? 'registered'
        : 'not-registered';
    } catch (error) {
      this.logger.warn(`Chain check failed: ${(error as Error).message}`);
      chain = 'unavailable';
    }
    return { match: resolveBlockchainMatch(song.status, chain), song };
  }
}

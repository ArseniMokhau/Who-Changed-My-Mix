import { Injectable, Logger } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { Repository } from 'typeorm';
import { BlockchainService } from '../blockchain/blockchain.service';
import { sha256Hex } from '../blockchain/file-hash';
import {
  BlockchainMatch,
  ChainCheck,
  resolveBlockchainMatch,
} from './registration-rules';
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
  ) {}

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

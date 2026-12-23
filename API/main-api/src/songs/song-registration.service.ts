import { Inject, Injectable } from '@nestjs/common';
import { InjectQueue } from '@nestjs/bull';
import { InjectRepository } from '@nestjs/typeorm';
import type { Queue } from 'bull';
import { Repository } from 'typeorm';
import { BLOCKCHAIN_CONFIG } from '../blockchain/blockchain.config';
import type { BlockchainConfig } from '../blockchain/blockchain.config';
import { BlockchainService } from '../blockchain/blockchain.service';
import { RegistrationBatcher } from '../blockchain/registration-batcher';
import { Song, SongStatus } from './song.entity';

export const REGISTRATION_QUEUE = 'blockchain-registration';

/** Moves songs to the chain. */
@Injectable()
export class SongRegistrationService extends RegistrationBatcher<Song> {
  protected readonly noun = 'Song';

  constructor(
    @InjectRepository(Song) songs: Repository<Song>,
    blockchain: BlockchainService,
    @Inject(BLOCKCHAIN_CONFIG) config: BlockchainConfig,
    @InjectQueue(REGISTRATION_QUEUE) queue: Queue,
  ) {
    super(songs, blockchain, config, queue);
  }

  protected nextBatch(): Promise<Song[]> {
    return this.entries.find({
      where: { status: SongStatus.Pending },
      order: { createdAt: 'ASC' },
      take: this.config.batchSize,
    });
  }

  protected submit(batch: Song[]): Promise<string> {
    return this.blockchain.submitBatch(batch.map((song) => song.fileHash));
  }

  protected async readRecord(song: Song): Promise<Partial<Song> | null> {
    const record = await this.blockchain.getRecord(song.fileHash);
    return (
      record && {
        registeredAt: record.registeredAt,
        registrant: record.registrant,
      }
    );
  }
}

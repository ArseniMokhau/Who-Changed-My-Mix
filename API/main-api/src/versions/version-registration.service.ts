import { InjectQueue } from '@nestjs/bull';
import { Inject, Injectable } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import type { Queue } from 'bull';
import { In, IsNull, Not, Repository } from 'typeorm';
import { BLOCKCHAIN_CONFIG } from '../blockchain/blockchain.config';
import type { BlockchainConfig } from '../blockchain/blockchain.config';
import { BlockchainService } from '../blockchain/blockchain.service';
import { RegistrationStatus } from '../blockchain/chain-entry.entity';
import { RegistrationBatcher } from '../blockchain/registration-batcher';
import { Version } from './version.entity';
import { matchesChain, pickBatch } from './version-rules';
import { messageOf } from './versions.service';

export const VERSION_QUEUE = 'version-registration';

/** Moves signed versions to the chain, parents before their children. */
@Injectable()
export class VersionRegistrationService extends RegistrationBatcher<Version> {
  protected readonly noun = 'Version';

  constructor(
    @InjectRepository(Version) versions: Repository<Version>,
    blockchain: BlockchainService,
    @Inject(BLOCKCHAIN_CONFIG) config: BlockchainConfig,
    @InjectQueue(VERSION_QUEUE) queue: Queue,
  ) {
    super(versions, blockchain, config, queue);
  }

  protected async nextBatch(): Promise<Version[]> {
    const waiting = await this.entries.find({
      where: {
        status: RegistrationStatus.Pending,
        signature: Not(IsNull()),
      },
      order: { createdAt: 'ASC' },
      take: this.config.batchSize,
    });
    const parentHashes = [...new Set(waiting.flatMap((v) => v.parentHashes))];
    const sent =
      parentHashes.length === 0
        ? []
        : await this.entries.find({
            where: {
              fileHash: In(parentHashes),
              status: In([
                RegistrationStatus.Submitted,
                RegistrationStatus.Confirmed,
              ]),
            },
          });
    return pickBatch(
      waiting,
      new Set(sent.map((v) => v.fileHash)),
      this.config.batchSize,
    );
  }

  protected submit(batch: Version[]): Promise<string> {
    return this.blockchain.submitVersions(
      batch.map((v) => ({ ...messageOf(v), signature: v.signature! })),
    );
  }

  protected async readRecord(
    version: Version,
  ): Promise<Partial<Version> | null> {
    const record = await this.blockchain.getVersion(version.fileHash);
    return record && matchesChain(version, record)
      ? { registeredAt: record.registeredAt }
      : null;
  }
}

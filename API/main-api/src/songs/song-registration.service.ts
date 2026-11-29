import {
  Inject,
  Injectable,
  Logger,
  OnApplicationBootstrap,
} from '@nestjs/common';
import { InjectQueue } from '@nestjs/bull';
import { InjectRepository } from '@nestjs/typeorm';
import type { Queue } from 'bull';
import { In, Repository } from 'typeorm';
import { BLOCKCHAIN_CONFIG } from '../blockchain/blockchain.config';
import type { BlockchainConfig } from '../blockchain/blockchain.config';
import {
  BlockchainService,
  MinedTransaction,
} from '../blockchain/blockchain.service';
import { nextSubmissionStep, retryOrFail } from './registration-rules';
import { Song, SongStatus } from './song.entity';

export const REGISTRATION_QUEUE = 'blockchain-registration';
export const TICK_JOB = 'tick';

/**
 * Moves songs to the chain in batches. A chain write takes blocks to settle,
 * so nothing here waits: each tick checks the transactions already in flight,
 * then sends at most one new batch.
 */
@Injectable()
export class SongRegistrationService implements OnApplicationBootstrap {
  private readonly logger = new Logger(SongRegistrationService.name);

  constructor(
    @InjectRepository(Song) private readonly songs: Repository<Song>,
    private readonly blockchain: BlockchainService,
    @Inject(BLOCKCHAIN_CONFIG) private readonly config: BlockchainConfig,
    @InjectQueue(REGISTRATION_QUEUE) private readonly queue: Queue,
  ) {}

  /** Schedules the tick. Old schedules are removed so a changed interval takes effect. */
  async onApplicationBootstrap() {
    for (const job of await this.queue.getRepeatableJobs()) {
      await this.queue.removeRepeatableByKey(job.key);
    }
    await this.queue.add(
      TICK_JOB,
      {},
      {
        repeat: { every: this.config.batchIntervalMs },
        removeOnComplete: true,
        removeOnFail: true,
      },
    );
  }

  async tick(now = new Date()): Promise<void> {
    await this.checkSubmitted(now);
    await this.submitPending(now);
  }

  private async checkSubmitted(now: Date) {
    const submitted = await this.songs.find({
      where: { status: SongStatus.Submitted },
    });
    if (submitted.length === 0) {
      return;
    }

    const currentBlock = await this.blockchain.getBlockNumber();
    const minedByTx = new Map<string, MinedTransaction | null>();
    for (const song of submitted) {
      const txHash = song.txHash!;
      let mined = minedByTx.get(txHash);
      if (mined === undefined) {
        mined = await this.blockchain.getMinedTransaction(txHash);
        minedByTx.set(txHash, mined);
      }

      const step = nextSubmissionStep({
        mined,
        currentBlock,
        requiredConfirmations: this.config.confirmations,
        submittedAt: song.submittedAt!,
        now,
        submitTimeoutMs: this.config.submitTimeoutMs,
        attempts: song.attempts,
        maxAttempts: this.config.maxAttempts,
      });

      if (step === 'WAIT') {
        // Remember the mining block early, so clients can show "n of N" confirmations.
        if (mined?.succeeded && song.blockNumber !== mined.blockNumber) {
          await this.songs.update(song.id, { blockNumber: mined.blockNumber });
        }
        continue;
      }
      if (step === 'CONFIRM') {
        // nextSubmissionStep only confirms mined transactions.
        await this.confirm(song, mined!.blockNumber);
        continue;
      }
      const reason = mined
        ? `Transaction ${txHash} reverted.`
        : `Transaction ${txHash} not mined within ${this.config.submitTimeoutMs} ms.`;
      await this.recordFailedAttempt(song, step, reason);
    }
  }

  private async confirm(song: Song, blockNumber: number) {
    const record = await this.blockchain.getRecord(song.fileHash);
    if (!record) {
      await this.recordFailedAttempt(
        song,
        retryOrFail(song.attempts, this.config.maxAttempts),
        `Transaction ${song.txHash} was mined but the hash is not on the chain.`,
      );
      return;
    }
    await this.songs.update(song.id, {
      status: SongStatus.Confirmed,
      blockNumber,
      registeredAt: record.registeredAt,
      registrant: record.registrant,
      lastError: null,
    });
    this.logger.log(`Song ${song.id} confirmed in block ${blockNumber}.`);
  }

  private async recordFailedAttempt(
    song: Song,
    step: 'RETRY' | 'FAIL',
    reason: string,
  ) {
    await this.songs.update(song.id, {
      status: step === 'RETRY' ? SongStatus.Pending : SongStatus.Failed,
      txHash: null,
      submittedAt: null,
      blockNumber: null,
      lastError: reason,
    });
    this.logger.warn(
      `Song ${song.id}: ${reason} ${step === 'RETRY' ? 'Will retry.' : 'Giving up.'}`,
    );
  }

  private async submitPending(now: Date) {
    const pending = await this.songs.find({
      where: { status: SongStatus.Pending },
      order: { createdAt: 'ASC' },
      take: this.config.batchSize,
    });
    if (pending.length === 0) {
      return;
    }

    // If sending fails the songs stay PENDING without using an attempt.
    // If the database update below fails after sending, the next batch resends
    // them, and the contract skips hashes that are already registered.
    const txHash = await this.blockchain.submitBatch(
      pending.map((song) => song.fileHash),
    );
    await this.songs.update(
      { id: In(pending.map((song) => song.id)) },
      {
        status: SongStatus.Submitted,
        txHash,
        submittedAt: now,
        attempts: () => 'attempts + 1',
      },
    );
    this.logger.log(`Submitted ${pending.length} song(s) in ${txHash}.`);
  }
}

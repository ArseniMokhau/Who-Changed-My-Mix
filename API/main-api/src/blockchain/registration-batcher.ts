import { Logger, OnApplicationBootstrap } from '@nestjs/common';
import type { Queue } from 'bull';
import { FindOptionsWhere, In, Repository, UpdateResult } from 'typeorm';
import type { QueryDeepPartialEntity } from 'typeorm/query-builder/QueryPartialEntity';
import type { BlockchainConfig } from './blockchain.config';
import type { BlockchainService, MinedTransaction } from './blockchain.service';
import { ChainEntry, RegistrationStatus } from './chain-entry.entity';
import { nextSubmissionStep, retryOrFail } from './registration-rules';

export const TICK_JOB = 'tick';

/**
 * Moves entries to the chain in batches. A chain write takes blocks to settle,
 * so nothing here waits: each tick checks the transactions already in flight,
 * then sends at most one new batch.
 */
export abstract class RegistrationBatcher<
  T extends ChainEntry,
> implements OnApplicationBootstrap {
  private readonly logger = new Logger(this.constructor.name);

  /** How an entry is called in the log. */
  protected abstract readonly noun: string;

  protected constructor(
    protected readonly entries: Repository<T>,
    protected readonly blockchain: BlockchainService,
    protected readonly config: BlockchainConfig,
    private readonly queue: Queue,
  ) {}

  /** The entries for the next transaction, oldest first. */
  protected abstract nextBatch(): Promise<T[]>;

  /** Sends the transaction and returns its hash. Entries already on the chain must be skipped by the contract. */
  protected abstract submit(batch: T[]): Promise<string>;

  /** What the chain says about the entry, or null when it has no matching record. */
  protected abstract readRecord(entry: T): Promise<Partial<T> | null>;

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
    const submitted = await this.entries.find({
      where: { status: RegistrationStatus.Submitted } as FindOptionsWhere<T>,
    });
    if (submitted.length === 0) {
      return;
    }

    const currentBlock = await this.blockchain.getBlockNumber();
    const minedByTx = new Map<string, MinedTransaction | null>();
    for (const entry of submitted) {
      const txHash = entry.txHash!;
      let mined = minedByTx.get(txHash);
      if (mined === undefined) {
        mined = await this.blockchain.getMinedTransaction(txHash);
        minedByTx.set(txHash, mined);
      }

      const step = nextSubmissionStep({
        mined,
        currentBlock,
        requiredConfirmations: this.config.confirmations,
        submittedAt: entry.submittedAt!,
        now,
        submitTimeoutMs: this.config.submitTimeoutMs,
        attempts: entry.attempts,
        maxAttempts: this.config.maxAttempts,
      });

      if (step === 'WAIT') {
        // Remember the mining block early, so clients can show "n of N" confirmations.
        if (mined?.succeeded && entry.blockNumber !== mined.blockNumber) {
          await this.update(entry.id, { blockNumber: mined.blockNumber });
        }
        continue;
      }
      if (step === 'CONFIRM') {
        // nextSubmissionStep only confirms mined transactions.
        await this.confirm(entry, mined!.blockNumber);
        continue;
      }
      const reason = mined
        ? `Transaction ${txHash} reverted.`
        : `Transaction ${txHash} not mined within ${this.config.submitTimeoutMs} ms.`;
      await this.recordFailedAttempt(entry, step, reason);
    }
  }

  private async confirm(entry: T, blockNumber: number) {
    const record = await this.readRecord(entry);
    if (!record) {
      await this.recordFailedAttempt(
        entry,
        retryOrFail(entry.attempts, this.config.maxAttempts),
        `Transaction ${entry.txHash} was mined but the hash is not on the chain.`,
      );
      return;
    }
    await this.update(entry.id, {
      status: RegistrationStatus.Confirmed,
      blockNumber,
      ...record,
      lastError: null,
    });
    this.logger.log(
      `${this.noun} ${entry.id} confirmed in block ${blockNumber}.`,
    );
  }

  private async recordFailedAttempt(
    entry: T,
    step: 'RETRY' | 'FAIL',
    reason: string,
  ) {
    await this.update(entry.id, {
      status:
        step === 'RETRY'
          ? RegistrationStatus.Pending
          : RegistrationStatus.Failed,
      txHash: null,
      submittedAt: null,
      blockNumber: null,
      lastError: reason,
    });
    this.logger.warn(
      `${this.noun} ${entry.id}: ${reason} ${step === 'RETRY' ? 'Will retry.' : 'Giving up.'}`,
    );
  }

  private async submitPending(now: Date) {
    const batch = await this.nextBatch();
    if (batch.length === 0) {
      return;
    }

    // If sending fails the entries stay PENDING without using an attempt.
    // If the database update below fails after sending, the next batch resends
    // them, and the contract skips hashes that are already registered.
    const txHash = await this.submit(batch);
    await this.update(
      { id: In(batch.map((entry) => entry.id)) } as FindOptionsWhere<T>,
      {
        status: RegistrationStatus.Submitted,
        txHash,
        submittedAt: now,
        attempts: () => 'attempts + 1',
      },
    );
    this.logger.log(
      `Submitted ${batch.length} ${this.noun.toLowerCase()}(s) in ${txHash}.`,
    );
  }

  /** TypeORM cannot check a partial update of a generic entity, so the common columns are checked here. */
  private update(
    which: string | FindOptionsWhere<T>,
    changes: QueryDeepPartialEntity<ChainEntry>,
  ): Promise<UpdateResult> {
    return this.entries.update(which, changes as QueryDeepPartialEntity<T>);
  }
}

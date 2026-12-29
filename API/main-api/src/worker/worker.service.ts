import { InjectQueue } from '@nestjs/bull';
import { Injectable, Logger } from '@nestjs/common';
import type { Queue } from 'bull';
import { AUDIO_QUEUE } from '../audio/audio.service';
import { COMPARISON_QUEUE } from '../comparisons/comparisons.service';
import { parseSignOfLife, toWorkerStatus } from './worker-rules';
import type { WorkerStatus } from './worker-rules';

/** Must match KEY in AI/ai-worker/heartbeat.py. */
const KEY = 'wcmm:worker';
const TIMEOUT_MS = 2000;

@Injectable()
export class WorkerService {
  private readonly logger = new Logger(WorkerService.name);

  constructor(
    @InjectQueue(AUDIO_QUEUE) private readonly analyses: Queue,
    @InjectQueue(COMPARISON_QUEUE) private readonly comparisons: Queue,
  ) {}

  async getStatus(): Promise<WorkerStatus> {
    let timer: NodeJS.Timeout | undefined;
    // Without a limit, Redis commands wait until Redis is back.
    const timeout = new Promise<never>((_, reject) => {
      timer = setTimeout(
        () => reject(new Error('Redis did not answer in time.')),
        TIMEOUT_MS,
      );
    });
    try {
      return await Promise.race([this.ask(), timeout]);
    } catch (error) {
      this.logger.warn(`Worker check failed: ${(error as Error).message}`);
      return {
        alive: false,
        lastSeenAt: null,
        modelVersion: null,
        jobsWaiting: null,
        error: 'The queue cannot be reached.',
      };
    } finally {
      clearTimeout(timer);
    }
  }

  private async ask(): Promise<WorkerStatus> {
    const [message, analyses, comparisons] = await Promise.all([
      this.analyses.client.get(KEY),
      this.analyses.getWaitingCount(),
      this.comparisons.getWaitingCount(),
    ]);
    return toWorkerStatus(
      parseSignOfLife(message),
      analyses + comparisons,
      new Date(),
    );
  }
}

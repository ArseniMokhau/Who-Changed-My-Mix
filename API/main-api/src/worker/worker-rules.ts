/** The worker writes every 5 s (EVERY_SEC in AI/ai-worker/heartbeat.py). Two may be late or lost. */
export const SILENT_AFTER_MS = 15_000;

/** What the worker writes about itself. */
export interface SignOfLife {
  seenAt: Date;
  modelVersion: string | null;
}

export interface WorkerStatus {
  alive: boolean;
  /** Null when the worker never ran with this queue, or when the queue cannot be reached. */
  lastSeenAt: string | null;
  modelVersion: string | null;
  /** Jobs that nobody has started yet. */
  jobsWaiting: number | null;
  error: string | null;
}

/** Null when there is no message, or none that can be read. */
export function parseSignOfLife(message: string | null): SignOfLife | null {
  if (message === null) return null;
  try {
    const { seenAt, modelVersion } = JSON.parse(message) as {
      seenAt: string;
      modelVersion: string | null;
    };
    const time = new Date(seenAt);
    return Number.isNaN(time.getTime()) ? null : { seenAt: time, modelVersion };
  } catch {
    return null;
  }
}

export function toWorkerStatus(
  sign: SignOfLife | null,
  jobsWaiting: number,
  now: Date,
): WorkerStatus {
  return {
    alive:
      sign !== null && now.getTime() - sign.seenAt.getTime() < SILENT_AFTER_MS,
    lastSeenAt: sign?.seenAt.toISOString() ?? null,
    modelVersion: sign?.modelVersion ?? null,
    jobsWaiting,
    error: null,
  };
}

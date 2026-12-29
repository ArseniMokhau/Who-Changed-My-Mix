import type { WorkerStatus } from '@/api/types';

export interface PillView {
  tone: string;
  text: string;
  /** Details for the tooltip. */
  title?: string;
}

/** The AI worker in the header. Without it, checks and comparisons wait. */
export function workerPill({ alive, lastSeenAt, modelVersion, jobsWaiting, error }: WorkerStatus): PillView {
  const waiting = jobsWaiting ? ` · ${jobsWaiting} waiting` : '';
  if (error) return { tone: 'bg-error-bg text-error-fg', text: 'AI worker unknown', title: error };
  if (!alive) {
    return {
      tone: 'bg-error-bg text-error-fg',
      text: `AI worker offline${waiting}`,
      title: lastSeenAt ? `Last seen ${new Date(lastSeenAt).toLocaleString('en-GB')}` : 'It has not run yet.',
    };
  }
  return modelVersion
    ? { tone: 'bg-online-bg text-online-fg', text: `AI worker online${waiting}`, title: `Model ${modelVersion}` }
    : { tone: 'bg-error-bg text-error-fg', text: 'AI worker has no model', title: 'The trained weights are missing.' };
}

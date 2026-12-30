import type { Queue } from 'bull';
import { WorkerService } from './worker.service';

function queue(waiting: Promise<number>, message: string | null = null) {
  return {
    client: { get: () => Promise.resolve(message) },
    getWaitingCount: () => waiting,
  } as unknown as Queue;
}

describe('WorkerService', () => {
  it('adds up the jobs of both queues', async () => {
    const now = JSON.stringify({ seenAt: new Date(), modelVersion: 'v3' });
    const service = new WorkerService(
      queue(Promise.resolve(2), now),
      queue(Promise.resolve(1)),
    );

    expect(await service.getStatus()).toMatchObject({
      alive: true,
      modelVersion: 'v3',
      jobsWaiting: 3,
    });
  });

  it('still answers when Redis fails or never answers', async () => {
    jest.useFakeTimers();
    const broken = queue(Promise.reject(new Error('offline')));
    const silent = queue(new Promise(() => undefined));

    for (const analyses of [broken, silent]) {
      const answer = new WorkerService(
        analyses,
        queue(Promise.resolve(0)),
      ).getStatus();
      await jest.advanceTimersByTimeAsync(2000);
      expect(await answer).toMatchObject({
        alive: false,
        jobsWaiting: null,
        error: 'The queue cannot be reached.',
      });
    }
    jest.useRealTimers();
  });
});

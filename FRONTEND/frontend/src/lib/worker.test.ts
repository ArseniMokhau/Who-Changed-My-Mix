import { describe, expect, it } from 'vitest';
import type { WorkerStatus } from '@/api/types';
import { workerPill } from './worker';

const online: WorkerStatus = {
  alive: true,
  lastSeenAt: '2026-12-29T10:00:00.000Z',
  modelVersion: 'mixauditor-v3.pt@2026-12-01',
  jobsWaiting: 0,
  error: null,
};

describe('workerPill', () => {
  it('shows the state, and waiting jobs only when there are some', () => {
    expect(workerPill(online)).toMatchObject({ text: 'AI worker online', title: 'Model mixauditor-v3.pt@2026-12-01' });
    expect(workerPill({ ...online, jobsWaiting: 2 }).text).toBe('AI worker online · 2 waiting');
  });

  it('says when a stopped worker was last seen', () => {
    const offline = workerPill({ ...online, alive: false, jobsWaiting: 1 });

    expect(offline.text).toBe('AI worker offline · 1 waiting');
    expect(offline.title).toContain('29/12/2026');
    expect(workerPill({ ...online, alive: false, lastSeenAt: null }).title).toBe('It has not run yet.');
  });

  it('tells a missing model and an unreachable queue apart', () => {
    expect(workerPill({ ...online, modelVersion: null }).text).toBe('AI worker has no model');
    expect(workerPill({ ...online, alive: false, error: 'The queue cannot be reached.' }).text).toBe('AI worker unknown');
  });
});

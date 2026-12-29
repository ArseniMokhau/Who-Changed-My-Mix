import {
  parseSignOfLife,
  SILENT_AFTER_MS,
  toWorkerStatus,
} from './worker-rules';

const seenAt = new Date('2026-12-29T10:00:00.000Z');
const sign = { seenAt, modelVersion: 'mixauditor-v3.pt@2026-12-01' };
const after = (ms: number) => new Date(seenAt.getTime() + ms);

describe('toWorkerStatus', () => {
  it('is alive as long as the last sign of life is recent', () => {
    expect(toWorkerStatus(sign, 2, after(SILENT_AFTER_MS - 1))).toEqual({
      alive: true,
      lastSeenAt: '2026-12-29T10:00:00.000Z',
      modelVersion: 'mixauditor-v3.pt@2026-12-01',
      jobsWaiting: 2,
      error: null,
    });
  });

  it('is not alive after that, but still says when it was last seen', () => {
    expect(toWorkerStatus(sign, 0, after(SILENT_AFTER_MS))).toMatchObject({
      alive: false,
      lastSeenAt: '2026-12-29T10:00:00.000Z',
    });
  });

  it('is not alive when it never ran', () => {
    expect(toWorkerStatus(null, 3, seenAt)).toEqual({
      alive: false,
      lastSeenAt: null,
      modelVersion: null,
      jobsWaiting: 3,
      error: null,
    });
  });
});

describe('parseSignOfLife', () => {
  it('reads what the worker writes', () => {
    const message =
      '{"seenAt": "2026-12-29T10:00:00.000+00:00", "modelVersion": null}';

    expect(parseSignOfLife(message)).toEqual({ seenAt, modelVersion: null });
  });

  it('ignores a missing or broken message', () => {
    for (const message of [null, 'x', '{}', '{"seenAt": "yesterday"}']) {
      expect(parseSignOfLife(message)).toBeNull();
    }
  });
});

import { BadRequestException } from '@nestjs/common';
import { parseCheckedText, parseWorkerResult } from './comparison-result';
import {
  canReuse,
  currentTextStatus,
  LOST_AFTER_MS,
  pairProblem,
  parseNewComparison,
} from './comparison-rules';
import { loadLanguageModelConfig } from './language-model.config';

const A = 'aaaaaaaa-0000-4000-8000-000000000001';
const B = 'bbbbbbbb-0000-4000-8000-000000000002';

function problemsOf(work: () => unknown): string[] {
  try {
    work();
  } catch (error) {
    const body = (error as BadRequestException).getResponse();
    return (body as { message: string[] }).message;
  }
  return [];
}

describe('parseNewComparison', () => {
  it('takes two versions, or a version and a file', () => {
    expect(parseNewComparison({ originalId: A, suspectId: B }, false)).toEqual({
      originalId: A,
      suspectId: B,
    });
    expect(parseNewComparison({ originalId: A }, true).suspectId).toBeNull();
  });

  it('lists every problem', () => {
    expect(problemsOf(() => parseNewComparison(null, false))).toHaveLength(2);
    expect(
      problemsOf(() => parseNewComparison({ originalId: A }, false)),
    ).toEqual(['Send either suspectId or an audio file in "file".']);
    expect(
      problemsOf(() =>
        parseNewComparison({ originalId: A, suspectId: B }, true),
      ),
    ).toHaveLength(1);
    expect(
      problemsOf(() =>
        parseNewComparison({ originalId: A, suspectId: 'x' }, false),
      ),
    ).toEqual(['suspectId must be the UUID of a version.']);
  });
});

describe('pairProblem', () => {
  const original = { trackId: 't1', audioHash: '0x1' };

  it('refuses other tracks and the same sound', () => {
    expect(pairProblem(original, { trackId: 't2', audioHash: '0x2' })).toMatch(
      'different tracks',
    );
    expect(pairProblem(original, { audioHash: '0x1' })).toMatch('same sound');
    expect(
      pairProblem(original, { trackId: 't1', audioHash: '0x2' }),
    ).toBeNull();
    expect(pairProblem(original, { audioHash: '0x2' })).toBeNull();
  });
});

describe('waiting for the worker', () => {
  const now = new Date('2026-12-24T12:00:00Z');
  const soon = new Date(now.getTime() - 60_000);
  const long = new Date(now.getTime() - LOST_AFTER_MS);

  it('starts again only after a failure or a lost job', () => {
    expect(canReuse({ status: 'COMPLETED', createdAt: long }, now)).toBe(true);
    expect(canReuse({ status: 'PENDING', createdAt: soon }, now)).toBe(true);
    expect(canReuse({ status: 'PENDING', createdAt: long }, now)).toBe(false);
    expect(canReuse({ status: 'FAILED', createdAt: soon }, now)).toBe(false);
  });

  it('does not wait forever for the language model', () => {
    expect(
      currentTextStatus({ textStatus: 'WRITING', updatedAt: soon }, now),
    ).toBe('WRITING');
    expect(
      currentTextStatus({ textStatus: 'WRITING', updatedAt: long }, now),
    ).toBe('FIXED');
    expect(
      currentTextStatus({ textStatus: 'CHECKED', updatedAt: long }, now),
    ).toBe('CHECKED');
  });
});

describe('parseWorkerResult', () => {
  const change = {
    type: 'gain',
    scope: 'master',
    confidence: 0.9,
    stem: null,
    amount: 3,
    detail: null,
    measured: false,
  };
  const report = {
    schema: 'wcmm-report-1',
    changes: [change],
    scopes: { master: 0.9 },
    changed: 0.99,
    unnamed_change: false,
    regions: {},
    metrics: {},
  };
  const text = { text: 'Louder.', sentences: [] };
  const body = { status: 'completed', report, text, question: null };

  it('accepts a report and a failure', () => {
    expect(parseWorkerResult(body)).toEqual(body);
    expect(parseWorkerResult({ status: 'failed' })).toMatchObject({
      status: 'failed',
      error: 'The worker reported a failure without a reason.',
    });
  });

  it('lists every problem', () => {
    const wrong = {
      ...body,
      report: {
        ...report,
        changes: [
          { ...change, confidence: 2, scope: 'magic', measured: undefined },
        ],
        metrics: 1,
        changed: undefined,
      },
      text: {},
      question: {},
    };

    expect(problemsOf(() => parseWorkerResult(wrong))).toHaveLength(8);
    expect(problemsOf(() => parseWorkerResult([]))).toHaveLength(1);
  });

  it('checks the text that comes later', () => {
    expect(parseCheckedText({ text })).toEqual(text);
    expect(problemsOf(() => parseCheckedText({}))).toHaveLength(1);
  });
});

describe('loadLanguageModelConfig', () => {
  it('uses Ollama on this computer unless told otherwise', () => {
    expect(loadLanguageModelConfig({})).toEqual({
      enabled: true,
      url: 'http://127.0.0.1:11434',
      model: 'qwen3.5:4b',
      timeoutMs: 180_000,
    });
    expect(loadLanguageModelConfig({ LLM_ENABLED: 'false' }).enabled).toBe(
      false,
    );
  });

  it('refuses values it does not understand', () => {
    expect(() => loadLanguageModelConfig({ LLM_ENABLED: 'yes' })).toThrow(
      'LLM_ENABLED',
    );
    expect(() => loadLanguageModelConfig({ LLM_TIMEOUT_SEC: '0' })).toThrow(
      'LLM_TIMEOUT_SEC',
    );
  });
});

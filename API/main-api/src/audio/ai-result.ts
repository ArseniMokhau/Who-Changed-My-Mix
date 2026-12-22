import { BadRequestException } from '@nestjs/common';

export const AI_LABELS = [
  'original',
  'time_stretch',
  'pitch_shift',
  'resample',
  'reverb',
] as const;
export type AiLabel = (typeof AI_LABELS)[number];

/** Must match MAX_SEGMENTS in AI/ai-worker/ai_engine.py. */
export const MAX_SEGMENTS = 20;

/** One analysed 3-second fragment and the model's probability for each class it knows. */
export interface AiSegment {
  index: number;
  startSec: number;
  endSec: number;
  /** Model v1 only knows time_stretch and pitch_shift. */
  probs: { original: number } & Partial<Record<AiLabel, number>>;
}

/** Body the AI worker posts to /audio/webhook/ai-result. */
export interface AiResultBody {
  metadataId: string;
  /** Missing in payloads from workers older than the failure reporting. */
  status?: 'completed' | 'failed';
  score?: number;
  isManipulated?: boolean;
  error?: string;
  label?: AiLabel;
  segments?: AiSegment[];
  modelVersion?: string;
}

export interface AiResultUpdate {
  status: 'completed' | 'failed';
  manipulationScore: number | null;
  isManipulated: boolean | null;
  aiError: string | null;
  label: AiLabel | null;
  segments: AiSegment[] | null;
  modelVersion: string | null;
}

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

type Fields = Record<string, unknown>;

const isObject = (value: unknown): value is Fields =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

const isProbability = (value: unknown): value is number =>
  typeof value === 'number' &&
  Number.isFinite(value) &&
  value >= 0 &&
  value <= 1;

const isSeconds = (value: unknown): value is number =>
  typeof value === 'number' && Number.isFinite(value) && value >= 0;

function segmentProblems(segment: unknown, at: string): string[] {
  if (!isObject(segment)) return [`${at} must be an object.`];
  const problems: string[] = [];
  if (!Number.isInteger(segment.index) || (segment.index as number) < 0) {
    problems.push(`${at}.index must be a whole number from 0.`);
  }
  if (!isSeconds(segment.startSec)) {
    problems.push(`${at}.startSec must be a number of seconds from 0.`);
  }
  if (!isSeconds(segment.endSec)) {
    problems.push(`${at}.endSec must be a number of seconds from 0.`);
  }
  if (!isObject(segment.probs)) {
    problems.push(`${at}.probs must be an object.`);
  } else {
    for (const label of new Set(['original', ...Object.keys(segment.probs)])) {
      if (!AI_LABELS.includes(label as AiLabel)) {
        problems.push(`${at}.probs.${label} is not a known class.`);
      } else if (!isProbability(segment.probs[label])) {
        problems.push(`${at}.probs.${label} must be a number from 0 to 1.`);
      }
    }
  }
  return problems;
}

/** Validates the webhook body. Throws 400 with every problem found. */
export function parseAiResultBody(body: unknown): AiResultBody {
  if (!isObject(body)) {
    throw new BadRequestException(['The body must be a JSON object.']);
  }
  const problems: string[] = [];
  if (typeof body.metadataId !== 'string' || !UUID.test(body.metadataId)) {
    problems.push('metadataId must be a UUID.');
  }
  if (
    body.status !== undefined &&
    body.status !== 'completed' &&
    body.status !== 'failed'
  ) {
    problems.push("status must be 'completed' or 'failed'.");
  }

  if (body.status === 'failed') {
    if (body.error !== undefined && typeof body.error !== 'string') {
      problems.push('error must be a string.');
    }
  } else {
    if (!isProbability(body.score)) {
      problems.push('score must be a number from 0 to 1.');
    }
    if (typeof body.isManipulated !== 'boolean') {
      problems.push('isManipulated must be true or false.');
    }
    if (
      body.label !== undefined &&
      !AI_LABELS.includes(body.label as AiLabel)
    ) {
      problems.push(`label must be one of ${AI_LABELS.join(', ')}.`);
    }
    if (
      body.modelVersion !== undefined &&
      (typeof body.modelVersion !== 'string' || body.modelVersion.length > 200)
    ) {
      problems.push('modelVersion must be a string of at most 200 characters.');
    }
    if (body.segments !== undefined) {
      if (!Array.isArray(body.segments)) {
        problems.push('segments must be a list.');
      } else if (body.segments.length > MAX_SEGMENTS) {
        problems.push(`segments must have at most ${MAX_SEGMENTS} entries.`);
      } else {
        body.segments.forEach((segment, i) =>
          problems.push(...segmentProblems(segment, `segments[${i}]`)),
        );
      }
    }
  }

  if (problems.length > 0) {
    throw new BadRequestException(problems);
  }
  return body as unknown as AiResultBody;
}

export function toAiResultUpdate(body: AiResultBody): AiResultUpdate {
  if (body.status === 'failed') {
    return {
      status: 'failed',
      manipulationScore: null,
      isManipulated: null,
      aiError:
        body.error || 'The AI worker reported a failure without a reason.',
      label: null,
      segments: null,
      modelVersion: null,
    };
  }
  return {
    status: 'completed',
    manipulationScore: body.score ?? null,
    isManipulated: body.isManipulated ?? null,
    aiError: null,
    label: body.label ?? null,
    segments: body.segments ?? null,
    modelVersion: body.modelVersion ?? null,
  };
}

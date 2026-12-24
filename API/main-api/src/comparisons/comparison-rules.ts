import { BadRequestException } from '@nestjs/common';
import type { Version } from '../versions/version.entity';
import type { Comparison, TextStatus } from './comparison.entity';

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** A long song takes about a minute without a graphics card. After this time the worker has lost the job. */
export const LOST_AFTER_MS = 15 * 60 * 1000;

export interface NewComparison {
  originalId: string;
  /** Null when a file was uploaded instead. */
  suspectId: string | null;
}

/** Validates the request. Throws 400 with every problem found. */
export function parseNewComparison(
  body: unknown,
  hasFile: boolean,
): NewComparison {
  const fields = (typeof body === 'object' && body !== null ? body : {}) as {
    originalId?: unknown;
    suspectId?: unknown;
  };
  const problems: string[] = [];
  if (typeof fields.originalId !== 'string' || !UUID.test(fields.originalId)) {
    problems.push('originalId must be the UUID of a version.');
  }
  const hasSuspect = fields.suspectId !== undefined && fields.suspectId !== '';
  if (hasSuspect === hasFile) {
    problems.push('Send either suspectId or an audio file in "file".');
  } else if (
    hasSuspect &&
    (typeof fields.suspectId !== 'string' || !UUID.test(fields.suspectId))
  ) {
    problems.push('suspectId must be the UUID of a version.');
  }
  if (problems.length > 0) {
    throw new BadRequestException(problems);
  }
  return {
    originalId: fields.originalId as string,
    suspectId: hasSuspect ? (fields.suspectId as string) : null,
  };
}

/** Why the two cannot be compared. `suspect` is only the sound when a file was uploaded. */
export function pairProblem(
  original: Pick<Version, 'trackId' | 'audioHash'>,
  suspect: { trackId?: string; audioHash: string },
): string | null {
  if (suspect.trackId !== undefined && suspect.trackId !== original.trackId) {
    return 'The two versions belong to different tracks.';
  }
  return suspect.audioHash === original.audioHash
    ? 'Both files have exactly the same sound, so there is nothing to compare.'
    : null;
}

/** A finished comparison never changes, and a running one is worth waiting for. */
export function canReuse(
  comparison: Pick<Comparison, 'status' | 'createdAt'>,
  now: Date,
): boolean {
  if (comparison.status === 'PENDING') {
    return now.getTime() - comparison.createdAt.getTime() < LOST_AFTER_MS;
  }
  return comparison.status === 'COMPLETED';
}

/** WRITING ends by itself: if the API was restarted meanwhile, nobody waits for the answer any more. */
export function currentTextStatus(
  comparison: Pick<Comparison, 'textStatus' | 'updatedAt'>,
  now: Date,
): TextStatus {
  const lost = now.getTime() - comparison.updatedAt.getTime() >= LOST_AFTER_MS;
  return comparison.textStatus === 'WRITING' && lost
    ? 'FIXED'
    : comparison.textStatus;
}

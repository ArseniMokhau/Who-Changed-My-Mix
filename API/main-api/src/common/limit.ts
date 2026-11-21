import { BadRequestException } from '@nestjs/common';

/** Parses a `?limit=` query value: a whole number from 1 to `max`, or `fallback` when absent. */
export function parseLimit(
  raw: string | undefined,
  fallback: number,
  max: number,
): number {
  if (raw === undefined || raw === '') {
    return fallback;
  }
  const value = Number(raw);
  if (!Number.isInteger(value) || value < 1 || value > max) {
    throw new BadRequestException(
      `limit must be a whole number from 1 to ${max}.`,
    );
  }
  return value;
}

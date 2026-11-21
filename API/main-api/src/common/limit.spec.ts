import { BadRequestException } from '@nestjs/common';
import { parseLimit } from './limit';

describe('parseLimit', () => {
  it('uses the default when no limit is given', () => {
    expect(parseLimit(undefined, 50, 200)).toBe(50);
    expect(parseLimit('', 50, 200)).toBe(50);
  });

  it('accepts a whole number within range', () => {
    expect(parseLimit('1', 50, 200)).toBe(1);
    expect(parseLimit('200', 50, 200)).toBe(200);
  });

  it('rejects numbers out of range and non-numbers', () => {
    for (const raw of ['0', '201', '-3', '2.5', 'ten']) {
      expect(() => parseLimit(raw, 50, 200)).toThrow(BadRequestException);
    }
  });
});

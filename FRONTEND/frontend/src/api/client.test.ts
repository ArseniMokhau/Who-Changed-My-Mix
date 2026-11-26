import { describe, expect, it } from 'vitest';
import { errorMessage } from './client';

describe('errorMessage', () => {
  it('reads a NestJS error message', () => {
    expect(errorMessage({ statusCode: 400, message: 'A "title" is required.' })).toBe('A "title" is required.');
  });

  it('joins a list of validation messages', () => {
    expect(errorMessage({ message: ['title is required.', 'file is required.'] })).toBe(
      'title is required. file is required.',
    );
  });

  it('returns null for bodies without a usable message', () => {
    expect(errorMessage(null)).toBeNull();
    expect(errorMessage('Bad Gateway')).toBeNull();
    expect(errorMessage({ message: 42 })).toBeNull();
  });
});

import {
  confirmationsOf,
  nextSubmissionStep,
  resolveBlockchainMatch,
  retryOrFail,
} from './registration-rules';
import { RegistrationStatus } from './chain-entry.entity';

describe('confirmationsOf', () => {
  it('counts the mining block as the first confirmation', () => {
    expect(confirmationsOf(10, 10)).toBe(1);
    expect(confirmationsOf(10, 12)).toBe(3);
  });

  it('is 0 when the node reports an older head than the mining block', () => {
    expect(confirmationsOf(10, 9)).toBe(0);
  });
});

describe('retryOrFail', () => {
  it('retries while attempts are left', () => {
    expect(retryOrFail(1, 3)).toBe('RETRY');
    expect(retryOrFail(2, 3)).toBe('RETRY');
  });

  it('fails once the last attempt is used', () => {
    expect(retryOrFail(3, 3)).toBe('FAIL');
  });
});

describe('nextSubmissionStep', () => {
  const submittedAt = new Date('2026-11-20T12:00:00Z');
  const base = {
    currentBlock: 20,
    requiredConfirmations: 2,
    submittedAt,
    now: new Date('2026-11-20T12:00:30Z'),
    submitTimeoutMs: 120_000,
    attempts: 1,
    maxAttempts: 3,
  };

  it('waits while the transaction is not mined and not timed out', () => {
    expect(nextSubmissionStep({ ...base, mined: null })).toBe('WAIT');
  });

  it('retries a transaction that was not mined within the timeout', () => {
    const now = new Date('2026-11-20T12:02:00Z');
    expect(nextSubmissionStep({ ...base, mined: null, now })).toBe('RETRY');
  });

  it('fails a timed out transaction when no attempts are left', () => {
    const now = new Date('2026-11-20T12:02:00Z');
    expect(nextSubmissionStep({ ...base, mined: null, now, attempts: 3 })).toBe(
      'FAIL',
    );
  });

  it('waits for enough confirmations', () => {
    const mined = { blockNumber: 20, succeeded: true };
    expect(nextSubmissionStep({ ...base, mined })).toBe('WAIT');
  });

  it('confirms once enough blocks are on top', () => {
    const mined = { blockNumber: 19, succeeded: true };
    expect(nextSubmissionStep({ ...base, mined })).toBe('CONFIRM');
  });

  it('retries a reverted transaction', () => {
    const mined = { blockNumber: 15, succeeded: false };
    expect(nextSubmissionStep({ ...base, mined })).toBe('RETRY');
  });
});

describe('resolveBlockchainMatch', () => {
  it('is NOT_REGISTERED when no song has the hash', () => {
    expect(resolveBlockchainMatch(null)).toBe('NOT_REGISTERED');
  });

  it('is PENDING while the registration is on its way to the chain', () => {
    expect(resolveBlockchainMatch(RegistrationStatus.Pending)).toBe('PENDING');
    expect(resolveBlockchainMatch(RegistrationStatus.Submitted)).toBe(
      'PENDING',
    );
  });

  it('is NOT_REGISTERED when the registration failed', () => {
    expect(resolveBlockchainMatch(RegistrationStatus.Failed)).toBe(
      'NOT_REGISTERED',
    );
  });

  it('is REGISTERED when the chain confirms a confirmed song', () => {
    expect(
      resolveBlockchainMatch(RegistrationStatus.Confirmed, 'registered'),
    ).toBe('REGISTERED');
  });

  it('is CHAIN_MISMATCH when the chain does not know a confirmed song', () => {
    expect(
      resolveBlockchainMatch(RegistrationStatus.Confirmed, 'not-registered'),
    ).toBe('CHAIN_MISMATCH');
  });

  it('is CHAIN_UNAVAILABLE when the chain cannot be asked', () => {
    expect(
      resolveBlockchainMatch(RegistrationStatus.Confirmed, 'unavailable'),
    ).toBe('CHAIN_UNAVAILABLE');
    expect(resolveBlockchainMatch(RegistrationStatus.Confirmed)).toBe(
      'CHAIN_UNAVAILABLE',
    );
  });
});

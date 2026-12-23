import { RegistrationStatus } from './chain-entry.entity';

export type SubmissionStep = 'WAIT' | 'CONFIRM' | 'RETRY' | 'FAIL';

export type BlockchainMatch =
  | 'REGISTERED'
  | 'PENDING'
  | 'NOT_REGISTERED'
  | 'CHAIN_MISMATCH'
  | 'CHAIN_UNAVAILABLE';

export type ChainCheck = 'registered' | 'not-registered' | 'unavailable';

/** The block that mined a transaction counts as its first confirmation. */
export function confirmationsOf(minedBlock: number, currentBlock: number) {
  return currentBlock < minedBlock ? 0 : currentBlock - minedBlock + 1;
}

/** `attempts` counts submissions so far, including the one that just failed. */
export function retryOrFail(
  attempts: number,
  maxAttempts: number,
): 'RETRY' | 'FAIL' {
  return attempts < maxAttempts ? 'RETRY' : 'FAIL';
}

/** Decides what to do with a submitted entry on each tick. */
export function nextSubmissionStep(input: {
  mined: { blockNumber: number; succeeded: boolean } | null;
  currentBlock: number;
  requiredConfirmations: number;
  submittedAt: Date;
  now: Date;
  submitTimeoutMs: number;
  attempts: number;
  maxAttempts: number;
}): SubmissionStep {
  const { mined } = input;
  if (mined === null) {
    const waitedMs = input.now.getTime() - input.submittedAt.getTime();
    return waitedMs < input.submitTimeoutMs
      ? 'WAIT'
      : retryOrFail(input.attempts, input.maxAttempts);
  }
  if (!mined.succeeded) {
    return retryOrFail(input.attempts, input.maxAttempts);
  }
  return confirmationsOf(mined.blockNumber, input.currentBlock) >=
    input.requiredConfirmations
    ? 'CONFIRM'
    : 'WAIT';
}

/**
 * The database index answers first. Only a song the index calls confirmed is
 * checked on the chain, the source of truth.
 */
export function resolveBlockchainMatch(
  songStatus: RegistrationStatus | null,
  chain?: ChainCheck,
): BlockchainMatch {
  switch (songStatus) {
    case null:
    case RegistrationStatus.Failed:
      return 'NOT_REGISTERED';
    case RegistrationStatus.Pending:
    case RegistrationStatus.Submitted:
      return 'PENDING';
    case RegistrationStatus.Confirmed:
      if (chain === 'registered') return 'REGISTERED';
      if (chain === 'not-registered') return 'CHAIN_MISMATCH';
      return 'CHAIN_UNAVAILABLE';
  }
}

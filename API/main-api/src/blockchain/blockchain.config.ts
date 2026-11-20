import * as path from 'path';

export const BLOCKCHAIN_CONFIG = Symbol('BLOCKCHAIN_CONFIG');

export interface BlockchainConfig {
  rpcUrl: string;
  /** JSON written by BLOCKCHAIN/scripts/deploy.ts (address, chainId, abi). */
  deploymentFile: string;
  /** Registrar wallet key. Falls back to Hardhat's public test key on chain 31337 only. */
  privateKey: string | undefined;
  confirmations: number;
  batchIntervalMs: number;
  batchSize: number;
  submitTimeoutMs: number;
  maxAttempts: number;
  readTimeoutMs: number;
}

function intFromEnv(name: string, fallback: number, min: number): number {
  const raw = process.env[name];
  if (raw === undefined || raw === '') {
    return fallback;
  }
  const value = Number(raw);
  if (!Number.isInteger(value) || value < min) {
    throw new Error(`${name} must be an integer >= ${min}, got "${raw}".`);
  }
  return value;
}

export function loadBlockchainConfig(): BlockchainConfig {
  return {
    rpcUrl: process.env.BLOCKCHAIN_RPC_URL ?? 'http://127.0.0.1:8545',
    deploymentFile: path.resolve(
      process.env.BLOCKCHAIN_DEPLOYMENT_FILE ??
        '../../BLOCKCHAIN/deployments/localhost.json',
    ),
    privateKey: process.env.BLOCKCHAIN_PRIVATE_KEY || undefined,
    confirmations: intFromEnv('BLOCKCHAIN_CONFIRMATIONS', 2, 1),
    batchIntervalMs: intFromEnv('BLOCKCHAIN_BATCH_INTERVAL_MS', 5_000, 500),
    batchSize: intFromEnv('BLOCKCHAIN_BATCH_SIZE', 100, 1),
    submitTimeoutMs: intFromEnv('BLOCKCHAIN_SUBMIT_TIMEOUT_MS', 120_000, 1_000),
    maxAttempts: intFromEnv('BLOCKCHAIN_MAX_ATTEMPTS', 3, 1),
    readTimeoutMs: intFromEnv('BLOCKCHAIN_READ_TIMEOUT_MS', 3_000, 100),
  };
}

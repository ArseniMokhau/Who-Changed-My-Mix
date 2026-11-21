import { getJson } from './client';
import type { ChainStatus } from './types';

export function getChainStatus(): Promise<ChainStatus> {
  return getJson<ChainStatus>('/api/blockchain');
}
